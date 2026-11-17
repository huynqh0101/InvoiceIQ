import asyncio
import hashlib
import json
from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Header, HTTPException, Response, UploadFile
from fastapi.encoders import jsonable_encoder
from fastapi.responses import StreamingResponse
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field, ValidationError

from app.access import Actor, digest
from app.db import connect
from app.documents import (
    MAX_PDF_BYTES,
    parse_document,
    sample_pdf,
    sample_xml,
)
from app.knowledge import supplier_memory
from app.sources import snapshot

router = APIRouter(prefix="/api")
Code = Annotated[str, Field(min_length=1, max_length=100, pattern=r"^[\w./-]+$")]


class Item(BaseModel):
    sku: Code
    quantity: int = Field(gt=0, le=10**8, strict=True)
    unit_price: int = Field(ge=0, le=10**10, strict=True)
    page: int = Field(gt=0, le=20, default=1)


class Fields(BaseModel):
    supplier: Code
    series: Code
    number: Code
    date: date
    po: Code
    lines: list[Item] = Field(min_length=1, max_length=200)


class Command(BaseModel):
    version: int
    reason: str = Field(default="", max_length=1000)
    fields: dict | None = None


def audit(db, c, actor, action, reason=""):
    db.execute(
        "INSERT INTO audit_events(case_id,version,actor,action,reason) VALUES(%s,%s,%s,%s,%s)",
        (c["id"], c["version"], actor, action, reason),
    )


def load(db, cid, lock=False):
    query = "SELECT id,version,state,fields,errors,duplicate_of,reason,confirmed,received_extra,current_run_id,created_at FROM cases WHERE id=%s"
    c = db.execute(query + (" FOR UPDATE" if lock else ""), (cid,)).fetchone()
    if not c:
        raise HTTPException(404, "Không tìm thấy hồ sơ")
    return c


def detail(db, cid):
    c = load(db, cid)
    c["runs"] = db.execute(
        """SELECT r.id,r.version,r.created_at,r.result,r.snapshot,j.status,
        (SELECT count(*) FROM tool_calls WHERE run_id=r.id) AS tool_count
        FROM runs r JOIN jobs j ON j.run_id=r.id WHERE invoice_case_id=%s
        ORDER BY version ASC """,
        (cid,),
    ).fetchall()
    c["audit"] = db.execute(
        "SELECT actor,action,reason,version,created_at FROM audit_events WHERE case_id=%s ORDER BY id",
        (cid,),
    ).fetchall()
    c["revisions"] = db.execute(
        "SELECT version,fields,actor,reason FROM invoice_revisions WHERE case_id=%s ORDER BY version",
        (cid,),
    ).fetchall()
    return c


def check_identity(db, c):
    f = c["fields"]
    if c["errors"]:
        return
    key = (f["supplier"], f["series"], f["number"])
    db.execute(
        "INSERT INTO invoice_keys VALUES(%s,%s,%s,%s) ON CONFLICT DO NOTHING",
        (*key, c["id"]),
    )
    owner = db.execute(
        "SELECT owner_id FROM invoice_keys WHERE supplier=%s AND series=%s AND number=%s",
        key,
    ).fetchone()["owner_id"]
    if owner != c["id"]:
        c["errors"] = ["Nghi trùng hóa đơn. Kiểm tra hồ sơ gốc."]
        c["duplicate_of"] = owner
        return
    po = (f["supplier"], f["po"])
    db.execute(
        "INSERT INTO po_claims VALUES(%s,%s,%s) ON CONFLICT DO NOTHING", (*po, c["id"])
    )
    owner = db.execute(
        "SELECT owner_id FROM po_claims WHERE supplier=%s AND po=%s", po
    ).fetchone()["owner_id"]
    if owner != c["id"]:
        c["errors"] = ["PO đã có hóa đơn khác. Cần kiểm tra phân bổ thủ công."]


def save(db, c):
    db.execute(
        """UPDATE cases SET state=%s,version=%s,fields=%s,errors=%s,duplicate_of=%s,
    reason=%s,confirmed=%s,current_run_id=%s,received_extra=%s WHERE id=%s""",
        (
            c["state"],
            c["version"],
            Jsonb(c["fields"]),
            Jsonb(c["errors"]),
            c["duplicate_of"],
            c["reason"],
            c["confirmed"],
            c["current_run_id"],
            c["received_extra"],
            c["id"],
        ),
    )


def revision(db, c, actor, reason):
    db.execute(
        "INSERT INTO invoice_revisions VALUES(%s,%s,%s,%s,%s)",
        (c["id"], c["version"], Jsonb(c["fields"]), actor, reason),
    )


@router.get("/sample.pdf")
def sample(quantity: int = 1000, number: str = "INV-125"):
    if (
        quantity not in (950, 1000)
        or not number.isascii()
        or len(number) > 30
        or not number.replace("-", "").isalnum()
    ):
        raise HTTPException(422, "Mẫu không hợp lệ")
    return Response(
        sample_pdf(quantity=quantity, number=number), media_type="application/pdf"
    )


@router.get("/sample.xml")
def sample_xml_route(quantity: int = 1000, number: str = "INV-125"):
    if (
        quantity not in (950, 1000)
        or not number.isascii()
        or len(number) > 30
        or not number.replace("-", "").isalnum()
    ):
        raise HTTPException(422, "Mẫu không hợp lệ")
    return Response(
        sample_xml(quantity=quantity, number=number),
        media_type="application/xml; charset=utf-8",
    )


@router.post("/cases", status_code=201)
def upload(file: UploadFile, actor: Actor):
    if actor != "accountant":
        raise HTTPException(403, "Chỉ kế toán được tải hóa đơn")
    raw = file.file.read(MAX_PDF_BYTES + 1)
    if len(raw) > MAX_PDF_BYTES:
        raise HTTPException(413, "Tệp vượt quá 5 MiB")
    is_pdf = raw.startswith(b"%PDF-")
    is_xml = raw.lstrip().startswith(b"<")
    if not (is_pdf or is_xml):
        raise HTTPException(415, "Cần tệp PDF hoặc XML")
    parsed = parse_document(raw)
    key = hashlib.sha256(raw).hexdigest()
    with connect() as db:
        row = db.execute(
            """INSERT INTO cases(file_hash,pdf,fields,errors,state)
        VALUES(%s,%s,%s,%s,'new') ON CONFLICT DO NOTHING RETURNING id""",
            (key, raw, Jsonb(parsed["fields"]), Jsonb(parsed["errors"])),
        ).fetchone()
        if not row:
            cid = db.execute(
                "SELECT id FROM cases WHERE file_hash=%s", (key,)
            ).fetchone()["id"]
            return detail(db, cid)
        c = load(db, row["id"])
        check_identity(db, c)
        if c["errors"]:
            c["state"] = "manual"
        save(db, c)
        revision(db, c, actor, "PDF" if is_pdf else "XML")
        audit(db, c, actor, "upload")
        return detail(db, c["id"])


@router.get("/cases")
def listing(actor: Actor):
    with connect() as db:
        return db.execute("""
            SELECT c.id,c.version,c.state,c.fields,c.errors,c.duplicate_of,c.reason,c.confirmed,
              c.received_extra,c.current_run_id,c.created_at,'[]'::jsonb AS audit,
              CASE WHEN r.id IS NULL THEN '[]'::jsonb ELSE jsonb_build_array(jsonb_build_object(
                'id',r.id,'version',r.version,'result',r.result,'status',j.status)) END AS runs
            FROM cases c LEFT JOIN runs r ON c.current_run_id=r.id
            LEFT JOIN jobs j ON j.run_id=r.id ORDER BY c.created_at DESC
        """).fetchall()


@router.get("/cases/{cid}")
def read(cid: UUID, actor: Actor):
    with connect() as db:
        db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
        return detail(db, cid)


@router.get("/cases/{cid}/stream")
async def stream_progress(cid: UUID, actor: Actor):
    """Stream live MCP tool_calls and case state via SSE while processing."""
    with connect() as db:
        load(db, cid)

    async def events():
        last_key = None
        for _ in range(100):  # bounded 30s safety cap
            with connect() as db:
                row = db.execute(
                    "SELECT state, version, current_run_id FROM cases WHERE id=%s",
                    (cid,),
                ).fetchone()
                if not row:
                    break
                tools = []
                if row["current_run_id"]:
                    tools = db.execute(
                        "SELECT slot, tool FROM tool_calls WHERE run_id=%s ORDER BY slot ASC",
                        (row["current_run_id"],),
                    ).fetchall()
            payload = {
                "state": row["state"],
                "version": row["version"],
                "tools": tools,
            }
            key = (row["state"], row["version"], len(tools))
            if key != last_key:
                last_key = key
                event_name = "progress" if row["state"] == "processing" else "done"
                yield f"event: {event_name}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"
            if row["state"] != "processing":
                break
            await asyncio.sleep(0.3)

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/cases/{cid}/pdf")
def original(cid: UUID, actor: Actor):
    with connect() as db:
        row = db.execute("SELECT pdf FROM cases WHERE id=%s", (cid,)).fetchone()
        if not row:
            raise HTTPException(404)
        raw = bytes(row["pdf"])
        media = (
            "application/pdf"
            if raw.startswith(b"%PDF-")
            else "application/xml; charset=utf-8"
        )
        return Response(
            raw,
            media_type=media,
            headers={"Cache-Control": "no-store"},
        )


def enqueue(db, c):
    memory = supplier_memory(db, c["fields"]["supplier"], c["id"])
    data = snapshot(c, memory=memory)
    if not data:
        c.update(
            state="manual",
            errors=["Không xác định được PO, nhà cung cấp hoặc dòng hàng."],
        )
        return
    run = db.execute(
        "INSERT INTO runs(invoice_case_id,version,snapshot) VALUES(%s,%s,%s) RETURNING id",
        (c["id"], c["version"], Jsonb(data)),
    ).fetchone()
    db.execute("INSERT INTO jobs(run_id) VALUES(%s)", (run["id"],))
    c.update(current_run_id=run["id"], state="processing", reason="")


def confirm(db, c, body, actor):
    try:
        fields = Fields.model_validate(
            body.fields if body.fields is not None else c["fields"]
        ).model_dump(mode="json")
    except ValidationError as exc:
        raise HTTPException(
            422, "Kiểm tra trường " + str(exc.errors()[0]["loc"])
        ) from exc
    if len({item["sku"] for item in fields["lines"]}) != len(fields["lines"]):
        raise HTTPException(422, "Mã hàng trùng")
    if (fields != c["fields"] or c["errors"]) and not body.reason.strip():
        raise HTTPException(422, "Cần ghi lý do sửa dữ liệu")
    if fields["po"] != c["fields"].get("po"):
        c["received_extra"] = False
    db.execute("DELETE FROM invoice_keys WHERE owner_id=%s", (c["id"],))
    db.execute("DELETE FROM po_claims WHERE owner_id=%s", (c["id"],))
    c.update(
        fields=fields, errors=[], duplicate_of=None, current_run_id=None, reason=""
    )
    check_identity(db, c)
    c.update(confirmed=not c["errors"], state="manual" if c["errors"] else "review")
    revision(db, c, actor, body.reason)


def transition(db, c, action, body, actor):
    if c["version"] != body.version or c["state"] == "closed":
        raise HTTPException(409, "Hồ sơ đã thay đổi hoặc đóng. Hãy tải lại.")
    state = c["state"]
    c["version"] += 1
    if action == "confirm" and state in (
        "new",
        "manual",
        "review",
        "waiting",
        "returned",
    ):
        confirm(db, c, body, actor)
    elif (
        action == "run"
        and c["confirmed"]
        and state in ("review", "waiting", "returned", "manual")
        and not c["errors"]
    ):
        enqueue(db, c)
    elif (
        action == "receive"
        and c["confirmed"]
        and c["fields"]["po"] == "PO-1024"
        and not c["errors"]
    ):
        if c["received_extra"]:
            return
        c["received_extra"] = True
        enqueue(db, c)
    elif action == "submit" and state in ("review", "returned"):
        if not db.execute(
            """SELECT 1 FROM runs r JOIN jobs j ON j.run_id=r.id
             WHERE r.id=%s AND j.status='done' AND r.result->>'status'='matched'""",
            (c["current_run_id"],),
        ).fetchone():
            raise HTTPException(409, "Chỉ được trình khi đối soát đã khớp")
        c.update(state="submitted", reason="")
    elif action in ("return", "close") and state == "submitted":
        if action == "return" and not body.reason.strip():
            raise HTTPException(422, "Cần lý do trả lại")
        db.execute(
            "INSERT INTO decisions VALUES(%s,%s,%s,%s,%s,%s)",
            (c["id"], body.version, c["current_run_id"], actor, action, body.reason),
        )
        c.update(
            state="closed" if action == "close" else "returned", reason=body.reason
        )
    else:
        raise HTTPException(409, "Thao tác không phù hợp với trạng thái hiện tại")
    save(db, c)
    audit(db, c, actor, action, body.reason)


@router.post("/cases/{cid}/{action}")
def update(
    cid: UUID,
    action: Literal["confirm", "run", "receive", "submit", "close", "return"],
    body: Command,
    actor: Actor,
    idempotency_key: Annotated[str | None, Header(max_length=128)] = None,
):
    fingerprint = digest(
        f"{cid}/{action}/" + json.dumps(body.model_dump(), sort_keys=True)
    )
    try:
        with connect() as db:
            c = load(db, cid, True)
            if actor != ("reviewer" if action in ("close", "return") else "accountant"):
                raise HTTPException(403, "Không đủ quyền")
            if idempotency_key:
                db.execute(
                    "SELECT pg_advisory_xact_lock(hashtext(%s))",
                    (actor + idempotency_key,),
                )
                saved = db.execute(
                    "SELECT digest,response FROM requests WHERE actor=%s AND key=%s",
                    (actor, idempotency_key),
                ).fetchone()
                if saved:
                    if fingerprint != saved["digest"]:
                        raise HTTPException(409, "Khóa yêu cầu đã được sử dụng")
                    return saved["response"]
            transition(db, c, action, body, actor)
            data = detail(db, cid)
            if idempotency_key:
                db.execute(
                    "INSERT INTO requests VALUES(%s,%s,%s,%s)",
                    (
                        actor,
                        idempotency_key,
                        fingerprint,
                        Jsonb(jsonable_encoder(data)),
                    ),
                )
            return data
    except HTTPException as exc:
        if exc.status_code != 404:
            with connect() as db:
                audit(db, load(db, cid), actor, "rejected:" + action, str(exc.detail))
        raise
