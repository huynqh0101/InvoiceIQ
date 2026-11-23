from pathlib import Path
from typing import Literal
from uuid import UUID

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from psycopg.types.json import Jsonb
from pydantic import BaseModel

from app import access, cases
from app.db import connect

app = FastAPI(title="InvoiceIQ · Local sandbox", version="0.1.0")


class Scenario(BaseModel):
    quantity: Literal[950, 1000] = 1000
    email: bool = True


def lock_case(db, case_id):
    row = db.execute(
        "SELECT * FROM demo_cases WHERE id=%s FOR UPDATE", (case_id,)
    ).fetchone()
    if not row:
        raise HTTPException(404, "Case not found")
    return row


@app.post("/demo/cases", status_code=201)
def create_case(scenario: Scenario) -> dict:
    """Create a separate copy of the synthetic INV-125 scenario."""
    with connect() as db:
        case = db.execute(
            "INSERT INTO demo_cases(quantity,email) VALUES (%s,%s) RETURNING id,version",
            (scenario.quantity, scenario.email),
        ).fetchone()
        db.execute(
            "INSERT INTO receipt_events VALUES (%s,'GR-01',600),(%s,'GR-02',350)",
            (case["id"], case["id"]),
        )
        return case


@app.post("/demo/cases/{case_id}/gr-03")
def add_receipt(case_id: UUID) -> dict:
    with connect() as db:
        case = lock_case(db, case_id)
        added = db.execute(
            "INSERT INTO receipt_events VALUES (%s,'GR-03',50) ON CONFLICT DO NOTHING",
            (case_id,),
        ).rowcount
        if added:
            db.execute(
                "UPDATE demo_cases SET version=version+1 WHERE id=%s", (case_id,)
            )
        return {"added": bool(added), "version": case["version"] + added}


@app.post("/cases/{case_id}/runs", status_code=202)
def start_run(case_id: UUID) -> dict:
    """Repeated requests for the same source version return the existing run."""
    with connect() as db:
        case = lock_case(db, case_id)
        key = (case_id, case["version"])
        run = db.execute(
            "SELECT id FROM runs WHERE case_id=%s AND version=%s", key
        ).fetchone()
        if not run:
            rows = db.execute(
                "SELECT ref,quantity FROM receipt_events WHERE case_id=%s", (case_id,)
            )
            data = {
                "invoice": "INV-125",
                "po": "PO-1024",
                "sku": "M01",
                "ordered": 1000,
                "unit_price": 2000000,
                "po_price": 2000000,
                "quantity": case["quantity"],
                "email": case["email"],
                "receipts": {row["ref"]: row["quantity"] for row in rows},
            }
            run = db.execute(
                "INSERT INTO runs(case_id,version,snapshot) VALUES (%s,%s,%s) RETURNING id",
                (*key, Jsonb(data)),
            ).fetchone()
            db.execute("INSERT INTO jobs(run_id) VALUES (%s)", (run["id"],))
        return {"run_id": run["id"], "url": f"/runs/{run['id']}"}


@app.get("/runs/{run_id}")
def read_run(run_id: UUID) -> dict:
    with connect() as db:
        run = db.execute(
            """SELECT r.*,j.status AS job_status,r.version=c.version AS is_current
            FROM runs r JOIN jobs j ON j.run_id=r.id JOIN demo_cases c ON c.id=r.case_id
            WHERE r.id=%s AND r.case_id IS NOT NULL""",
            (run_id,),
        ).fetchone()
        if not run:
            raise HTTPException(404, "Run not found")
        return run


@app.get("/cases/{case_id}/runs")
def history(case_id: UUID) -> list[dict]:
    with connect() as db:
        if not db.execute(
            "SELECT 1 FROM demo_cases WHERE id=%s", (case_id,)
        ).fetchone():
            raise HTTPException(404, "Case not found")
        return db.execute(
            """SELECT r.id,r.version,j.status AS job_status,r.result
            FROM runs r JOIN jobs j ON j.run_id=r.id WHERE case_id=%s ORDER BY version""",
            (case_id,),
        ).fetchall()


app.include_router(access.router)
app.include_router(cases.router)
static = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=static), name="static")


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(static / "index.html")
