"""API acceptance tests. Exercise real PDF extraction, worker and PostgreSQL."""

from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from uuid import uuid4

import pytest
from reportlab.pdfgen.canvas import Canvas

from app import worker
from app.db import connect
from app.documents import sample_pdf


def login(api, role):
    result = api.post("/api/login", json={"username": role, "password": "demo-" + role})
    assert result.is_success, result.text
    return {"Authorization": "Bearer " + result.json()["token"]}


@pytest.fixture
def accountant(api):
    return login(api, "accountant")


@pytest.fixture
def reviewer(api):
    return login(api, "reviewer")


def upload(api, actor, content):
    response = api.post(
        "/api/cases",
        files={"file": ("test.pdf", content, "application/pdf")},
        headers=actor,
    )
    assert response.is_success, response.text
    return response.json()


def post_action(api, actor, case, action, **data):
    return api.post(
        f"/api/cases/{case['id']}/{action}",
        headers={**actor, "Idempotency-Key": str(uuid4())},
        json={"version": case["version"], **data},
    )


def act(api, actor, case, action, **data):
    response = post_action(api, actor, case, action, **data)
    assert response.is_success, response.text
    return response.json()


def finish(api, actor, case):
    assert case["state"] == "processing"
    assert worker.run_once()
    response = api.get(f"/api/cases/{case['id']}", headers=actor)
    assert response.is_success, response.text
    return response.json()


def process(api, actor, content):
    case = upload(api, actor, content)
    assert case["state"] == "new" and case["errors"] == []
    confirmed = act(api, actor, case, "confirm", fields=case["fields"])
    assert confirmed["state"] == "review"
    return finish(api, actor, act(api, actor, confirmed, "run"))


def custom_pdf(po, items):
    output = BytesIO()
    pdf = Canvas(output)
    lines = [
        "Supplier: SUP-001",
        "Series: AA26",
        "Invoice: INV-X",
        "Date: 2026-12-20",
        f"PO: {po}",
        *items,
    ]
    for i, line in enumerate(lines):
        pdf.drawString(25, 720 - i * 28, line)
    pdf.save()
    return output.getvalue()


def test_receipt_updates_preserve_historical_evidence(api, accountant):
    # T02, T04, T15
    initial = process(api, accountant, sample_pdf())
    assert initial["state"] == "waiting"
    assert len(initial["runs"]) == 1
    prior = initial["runs"][0]
    assert prior["result"]["lines"][0]["difference_vnd"] == 100000000
    assert prior["result"]["agent_used"]
    assert "EMAIL-17" in str(prior["result"])
    assert not post_action(api, accountant, initial, "submit").is_success
    updated = finish(api, accountant, act(api, accountant, initial, "receive"))
    assert updated["state"] == "review" and len(updated["runs"]) == 2
    by_id = {r["id"]: r for r in updated["runs"]}
    assert by_id[prior["id"]]["result"] == prior["result"]
    current = next(r for r in by_id.values() if r["id"] != prior["id"])
    assert current["result"]["lines"][0]["received"] == 1000
    assert not current["result"]["agent_used"]
    assert current["result"]["status"] == "matched"
    post_action(api, accountant, updated, "receive")
    assert not worker.run_once()
    assert (
        len(api.get(f"/api/cases/{updated['id']}", headers=accountant).json()["runs"])
        == 2
    )


def test_duplicate_uploads_and_business_keys(api, accountant):
    # T05, T12, T13
    original = sample_pdf()
    with ThreadPoolExecutor(max_workers=2) as pool:
        cases = list(pool.map(lambda _: upload(api, accountant, original), range(2)))
    assert cases[0]["id"] == cases[1]["id"]
    suspect = upload(api, accountant, sample_pdf(quantity=999))
    assert suspect["state"] == "manual"
    assert suspect["duplicate_of"] == cases[0]["id"]
    assert not post_action(api, accountant, suspect, "submit").is_success
    second = upload(api, accountant, sample_pdf(number="INV-126"))
    assert second["state"] == "manual" and not second["duplicate_of"]


def test_missing_series_blocks_reconciliation(api, accountant):
    # T19
    case = upload(api, accountant, sample_pdf(series=""))
    assert case["state"] == "manual"
    assert "ký hiệu" in str(case["errors"]).lower()
    assert not post_action(api, accountant, case, "run").is_success
    assert not worker.run_once()


def test_stale_approval_after_updated_receipt(api, accountant, reviewer):
    # T11, T16
    case = process(api, accountant, sample_pdf(quantity=950))
    result = case["runs"][0]["result"]
    assert result["status"] == "matched" and not result["agent_used"]
    submitted = act(api, accountant, case, "submit")
    updated = finish(api, accountant, act(api, accountant, submitted, "receive"))
    assert updated["state"] != "submitted"
    assert post_action(api, reviewer, submitted, "close").status_code == 409


def test_one_effective_decision_with_concurrent_reviewers(api, accountant, reviewer):
    # T09, T17
    case = process(api, accountant, sample_pdf(quantity=950))
    submitted = act(api, accountant, case, "submit")
    assert submitted["state"] == "submitted"
    assert post_action(api, accountant, submitted, "close").status_code == 403
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(
            pool.map(lambda _: post_action(api, reviewer, submitted, "close"), range(2))
        )
    assert sorted(r.status_code for r in results) == [200, 409]
    final = api.get(f"/api/cases/{case['id']}", headers=accountant).json()
    assert final["state"] == "closed"
    assert any(a["actor"] == "reviewer" for a in final["audit"])
    with connect() as db:
        rows = db.execute(
            "SELECT action,actor FROM decisions WHERE case_id=%s", (case["id"],)
        ).fetchall()
    assert rows == [{"action": "close", "actor": "reviewer"}]


def test_return_requires_reason(api, accountant, reviewer):
    # T20
    case = process(api, accountant, sample_pdf(quantity=950))
    submitted = act(api, accountant, case, "submit")
    assert (
        post_action(api, reviewer, submitted, "return", reason="  ").status_code == 422
    )
    reason = "Kiểm tra lại số phiếu kho"
    returned = act(api, reviewer, submitted, "return", reason=reason)
    assert returned["state"] == "returned" and returned["reason"] == reason


def test_price_deltas_do_not_cancel(api, accountant):
    # T06
    case = process(
        api,
        accountant,
        custom_pdf("PO-PAIR", ["Item: M01 | 1 | 2100000", "Item: M02 | 1 | 900000"]),
    )
    result = case["runs"][0]["result"]
    assert sorted(r["difference_vnd"] for r in result["lines"]) == [-100000, 100000]
    assert result["status"] == "review"
    assert not post_action(api, accountant, case, "submit").is_success


@pytest.mark.parametrize(
    ("po", "status"), [("PO-EMPTY", "missing_receipt"), ("PO-TIMEOUT", "timeout")]
)
def test_no_data_is_not_zero(api, accountant, po, status):
    # T07, T14
    case = process(api, accountant, custom_pdf(po, ["Item: M01 | 1000 | 2000000"]))
    result = case["runs"][0]["result"]
    assert result["status"] == status
    assert result["lines"][0]["received"] is None
    assert not result["agent_used"]


def test_session_required_and_revocable(api, accountant):
    assert api.get("/api/cases").status_code in {401, 403}
    assert api.post("/api/logout", headers=accountant).is_success
    assert api.get("/api/cases", headers=accountant).status_code == 401


def test_idempotent_confirm_and_revision_history(api, accountant):
    original = sample_pdf()
    case = upload(api, accountant, original)
    path = f"/api/cases/{case['id']}"
    pdf = api.get(path + "/pdf", headers=accountant)
    assert pdf.content == original
    fields = {**case["fields"], "date": "2026-12-21"}
    headers = {**accountant, "Idempotency-Key": str(uuid4())}
    body = {"version": case["version"], "fields": fields}
    assert api.post(path + "/confirm", headers=headers, json=body).status_code == 422
    body["reason"] = "Đã xác minh lại ngày lập"
    first = api.post(path + "/confirm", headers=headers, json=body)
    assert first.is_success, first.text
    assert (
        api.post(path + "/confirm", headers=headers, json=body).json() == first.json()
    )
    changed = {**body, "reason": "unexpected change"}
    assert api.post(path + "/confirm", headers=headers, json=changed).status_code == 409
    with connect() as db:
        rows = db.execute(
            "SELECT fields, reason FROM invoice_revisions WHERE case_id=%s ORDER BY version",
            (case["id"],),
        ).fetchall()
    assert [r["fields"]["date"] for r in rows] == ["2026-12-20", "2026-12-21"]
    assert rows[1]["reason"] == body["reason"]


def test_old_investigation_cannot_overwrite_new_case(api, accountant):
    case = act(api, accountant, upload(api, accountant, sample_pdf()), "confirm")
    case = act(api, accountant, case, "run")
    old = worker.claim()
    case = act(api, accountant, case, "receive")
    assert worker.run_once()
    assert worker.store(old, {"status": "review"}, "done")
    data = api.get(f"/api/cases/{case['id']}", headers=accountant).json()
    assert (
        data["state"] == "review" and data["runs"][-1]["result"]["status"] == "matched"
    )


def test_persistent_budget_on_lease_change(api, accountant):
    case = act(api, accountant, upload(api, accountant, sample_pdf()), "confirm")
    act(api, accountant, case, "run")
    job = worker.claim()
    for _ in range(4):
        assert worker.reserve(job, "read_documents")
    with connect() as db:
        db.execute(
            "UPDATE jobs SET lease_until=now()-interval '1 second' WHERE run_id=%s",
            (job["run_id"],),
        )
    replacement = worker.claim()
    assert not worker.reserve(job, "read_documents")
    with ThreadPoolExecutor(3) as pool:
        accepted = list(
            pool.map(lambda _: worker.reserve(replacement, "search_emails"), range(3))
        )
    assert sum(accepted) == 2
    assert not worker.reserve(replacement, "read_policies")


def test_web_records_are_not_readable_via_public_sandbox_routes(api, accountant):
    case = process(api, accountant, sample_pdf())
    assert api.get(f"/runs/{case['current_run_id']}").status_code == 404
    assert api.get(f"/cases/{case['id']}/runs").status_code == 404
    assert api.get(f"/api/cases/{case['id']}/pdf").status_code in {401, 403}


def test_t01_fully_matched_never_calls_planner(api, accountant, monkeypatch):
    def reject_call(*args):
        pytest.fail("Unexpected investigation for matched documents")

    monkeypatch.setattr(worker, "investigate", reject_call)
    case = act(api, accountant, upload(api, accountant, sample_pdf()), "confirm")
    case = finish(api, accountant, act(api, accountant, case, "receive"))
    run = case["runs"][0]
    assert run["result"]["status"] == "matched" and run["tool_count"] == 0
