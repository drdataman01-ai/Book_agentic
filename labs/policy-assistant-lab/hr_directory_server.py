"""HR directory MCP server for Alder & Finch (Chapter 5; owner: HR Systems).

One read-only tool. Step 2 of the grounded design calls it from code, with
the e-mail address that the company's sign-in verified, to learn the
employee's country, grade and manager status. No model ever calls it, and
the agent never chooses these values.
"""
import json
import os
import sys
from pathlib import Path

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

DIRECTORY = json.loads((Path(__file__).resolve().parent / "data" / "directory.json").read_text())
server = MCPServer("af-hr-directory")


@server.tool(annotations=ToolAnnotations(read_only_hint=True))
def get_profile(email: str) -> dict:
    """Return the country, grade and manager status of the employee with this e-mail."""
    emp = DIRECTORY.get(email.strip().lower())
    if emp is None:
        return {"ok": False, "error": "NOT_FOUND"}
    return {"ok": True, "email": emp["email"], "country": emp["country"],
            "grade": emp["grade"], "is_manager": emp["is_manager"]}


if __name__ == "__main__":
    if "--stdio" in sys.argv:
        server.run(transport="stdio")
    else:
        server.run(transport="streamable-http", host="0.0.0.0",
                   port=int(os.environ.get("PORT", "8080")), stateless_http=True)
