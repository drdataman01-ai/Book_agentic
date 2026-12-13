"""Mock sanctions-screening vendor, as an MCP server (Chapter 10; owner: Compliance)."""
import os
import sys

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from kestrel import vendors

server = MCPServer("mock-sanctions-vendor")


@server.tool()
def screen_sanctions(name: str, dob: str = "") -> dict:
    """Screen a person's or business's name against the sanctions list. Returns possible matches."""
    return vendors.screen_sanctions(name, dob)


@server.tool(annotations=ToolAnnotations(read_only_hint=True))
def match_details(entry_id: str) -> dict:
    """Details of one sanctions-list entry, for analysing a possible match."""
    return vendors.match_details(entry_id)


if __name__ == "__main__":
    if "--stdio" in sys.argv:
        server.run(transport="stdio")
    else:
        server.run(transport="streamable-http", host="0.0.0.0", port=int(os.environ.get("PORT", "8092")),
                   stateless_http=True)
