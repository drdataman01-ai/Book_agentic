"""EHR MCP server for Larkspur Health (Chapter 10; owner: the EHR team).

Three read-only tools. The snapshot job (code) is its only caller: the
coding agent never reads the live chart, only the frozen snapshot in the
input tables.

    python ehr_server.py               # streamable HTTP on port 8101
    python ehr_server.py --stdio       # how snapshot.py starts it
"""
import os
import sys

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from larkspur import ehr

VERSION = "ehr_server@1.2"
server = MCPServer("larkspur-ehr")
READ = ToolAnnotations(read_only_hint=True)


@server.tool(annotations=READ)
def discharged_encounters(start_date: str, end_date: str) -> dict:
    """Inpatient encounters discharged between two dates (YYYY-MM-DD, inclusive)."""
    return {"ok": True, "server": VERSION, "encounter_ids": ehr.discharged(start_date, end_date)}


@server.tool(annotations=READ)
def encounter(encounter_id: str) -> dict:
    """Administrative facts of one stay: facility, dates, payer class, disposition, patient reference."""
    e = ehr.encounter(encounter_id)
    return {"ok": e is not None, "server": VERSION, "encounter": e}


@server.tool(annotations=READ)
def chart_documents(encounter_id: str, as_of: str) -> dict:
    """Every document signed at or before as_of ('YYYY-MM-DD HH:MM:SS'), with author role and paragraphs."""
    try:
        docs = ehr.documents(encounter_id, as_of)
    except ValueError:
        return {"ok": False, "error": "as_of must be 'YYYY-MM-DD HH:MM:SS'"}
    return {"ok": True, "server": VERSION, "as_of": as_of, "documents": docs}


if __name__ == "__main__":
    if "--stdio" in sys.argv:
        server.run(transport="stdio")
    else:
        server.run(transport="streamable-http", host="0.0.0.0", port=int(os.environ.get("PORT", "8101")),
                   stateless_http=True)
