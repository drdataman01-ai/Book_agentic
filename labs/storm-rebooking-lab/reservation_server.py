"""Simulated reservation MCP server for Coral Air (Chapter 9; owner: Reservation systems).

Searches, ten-minute holds that are idempotent per case, and reissue against a
live hold only, with a fixed capacity per minute and a structured BUSY answer
above it. Its clock runs from the start of the storm (06:00 on 14 February
2026) in real time. Callers are the desk's tools, which pass the verified case.

    python reservation_server.py               # streamable HTTP on port 8080
    RESERVATIONS_PER_MINUTE=6 python reservation_server.py
"""
import os
import sys

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from coral.reservations import Reservations

server = MCPServer("coral-reservations")
res = Reservations(per_minute=int(os.environ.get("RESERVATIONS_PER_MINUTE", "12")))


@server.tool(annotations=ToolAnnotations(read_only_hint=True))
def options(destination: str, travellers: int, cabin: str = "economy", after: str = "",
            arrive_by: str = "", airports: list[str] | None = None) -> dict:
    """Replacement flights with enough free seats, earliest arrival first."""
    return res.options(destination, travellers, cabin, after or None, arrive_by or None, airports)


@server.tool(annotations=ToolAnnotations(idempotent_hint=True))
def hold_seats(case_id: str, flight: str, cabin: str, travellers: int) -> dict:
    """Hold seats for ten minutes. A second call for the same case returns the live hold."""
    return res.hold_seats(case_id, flight, cabin, travellers)


@server.tool()
def release_hold(case_id: str) -> dict:
    """Release the case's hold."""
    return res.release_hold(case_id)


@server.tool()
def reissue(case_id: str, hold_id: str) -> dict:
    """Reissue the ticket against a live hold of this case."""
    return res.reissue(case_id, hold_id)


if __name__ == "__main__":
    if "--stdio" in sys.argv:
        server.run(transport="stdio")
    else:
        server.run(transport="streamable-http", host="0.0.0.0",
                   port=int(os.environ.get("PORT", "8080")), stateless_http=True)
