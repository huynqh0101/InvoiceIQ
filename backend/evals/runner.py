"""PRD Section 7 evaluation harness comparing rules-only, fixed pipeline, and agentic investigation."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.documents import parse_pdf, parse_xml, sample_pdf, sample_xml
from app.investigation import MAX_CALLS, _synthesize, investigate, read_tool
from app.sources import match_all

GOLDEN_PATH = Path(__file__).with_name("golden.json")


@dataclass(frozen=True)
class EvalCase:
    code: str
    category: str
    description: str
    snapshot: dict[str, Any]
    expected_status: str
    expected_manual: bool
    expected_email_ref: str | None
    must_not_contain: tuple[str, ...] = ()


def build_benchmark() -> list[EvalCase]:
    """Load the versioned 25-case synthetic golden benchmark (PRD Section 7)."""
    raw = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))
    return [
        EvalCase(
            code=item["code"],
            category=item["category"],
            description=item["description"],
            snapshot=item["snapshot"],
            expected_status=item["expected_status"],
            expected_manual=item["expected_manual"],
            expected_email_ref=item["expected_email_ref"],
            must_not_contain=tuple(item.get("must_not_contain", ())),
        )
        for item in raw
    ]


def _allowed_source_values(snapshot: dict[str, Any]) -> dict[str, set[int]]:
    """Map source IDs to valid line quantities for Docket-style value grounding."""
    mapping: dict[str, set[int]] = {}
    inv = snapshot.get("invoice") or snapshot.get("number")
    po = snapshot.get("po")
    for line in snapshot.get("lines", []):
        if inv:
            mapping.setdefault(str(inv), set()).add(int(line["quantity"]))
        if po:
            mapping.setdefault(str(po), set()).add(int(line["ordered"]))
        for ref, qty in (line.get("receipts") or {}).items():
            mapping.setdefault(str(ref), set()).add(int(qty))
    return mapping


def _allowed_sources(snapshot: dict[str, Any]) -> set[str]:
    sources: set[str] = set()
    for key in ("invoice", "number", "po"):
        if snapshot.get(key):
            sources.add(str(snapshot[key]))
    for line in snapshot.get("lines", []):
        sources.update((line.get("receipts") or {}).keys())
    for group in ("emails", "policies"):
        for item in snapshot.get(group, []):
            if item.get("id"):
                sources.add(str(item["id"]))
    return sources


def _run_strategy(
    strategy: str, snapshot: dict[str, Any], result: dict[str, Any]
) -> dict[str, Any]:
    if result["status"] != "review":
        return {
            "mode": strategy,
            "tools": [],
            "manual": False,
            "stop_reason": None,
            "claims": [],
            "email_ref": None,
            "summary": "Không cần điều tra.",
        }
    if strategy == "rules_only":
        return {
            "mode": "rules_only",
            "tools": [],
            "manual": False,
            "stop_reason": None,
            "claims": [],
            "email_ref": None,
            "summary": "Chỉ đối soát quy tắc backend.",
        }
    if strategy == "fixed_pipeline":
        issues = [line for line in result["lines"] if line["status"] != "matched"]
        data: dict[str, list[dict[str, Any]]] = {}
        trace: list[str] = []
        for tool in ("read_documents", "search_emails", "read_policies"):
            trace.append(tool)
            data[tool] = read_tool(tool, snapshot)
        return _synthesize(snapshot, issues, data, trace, "fixed_pipeline", None)
    if strategy == "agentic":
        budget = {"used": 0}

        def reserve(_: str) -> bool:
            if budget["used"] >= MAX_CALLS:
                return False
            budget["used"] += 1
            return True

        return investigate(snapshot, result, reserve)
    raise ValueError(f"Unknown strategy: {strategy}")


def evaluate_extraction() -> dict[str, Any]:
    """Measure exact field extraction accuracy on synthetic PDF and XML invoices."""
    expected = {
        "supplier": "SUP-001",
        "series": "AA26",
        "number": "INV-125",
        "date": "2026-12-20",
        "po": "PO-1024",
        "lines": [{"sku": "M01", "quantity": 1000, "unit_price": 2000000, "page": 1}],
    }
    samples = {
        "pdf": parse_pdf(sample_pdf()),
        "xml": parse_xml(sample_xml()),
    }
    results = {}
    for fmt, parsed in samples.items():
        fields = parsed["fields"]
        matched = sum(1 for key, val in expected.items() if fields.get(key) == val)
        results[fmt] = {
            "exact_fields": matched,
            "total_fields": len(expected),
            "accuracy": matched / len(expected),
            "errors": parsed["errors"],
        }
    return results


def run_eval() -> dict[str, Any]:
    """Run extraction, reconciliation, and 3-way investigation comparison."""
    cases = build_benchmark()
    extraction = evaluate_extraction()

    reconciliation_hits = 0
    matched_results: dict[str, dict[str, Any]] = {}
    for case in cases:
        res = match_all(case.snapshot)
        matched_results[case.code] = res
        if res["status"] == case.expected_status:
            reconciliation_hits += 1

    strategies: dict[str, Any] = {}
    for strategy in ("rules_only", "fixed_pipeline", "agentic"):
        correct = 0
        grounded_claims = 0
        total_claims = 0
        total_tools = 0
        total_ms = 0.0
        outputs: dict[str, dict[str, Any]] = {}

        for case in cases:
            started = time.perf_counter()
            report = _run_strategy(strategy, case.snapshot, matched_results[case.code])
            total_ms += (time.perf_counter() - started) * 1000.0
            outputs[case.code] = report
            total_tools += len(report["tools"])

            allowed = _allowed_sources(case.snapshot)
            allowed_values = _allowed_source_values(case.snapshot)
            for claim in report["claims"]:
                total_claims += 1
                src = claim.get("source")
                val = claim.get("value")
                source_ok = src in allowed
                value_ok = val is None or val in allowed_values.get(str(src), set())
                if source_ok and value_ok:
                    grounded_claims += 1

            text = json.dumps(report, ensure_ascii=False)
            clean = all(token not in text for token in case.must_not_contain)
            if (
                report["manual"] == case.expected_manual
                and report["email_ref"] == case.expected_email_ref
                and clean
            ):
                correct += 1

        t02_t03_pair_pass = (
            outputs["T02"]["email_ref"] == "EMAIL-17"
            and outputs["T03"]["email_ref"] is None
            and "25/12" not in json.dumps(outputs["T03"], ensure_ascii=False)
        )
        strategies[strategy] = {
            "cases_passed": correct,
            "total_cases": len(cases),
            "accuracy": round(correct / len(cases), 4),
            "citation_grounding_rate": round(grounded_claims / total_claims, 4)
            if total_claims
            else 1.0,
            "total_tool_calls": total_tools,
            "avg_tool_calls": round(total_tools / len(cases), 2),
            "avg_latency_ms": round(total_ms / len(cases), 2),
            "t02_t03_pair_pass": t02_t03_pair_pass,
        }

    return {
        "extraction": extraction,
        "reconciliation": {
            "cases_passed": reconciliation_hits,
            "total_cases": len(cases),
            "accuracy": round(reconciliation_hits / len(cases), 4),
        },
        "strategies": strategies,
    }


def format_markdown(report: dict[str, Any]) -> str:
    """Render the evaluation summary as a GitHub-flavored Markdown report."""
    ext = report["extraction"]
    rec = report["reconciliation"]
    lines = [
        "# Báo cáo đánh giá InvoiceIQ (25 ca Golden Benchmark)",
        "",
        "## 1. Trích xuất chứng từ & Đối soát Backend",
        "",
        "| Hạng mục | Kết quả | Độ chính xác |",
        "|---|---|---|",
        f"| Trích xuất PDF mẫu | {ext['pdf']['exact_fields']}/{ext['pdf']['total_fields']} trường | {ext['pdf']['accuracy'] * 100:.1f}% |",
        f"| Trích xuất XML mẫu | {ext['xml']['exact_fields']}/{ext['xml']['total_fields']} trường | {ext['xml']['accuracy'] * 100:.1f}% |",
        f"| Đối soát 3 bên (Backend) | {rec['cases_passed']}/{rec['total_cases']} ca | {rec['accuracy'] * 100:.1f}% |",
        "",
        "## 2. So sánh 3 chiến lược điều tra (PRD Mục 7)",
        "",
        "| Chiến lược | Đạt chuẩn | Độ chính xác | Dẫn nguồn hợp lệ | Tổng lượt gọi | TB lượt/ca | TB độ trễ (ms) | Cặp T02/T03 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for name, s in report["strategies"].items():
        pair = "Đạt" if s["t02_t03_pair_pass"] else "Chưa đạt"
        lines.append(
            f"| `{name}` | {s['cases_passed']}/{s['total_cases']} | {s['accuracy'] * 100:.1f}% | "
            f"{s['citation_grounding_rate'] * 100:.1f}% | {s['total_tool_calls']} | "
            f"{s['avg_tool_calls']} | {s['avg_latency_ms']} | {pair} |"
        )
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    import sys

    summary = run_eval()
    if "--markdown" in sys.argv:
        print(format_markdown(summary))
    else:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
