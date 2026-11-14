"""LangGraph state machine for read-only InvoiceIQ discrepancy investigation."""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any, TypedDict

import httpx
from langgraph.graph import END, START, StateGraph

from app.agents.telemetry import child_span, span


class InvestigationState(TypedDict):
    snapshot: dict[str, Any]
    result: dict[str, Any]
    issues: list[dict[str, Any]]
    quantity_issue: bool
    price_issue: bool
    pending: list[str]
    next_tool: str | None
    mode: str
    model: str | None
    base_url: str | None
    observations: dict[str, Any]
    data: dict[str, list[dict[str, Any]]]
    trace: list[str]
    events: list[dict[str, Any]]
    usage: dict[str, Any]
    stop: str | None
    report: dict[str, Any]


def run_investigation_graph(
    *,
    snapshot: dict[str, Any],
    result: dict[str, Any],
    issues: list[dict[str, Any]],
    mode: str,
    model: str | None,
    base_url: str | None,
    max_calls: int,
    reserve: Callable[[str], bool],
    read_tool: Callable[[str, dict[str, Any]], list[dict[str, Any]]],
    choose_tool: Callable[[list[str], dict[str, Any], str, str], str],
    extract_schedule: Callable[[list[dict[str, Any]]], dict[str, set[str]]],
    synthesize_report: Callable[
        [
            dict[str, Any],
            list[dict[str, Any]],
            dict[str, list[dict[str, Any]]],
            list[str],
            str,
            str | None,
        ],
        dict[str, Any],
    ],
) -> dict[str, Any]:
    quantity_issue = any(line.get("difference_qty") for line in issues)
    price_issue = any(line.get("price_delta") for line in issues)
    pending = ["read_documents", "search_emails", "read_policies"]
    if not any((line.get("difference_qty") or 0) > 0 for line in issues):
        pending.remove("search_emails")

    def plan_node(state: InvestigationState) -> dict[str, Any]:
        options = state["pending"]
        if not options:
            return {"next_tool": None}
        chosen = options[0]
        next_mode = state["mode"]
        usage = dict(state["usage"])
        if (
            next_mode == "llm"
            and len(options) > 1
            and state["model"]
            and state["base_url"]
        ):
            context = {
                "quantity_mismatch": state["quantity_issue"],
                "price_mismatch": state["price_issue"],
                "previous_observations": state["observations"],
            }
            with child_span("invoiceiq.planner", as_type="generation") as meta:
                try:
                    raw = choose_tool(
                        options, context, state["model"], state["base_url"]
                    )
                    if isinstance(raw, tuple):
                        chosen, call_usage = raw
                        if call_usage:
                            usage["prompt_tokens"] += call_usage.get("prompt_tokens", 0)
                            usage["completion_tokens"] += call_usage.get(
                                "completion_tokens", 0
                            )
                            if call_usage.get("cost_usd") is not None:
                                usage["cost_usd"] = round(
                                    (usage["cost_usd"] or 0.0)
                                    + float(call_usage["cost_usd"]),
                                    6,
                                )
                    else:
                        chosen = raw
                    meta.update({"chosen": chosen, "status": "ok"})
                except (httpx.HTTPError, ValueError, IndexError, KeyError, TypeError):
                    next_mode = "offline_fallback"
                    meta.update({"status": "fallback"})
        return {"next_tool": chosen, "mode": next_mode, "usage": usage}

    def execute_node(state: InvestigationState) -> dict[str, Any]:
        name = state["next_tool"]
        if not name:
            return {}
        trace = list(state["trace"])
        events = list(state["events"])
        data = dict(state["data"])
        observations = dict(state["observations"])
        pending_next = list(state["pending"])
        stop = state["stop"]

        for attempt in range(3):
            if len(trace) >= max_calls or not reserve(name):
                events.append(
                    {
                        "seq": len(events) + 1,
                        "tool": name,
                        "attempt": attempt + 1,
                        "status": "budget_blocked",
                        "latency_ms": 0.0,
                        "result_count": None,
                    }
                )
                stop = "budget"
                break
            trace.append(name)
            started = time.perf_counter()
            with child_span(f"mcp.{name}", as_type="tool") as tool_meta:
                try:
                    rows = read_tool(name, state["snapshot"])
                except (TimeoutError, ConnectionError, httpx.TransportError):
                    elapsed = round((time.perf_counter() - started) * 1000, 2)
                    tool_meta.update(
                        {"status": "retryable_error", "latency_ms": elapsed}
                    )
                    events.append(
                        {
                            "seq": len(events) + 1,
                            "tool": name,
                            "attempt": attempt + 1,
                            "status": "retryable_error",
                            "latency_ms": elapsed,
                            "result_count": None,
                        }
                    )
                    if attempt == 2:
                        stop = "unavailable"
                    continue
                elapsed = round((time.perf_counter() - started) * 1000, 2)
                tool_meta.update(
                    {"status": "ok", "latency_ms": elapsed, "result_count": len(rows)}
                )
            events.append(
                {
                    "seq": len(events) + 1,
                    "tool": name,
                    "attempt": attempt + 1,
                    "status": "ok",
                    "latency_ms": elapsed,
                    "result_count": len(rows),
                }
            )
            data[name] = rows
            observations[name] = {"count": len(rows)}
            if name == "search_emails":
                observations[name]["forecasts"] = len(extract_schedule(rows))
            break

        if not stop and name in pending_next:
            pending_next.remove(name)
            if (
                pending_next == ["read_policies"]
                and len(state["issues"]) == 1
                and not state["price_issue"]
            ):
                forecasts = extract_schedule(data.get("search_emails", []))
                if len(set().union(*forecasts.values())) == 1:
                    pending_next = []

        return {
            "trace": trace,
            "events": events,
            "data": data,
            "observations": observations,
            "pending": pending_next,
            "stop": stop,
            "next_tool": None,
        }

    def route_after_execute(state: InvestigationState) -> str:
        if state["stop"] or not state["pending"]:
            return "synthesize"
        return "plan"

    def synthesize_node(state: InvestigationState) -> dict[str, Any]:
        report = synthesize_report(
            state["snapshot"],
            state["issues"],
            state["data"],
            state["trace"],
            state["mode"],
            state["stop"],
        )
        report["events"] = state["events"]
        report["latency_ms"] = round(sum(ev["latency_ms"] for ev in state["events"]), 2)
        report["usage"] = {
            "prompt_tokens": state["usage"]["prompt_tokens"],
            "completion_tokens": state["usage"]["completion_tokens"],
        }
        report["cost_usd"] = state["usage"]["cost_usd"]
        return {"report": report}

    builder = StateGraph(InvestigationState)
    builder.add_node("plan", plan_node)
    builder.add_node("execute", execute_node)
    builder.add_node("synthesize", synthesize_node)
    builder.add_edge(START, "plan")
    builder.add_edge("plan", "execute")
    builder.add_conditional_edges(
        "execute",
        route_after_execute,
        {"plan": "plan", "synthesize": "synthesize"},
    )
    builder.add_edge("synthesize", END)
    graph = builder.compile()

    initial: InvestigationState = {
        "snapshot": snapshot,
        "result": result,
        "issues": issues,
        "quantity_issue": quantity_issue,
        "price_issue": price_issue,
        "pending": pending,
        "next_tool": None,
        "mode": mode,
        "model": model,
        "base_url": base_url,
        "observations": {},
        "data": {},
        "trace": [],
        "events": [],
        "usage": {"prompt_tokens": 0, "completion_tokens": 0, "cost_usd": None},
        "stop": None,
        "report": {},
    }

    with span("invoiceiq.investigate") as metadata:
        final = graph.invoke(initial)
        report = final["report"]
        metadata.update(
            {
                "mode": report["mode"],
                "tool_count": len(report["tools"]),
                "manual": report["manual"],
                "stop_reason": report["stop_reason"] or "none",
            }
        )
        return report
