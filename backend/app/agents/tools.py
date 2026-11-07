"""Per-run MCP service. Its zero-argument tools cannot access another case."""

import asyncio
from datetime import timedelta

from mcp.server.fastmcp import FastMCP
from mcp.shared.memory import create_connected_server_and_client_session


def build_server(snapshot: dict) -> FastMCP:
    server = FastMCP("InvoiceIQ", log_level="ERROR")

    @server.tool()
    def read_documents() -> list[dict]:
        """Read quantities, prices, and receipts at this run's cutoff."""
        return snapshot["lines"]

    @server.tool()
    def search_emails() -> list[dict]:
        """Read the supplier's messages for the current order."""
        return snapshot.get("emails", []) if snapshot.get("email", True) else []

    @server.tool()
    def read_policies() -> list[dict]:
        """Fetch relevant policy passages for the current discrepancy."""
        from app.knowledge import retrieve_policies

        query = "chênh lệch giao hàng nhập kho"
        if any(item["unit_price"] != item["po_price"] for item in snapshot["lines"]):
            query += " chênh lệch đơn giá"
        return retrieve_policies(query, snapshot.get("policies", []))

    return server


async def _fetch(server: FastMCP, name: str) -> list[dict]:
    async with create_connected_server_and_client_session(
        server, read_timeout_seconds=timedelta(seconds=5)
    ) as client:
        response = await client.call_tool(name, arguments={})
    body = response.structuredContent or {}
    if response.isError or not isinstance(body.get("result"), list):
        raise ConnectionError("Tool failed or returned an invalid collection")
    return body["result"]


def call_tool(name: str, snapshot: dict) -> list[dict]:
    # The synchronous worker owns the event loop for this short MCP session.
    try:
        return asyncio.run(_fetch(build_server(snapshot), name))
    except ExceptionGroup as exc:
        raise ConnectionError("MCP session failed") from exc
