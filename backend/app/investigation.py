"""Read-only investigation entry point and allowlisted LLM tool planner."""

import json
import os
from collections.abc import Callable

import httpx

from app.agents.graph import run_investigation_graph
from app.agents.synthesis import extract_schedule as _schedule
from app.agents.synthesis import synthesize_report as _synthesize
from app.agents.synthesis import verify_structured_email_claims
from app.agents.tools import call_tool as mcp_call_tool

MAX_CALLS = 6
TOOLS = {
    "read_documents": "Read the linked invoice, purchase order and receipt lines.",
    "search_emails": "Look for expected delivery dates in supplier messages.",
    "read_policies": "Look up internal rules for unresolved or price discrepancies.",
}


def read_tool(name: str, snapshot: dict) -> list[dict]:
    """The entire tool surface, executed through a per-run read-only MCP session."""
    if name not in TOOLS:
        raise ValueError("Unknown tool")
    return mcp_call_tool(name, snapshot)


def _compute_cost(usage: dict | None) -> dict | None:
    if not isinstance(usage, dict):
        return None
    prompt = int(usage.get("prompt_tokens") or 0)
    completion = int(usage.get("completion_tokens") or 0)
    if prompt == 0 and completion == 0:
        return None
    in_rate = float(os.getenv("IQ_LLM_INPUT_PER_1M", "0.15"))
    out_rate = float(os.getenv("IQ_LLM_OUTPUT_PER_1M", "0.60"))
    return {
        "prompt_tokens": prompt,
        "completion_tokens": completion,
        "cost_usd": round((prompt * in_rate + completion * out_rate) / 1_000_000, 6),
    }


def choose_tool(
    options: list[str], context: dict, model: str, base_url: str
) -> tuple[str, dict | None]:
    """Ask a chat-completions endpoint for one strictly allowlisted tool call."""
    headers = {}
    if key := os.getenv("IQ_LLM_API_KEY"):
        headers["Authorization"] = f"Bearer {key}"
    response = httpx.post(
        base_url.rstrip("/") + "/chat/completions",
        headers=headers,
        timeout=4.0,
        json={
            "model": model,
            "messages": [
                {
                    "role": "system",
                    "content": "Investigate the invoice exception. Pick one available read tool based on the mismatch and previous observations. Do not approve or edit anything.",
                },
                {"role": "user", "content": json.dumps(context)},
            ],
            "tools": [
                {
                    "type": "function",
                    "function": {
                        "name": name,
                        "description": TOOLS[name],
                        "parameters": {
                            "type": "object",
                            "properties": {},
                            "additionalProperties": False,
                        },
                    },
                }
                for name in options
            ],
            "tool_choice": "required",
            "parallel_tool_calls": False,
        },
    )
    response.raise_for_status()
    payload = response.json()
    calls = payload["choices"][0]["message"]["tool_calls"]
    if len(calls) != 1:
        raise ValueError("Expected one tool call")
    call = calls[0]["function"]
    if call["name"] not in options or json.loads(call["arguments"]) != {}:
        raise ValueError("Invalid tool request")
    return call["name"], _compute_cost(payload.get("usage"))


def investigate(snapshot: dict, result: dict, reserve: Callable[[str], bool]) -> dict:
    """Reserve each attempt durably. The caller may reject after a lease change."""
    if result["status"] != "review":
        return {
            "summary": "Không cần điều tra.",
            "claims": [],
            "manual": False,
            "tools": [],
            "mode": "skipped",
            "email_ref": None,
        }

    issues = [line for line in result["lines"] if line["status"] != "matched"]
    model, base = os.getenv("IQ_LLM_MODEL"), os.getenv("IQ_LLM_BASE_URL")
    mode = "llm" if model and base else "offline"
    return run_investigation_graph(
        snapshot=snapshot,
        result=result,
        issues=issues,
        mode=mode,
        model=model,
        base_url=base,
        max_calls=MAX_CALLS,
        reserve=reserve,
        read_tool=read_tool,
        choose_tool=choose_tool,
        extract_schedule=_schedule,
        synthesize_report=_synthesize,
    )


__all__ = [
    "MAX_CALLS",
    "TOOLS",
    "_schedule",
    "_synthesize",
    "choose_tool",
    "investigate",
    "read_tool",
    "verify_structured_email_claims",
]
