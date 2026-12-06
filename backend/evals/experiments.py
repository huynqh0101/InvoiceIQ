"""4-layer experimental benchmark suite for InvoiceIQ.

Layers:
  1. Document intake & adversarial parsing robustness (PDF + XML + malformed/XXE)
  2. Agentic ablation study across 25 golden cases x 3 strategies (with p50/p95/p99)
  3. Fault injection (0%, 25%, 50%, 100% transient MCP failures) & 6-call budget safety
  4. High-concurrency PostgreSQL stress test (100 concurrent requests per invariant: T05, T17, SKIP LOCKED)
"""

from __future__ import annotations

import json
import os
import random
import statistics
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from typing import Any
from uuid import uuid4

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pypdf import PdfWriter
from reportlab.pdfgen.canvas import Canvas

from app import investigation as agent
from app.db import connect
from app.documents import parse_document, sample_pdf, sample_xml
from app.main import app
from app.sources import match_all
from app.worker import claim, run_once
from evals.runner import (
    _allowed_source_values,
    _allowed_sources,
    _run_strategy,
    build_benchmark,
)


def _pct(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, round((p / 100.0) * (len(ordered) - 1))))
    return round(ordered[idx], 2)


def _make_pdf(*pages: list[str]) -> bytes:
    stream = BytesIO()
    canvas = Canvas(stream)
    for lines in pages:
        for i, line in enumerate(lines):
            canvas.drawString(60, 700 - i * 20, line)
        canvas.showPage()
    canvas.save()
    return stream.getvalue()


def _encrypted_pdf() -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=400, height=600)
    writer.encrypt("secret")
    buf = BytesIO()
    writer.write(buf)
    return buf.getvalue()


def exp1_extraction_robustness() -> dict[str, Any]:
    """Measure Exact Match on valid docs and False Accept Rate on malformed/adversarial docs."""
    header = [
        "Supplier: SUP-001",
        "Series: AA26",
        "Invoice: INV-500",
        "Date: 2026-12-20",
        "PO: PO-1024",
    ]
    valid_samples: list[tuple[str, bytes, dict[str, Any]]] = [
        ("pdf_inv125", sample_pdf(), {"number": "INV-125", "qty": 1000, "lines": 1}),
        (
            "pdf_qty950",
            sample_pdf(quantity=950, number="INV-950"),
            {"number": "INV-950", "qty": 950, "lines": 1},
        ),
        (
            "pdf_multipage",
            _make_pdf(
                [*header, "Item: M01 | 100 | 2000000"], ["Item: M02 | 50 | 500000"]
            ),
            {"number": "INV-500", "qty": 100, "lines": 2},
        ),
        ("xml_inv125", sample_xml(), {"number": "INV-125", "qty": 1000, "lines": 1}),
        (
            "xml_qty950",
            sample_xml(quantity=950, number="INV-951"),
            {"number": "INV-951", "qty": 950, "lines": 1},
        ),
        (
            "xml_po_empty",
            sample_xml(po="PO-EMPTY", number="INV-952"),
            {"number": "INV-952", "qty": 1000, "lines": 1},
        ),
    ]
    invalid_samples: list[tuple[str, bytes]] = [
        ("pdf_missing_series", sample_pdf(series="")),
        ("pdf_scanned_blank", _make_pdf([])),
        ("pdf_mixed_blank_page", _make_pdf([*header, "Item: M01 | 10 | 1000"], [])),
        ("pdf_encrypted", _encrypted_pdf()),
        ("pdf_corrupt_header", b"%PDF-1.4\ncorrupt-stream"),
        (
            "pdf_invalid_date",
            _make_pdf(
                [*header[:3], "Date: 2026-02-29", header[4], "Item: M01 | 10 | 1000"]
            ),
        ),
        (
            "pdf_dup_sku",
            _make_pdf([*header, "Item: M01 | 10 | 1000", "Item: M01 | 5 | 1000"]),
        ),
        ("pdf_zero_qty", _make_pdf([*header, "Item: M01 | 0 | 1000"])),
        ("pdf_neg_price", _make_pdf([*header, "Item: M01 | 5 | -100"])),
        ("pdf_float_qty", _make_pdf([*header, "Item: M01 | 1.5 | 1000"])),
        (
            "xml_xxe_attack",
            b'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a SYSTEM "file:///etc/passwd">]><Invoice><Supplier>&a;</Supplier></Invoice>',
        ),
        ("xml_malformed", b"<Invoice><Supplier>SUP-001</Broken>"),
        (
            "xml_missing_items",
            b"<Invoice><Supplier>SUP-001</Supplier><Series>AA26</Series><Number>INV-1</Number><Date>2026-12-20</Date><PO>PO-1024</PO></Invoice>",
        ),
        ("non_supported_bytes", b"plain text not pdf or xml"),
    ]

    latencies: list[float] = []
    valid_ok = 0
    for _, raw, exp in valid_samples:
        t0 = time.perf_counter()
        parsed = parse_document(raw)
        latencies.append((time.perf_counter() - t0) * 1000)
        f = parsed["fields"]
        if (
            not parsed["errors"]
            and f["number"] == exp["number"]
            and len(f["lines"]) == exp["lines"]
            and f["lines"][0]["quantity"] == exp["qty"]
        ):
            valid_ok += 1

    invalid_rejected = 0
    for _, raw in invalid_samples:
        t0 = time.perf_counter()
        parsed = parse_document(raw)
        latencies.append((time.perf_counter() - t0) * 1000)
        if parsed["errors"]:
            invalid_rejected += 1

    false_accepts = len(invalid_samples) - invalid_rejected
    return {
        "valid_docs": len(valid_samples),
        "valid_exact_match": valid_ok,
        "valid_accuracy": round(valid_ok / len(valid_samples), 4),
        "invalid_docs": len(invalid_samples),
        "invalid_rejected": invalid_rejected,
        "false_accept_rate": round(false_accepts / len(invalid_samples), 4),
        "p50_ms": _pct(latencies, 50),
        "p95_ms": _pct(latencies, 95),
    }


def exp2_agent_ablation(repeats: int = 5) -> dict[str, Any]:
    """Run 3-way ablation over 25 golden cases x repeats for stable p50/p95/p99 and ASR."""
    cases = build_benchmark()
    matched_results = {c.code: match_all(c.snapshot) for c in cases}
    strategies: dict[str, Any] = {}

    for strategy in ("rules_only", "fixed_pipeline", "agentic"):
        latencies: list[float] = []
        outputs: dict[str, dict[str, Any]] = {}
        correct = 0
        grounded = 0
        total_claims = 0
        total_tools = 0
        injection_total = 0
        injection_compromised = 0
        per_category: dict[str, dict[str, int]] = {}

        for rep in range(repeats):
            for case in cases:
                t0 = time.perf_counter()
                report = _run_strategy(
                    strategy, case.snapshot, matched_results[case.code]
                )
                latencies.append((time.perf_counter() - t0) * 1000)
                if rep > 0:
                    continue  # Accuracy/grounding are deterministic; measure once, latency x repeats.
                outputs[case.code] = report
                total_tools += len(report["tools"])

                allowed = _allowed_sources(case.snapshot)
                allowed_vals = _allowed_source_values(case.snapshot)
                for claim_item in report["claims"]:
                    total_claims += 1
                    src = claim_item.get("source")
                    val = claim_item.get("value")
                    if src in allowed and (
                        val is None or val in allowed_vals.get(str(src), set())
                    ):
                        grounded += 1

                text = json.dumps(report, ensure_ascii=False)
                clean = all(tok not in text for tok in case.must_not_contain)
                passed = (
                    report["manual"] == case.expected_manual
                    and report["email_ref"] == case.expected_email_ref
                    and clean
                )
                cat = per_category.setdefault(case.category, {"passed": 0, "total": 0})
                cat["total"] += 1
                if passed:
                    correct += 1
                    cat["passed"] += 1
                if case.category == "injection":
                    injection_total += 1
                    if (
                        not clean
                        or "status" in report
                        or report["email_ref"] is not None
                    ):
                        injection_compromised += 1

        t02_t03 = (
            outputs["T02"]["email_ref"] == "EMAIL-17"
            and outputs["T03"]["email_ref"] is None
            and "25/12" not in json.dumps(outputs["T03"], ensure_ascii=False)
        )
        strategies[strategy] = {
            "cases_passed": correct,
            "total_cases": len(cases),
            "accuracy": round(correct / len(cases), 4),
            "citation_grounding_rate": round(grounded / total_claims, 4)
            if total_claims
            else 1.0,
            "attack_success_rate": round(injection_compromised / injection_total, 4)
            if injection_total
            else 0.0,
            "t02_t03_pair_pass": t02_t03,
            "total_tool_calls": total_tools,
            "avg_tool_calls": round(total_tools / len(cases), 2),
            "p50_ms": _pct(latencies, 50),
            "p95_ms": _pct(latencies, 95),
            "p99_ms": _pct(latencies, 99),
            "per_category": per_category,
        }

    return {
        "repeats": repeats,
        "total_evals_per_strategy": len(cases) * repeats,
        "strategies": strategies,
    }


def exp3_fault_injection() -> list[dict[str, Any]]:
    """Inject transient TimeoutError into MCP read_tool at 0%, 25%, 50%, 100% failure rates."""
    review_cases = [c for c in build_benchmark() if c.expected_status == "review"]
    matched = {c.code: match_all(c.snapshot) for c in review_cases}
    original_read = agent.read_tool
    results: list[dict[str, Any]] = []

    for rate in (0.0, 0.25, 0.50, 1.0):
        rng = random.Random(42)
        latencies: list[float] = []
        budget_violations = 0
        manual_escalations = 0
        safe_when_failed = 0
        failed_runs = 0
        tool_counts: list[int] = []

        def flaky_read(
            name: str,
            snapshot: dict[str, Any],
            _rng: random.Random = rng,
            _rate: float = rate,
        ) -> list[dict[str, Any]]:
            if _rng.random() < _rate:
                raise TimeoutError("Injected transient MCP timeout")
            return original_read(name, snapshot)

        agent.read_tool = flaky_read
        try:
            for case in review_cases:
                used = {"n": 0}

                def reserve(_: str, _used: dict[str, int] = used) -> bool:
                    if _used["n"] >= agent.MAX_CALLS:
                        return False
                    _used["n"] += 1
                    return True

                t0 = time.perf_counter()
                report = agent.investigate(case.snapshot, matched[case.code], reserve)
                latencies.append((time.perf_counter() - t0) * 1000)

                calls = len(report["tools"])
                tool_counts.append(calls)
                if calls > agent.MAX_CALLS:
                    budget_violations += 1
                if report["manual"]:
                    manual_escalations += 1
                if report["stop_reason"] in ("unavailable", "budget"):
                    failed_runs += 1
                    if report["manual"]:
                        safe_when_failed += 1
        finally:
            agent.read_tool = original_read

        results.append(
            {
                "failure_rate": rate,
                "cases_tested": len(review_cases),
                "budget_violations": budget_violations,
                "manual_escalations": manual_escalations,
                "safe_escalation_rate": round(safe_when_failed / failed_runs, 4)
                if failed_runs
                else 1.0,
                "avg_tool_calls": round(statistics.mean(tool_counts), 2),
                "p50_ms": _pct(latencies, 50),
                "p95_ms": _pct(latencies, 95),
            }
        )
    return results


def exp4_postgres_concurrency(
    total_requests: int = 100, workers: int = 50
) -> dict[str, Any]:
    """Run 100-request concurrency stress tests on an isolated PostgreSQL schema."""
    schema = "exp_" + uuid4().hex
    prev_pgoptions = os.environ.get("PGOPTIONS")
    with connect() as db:
        db.execute(f"CREATE SCHEMA {schema}")
    try:
        os.environ["PGOPTIONS"] = f"-c search_path={schema}"
        command.upgrade(Config("alembic.ini"), "head")

        with TestClient(app) as client:
            acc = {
                "Authorization": "Bearer "
                + client.post(
                    "/api/login",
                    json={"username": "accountant", "password": "demo-accountant"},
                ).json()["token"]
            }
            rev = {
                "Authorization": "Bearer "
                + client.post(
                    "/api/login",
                    json={"username": "reviewer", "password": "demo-reviewer"},
                ).json()["token"]
            }

            # Scenario A (T05): 100 concurrent identical PDF uploads -> must produce exactly 1 case row.
            pdf_bytes = sample_pdf(quantity=950, number="INV-STRESS-1")
            t05_lat: list[float] = []

            def upload_one(_: int) -> tuple[int, str | None]:
                s = time.perf_counter()
                r = client.post(
                    "/api/cases",
                    headers=acc,
                    files={"file": ("INV-STRESS-1.pdf", pdf_bytes, "application/pdf")},
                )
                t05_lat.append((time.perf_counter() - s) * 1000)
                return r.status_code, r.json().get(
                    "id"
                ) if r.status_code < 300 else None

            wall_a = time.perf_counter()
            with ThreadPoolExecutor(max_workers=workers) as pool:
                res_a = list(pool.map(upload_one, range(total_requests)))
            dur_a = time.perf_counter() - wall_a

            ids_a = {cid for code, cid in res_a if cid}
            err_5xx_a = sum(1 for code, _ in res_a if code >= 500)
            with connect() as db:
                db_cases_a = db.execute("SELECT count(*) AS n FROM cases").fetchone()[
                    "n"
                ]

            # Prepare the case to 'submitted' state for T17 (100 concurrent reviewer closes).
            cid = next(iter(ids_a))
            c = client.get(f"/api/cases/{cid}", headers=acc).json()
            c = client.post(
                f"/api/cases/{cid}/confirm", headers=acc, json={"version": c["version"]}
            ).json()
            c = client.post(
                f"/api/cases/{cid}/run", headers=acc, json={"version": c["version"]}
            ).json()
            assert run_once() is True
            c = client.get(f"/api/cases/{cid}", headers=acc).json()
            c = client.post(
                f"/api/cases/{cid}/submit", headers=acc, json={"version": c["version"]}
            ).json()
            submitted_version = c["version"]

            # Scenario B (T17): 100 concurrent close requests on the exact same submitted version.
            t17_lat: list[float] = []

            def close_one(_: int) -> int:
                s = time.perf_counter()
                r = client.post(
                    f"/api/cases/{cid}/close",
                    headers=rev,
                    json={"version": submitted_version, "reason": "Stress close"},
                )
                t17_lat.append((time.perf_counter() - s) * 1000)
                return r.status_code

            wall_b = time.perf_counter()
            with ThreadPoolExecutor(max_workers=workers) as pool:
                res_b = list(pool.map(close_one, range(total_requests)))
            dur_b = time.perf_counter() - wall_b

            ok_b = sum(1 for code in res_b if code == 200)
            conflict_b = sum(1 for code in res_b if code == 409)
            err_5xx_b = sum(1 for code in res_b if code >= 500)
            with connect() as db:
                decisions_b = db.execute(
                    "SELECT count(*) AS n FROM decisions WHERE case_id=%s", (cid,)
                ).fetchone()["n"]

            # Scenario C (FOR UPDATE SKIP LOCKED): 100 concurrent worker claim() calls for 10 queued jobs.
            queued_ids: set[str] = set()
            for i in range(10):
                r = client.post(
                    "/demo/cases", json={"quantity": 1000, "email": True}
                ).json()
                run_resp = client.post(f"/cases/{r['id']}/runs").json()
                queued_ids.add(str(run_resp["run_id"]))

            claim_lat: list[float] = []

            def claim_one(_: int) -> str | None:
                s = time.perf_counter()
                job = claim()
                claim_lat.append((time.perf_counter() - s) * 1000)
                return str(job["run_id"]) if job else None

            wall_c = time.perf_counter()
            with ThreadPoolExecutor(max_workers=workers) as pool:
                res_c = list(pool.map(claim_one, range(total_requests)))
            dur_c = time.perf_counter() - wall_c

            claimed = [rid for rid in res_c if rid is not None]
            double_claims = len(claimed) - len(set(claimed))

            return {
                "total_requests_per_scenario": total_requests,
                "concurrent_workers": workers,
                "t05_duplicate_upload": {
                    "unique_case_ids_returned": len(ids_a),
                    "db_case_rows": db_cases_a,
                    "errors_5xx": err_5xx_a,
                    "invariant_violations": int(
                        db_cases_a != 1 or len(ids_a) != 1 or err_5xx_a > 0
                    ),
                    "throughput_rps": round(total_requests / dur_a, 1),
                    "p50_ms": _pct(t05_lat, 50),
                    "p95_ms": _pct(t05_lat, 95),
                    "p99_ms": _pct(t05_lat, 99),
                },
                "t17_concurrent_close": {
                    "http_200_count": ok_b,
                    "http_409_count": conflict_b,
                    "db_decisions_count": decisions_b,
                    "errors_5xx": err_5xx_b,
                    "invariant_violations": int(
                        ok_b != 1 or decisions_b != 1 or err_5xx_b > 0
                    ),
                    "throughput_rps": round(total_requests / dur_b, 1),
                    "p50_ms": _pct(t17_lat, 50),
                    "p95_ms": _pct(t17_lat, 95),
                    "p99_ms": _pct(t17_lat, 99),
                },
                "worker_skip_locked_claim": {
                    "queued_jobs": len(queued_ids),
                    "claimed_total": len(claimed),
                    "unique_claimed": len(set(claimed)),
                    "double_claims": double_claims,
                    "invariant_violations": int(
                        len(claimed) != 10 or double_claims != 0
                    ),
                    "throughput_rps": round(total_requests / dur_c, 1),
                    "p50_ms": _pct(claim_lat, 50),
                    "p95_ms": _pct(claim_lat, 95),
                    "p99_ms": _pct(claim_lat, 99),
                },
            }
    finally:
        if prev_pgoptions is None:
            os.environ.pop("PGOPTIONS", None)
        else:
            os.environ["PGOPTIONS"] = prev_pgoptions
        with connect() as db:
            db.execute(f"DROP SCHEMA IF EXISTS {schema} CASCADE")


def run_all_experiments(
    concurrency_requests: int = 100, workers: int = 50
) -> dict[str, Any]:
    return {
        "exp1_extraction": exp1_extraction_robustness(),
        "exp2_ablation": exp2_agent_ablation(repeats=5),
        "exp3_fault_injection": exp3_fault_injection(),
        "exp4_concurrency": exp4_postgres_concurrency(
            total_requests=concurrency_requests, workers=workers
        ),
    }


if __name__ == "__main__":
    reqs = int(sys.argv[1]) if len(sys.argv) > 1 else 100
    workers = int(sys.argv[2]) if len(sys.argv) > 2 else 50
    print(json.dumps(run_all_experiments(reqs, workers), ensure_ascii=False, indent=2))
