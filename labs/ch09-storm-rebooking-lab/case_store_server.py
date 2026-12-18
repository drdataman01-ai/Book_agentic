"""Case-store MCP server for Coral Air (Chapter 9; owner: contact-centre platform).

The disruption case is the system of record that every channel and every
person sees. This server is how the contact centre's own tools read cases
and take them over; the desk's agents use the same store.

    python case_store_server.py --reset        # create a case for every booking, then serve
"""
import json
import os
import sys
from pathlib import Path

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from coral.accept import create_cases
from coral.store import CaseStore

LAB = Path(__file__).resolve().parent
server = MCPServer("coral-case-store")
store = CaseStore(LAB / "data" / "cases.db")


@server.tool(annotations=ToolAnnotations(read_only_hint=True))
def get_case(case_id: str) -> dict:
    """One case: stage, owner, needs, hold, itinerary, compensation and history."""
    try:
        return {"ok": True, "case": store.get(case_id)[0].model_dump(mode="json")}
    except KeyError:
        return {"ok": False, "error": "NOT_FOUND"}


@server.tool(annotations=ToolAnnotations(read_only_hint=True))
def list_cases(stage: str = "human") -> dict:
    """Case IDs at one stage, e.g. the contact centre's queue (stage "human")."""
    return {"ok": True, "cases": [c.case_id for c in store.all_cases() if c.stage == stage]}


@server.tool()
def take_over(case_id: str, person: str, note: str) -> dict:
    """A contact-centre agent takes a case from whichever agent owns it now."""
    try:
        case, _ = store.get(case_id)
        new = store.hand_off(case_id, case.owner, "human", person, note)
        return {"ok": True, "case": new.model_dump(mode="json")}
    except (KeyError, ValueError, PermissionError) as e:
        return {"ok": False, "error": type(e).__name__, "message": str(e)}


if __name__ == "__main__":
    if "--reset" in sys.argv:
        (LAB / "data" / "cases.db").unlink(missing_ok=True)
        store = CaseStore(LAB / "data" / "cases.db")
        bookings = json.loads((LAB / "data/bookings.json").read_text())
        store.load_bookings(bookings)
        create_cases(store, bookings, json.loads((LAB / "data/flights.json").read_text()))
        print(f"created {len(bookings)} cases", file=sys.stderr)
    if "--stdio" in sys.argv:
        server.run(transport="stdio")
    else:
        server.run(transport="streamable-http", host="0.0.0.0",
                   port=int(os.environ.get("PORT", "8081")), stateless_http=True)
