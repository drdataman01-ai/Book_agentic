"""Code-set MCP server for Larkspur Health (Chapter 10; owner: HIM coding standards).

Two read-only tools over the code set in force. The coding agent uses them
to turn what a physician wrote into a code; every call is recorded in
out_tool_calls.

    python code_set_server.py          # streamable HTTP on port 8102
    python code_set_server.py --stdio  # how the agent starts it
"""
import os
import sys

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from larkspur import codeset

server = MCPServer("larkspur-code-set")
READ = ToolAnnotations(read_only_hint=True)


@server.tool(annotations=READ)
def search_codes(term: str, limit: int = 5) -> dict:
    """Diagnosis codes matching a term as a physician wrote it, best match first.
    A code with billable=false is a category header and cannot be reported."""
    return {"query": term, "code_set": codeset.CODE_SET,
            "matches": codeset.search(term, max(1, min(int(limit), 10)))}


@server.tool(annotations=READ)
def code_details(code: str) -> dict:
    """The description, billable flag and severity level of one code."""
    c = codeset.codes().get(code.strip().upper())
    if c is None:
        return {"ok": False, "error": "CODE_NOT_IN_CODE_SET", "code_set": codeset.CODE_SET}
    return {"ok": True, "code_set": codeset.CODE_SET, "code": c["code"], "description": c["description"],
            "billable": c["billable"], "severity": c["severity"]}


if __name__ == "__main__":
    if "--stdio" in sys.argv:
        server.run(transport="stdio")
    else:
        server.run(transport="streamable-http", host="0.0.0.0", port=int(os.environ.get("PORT", "8102")),
                   stateless_http=True)
