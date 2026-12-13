"""Mock identity-verification vendor, as an MCP server (Chapter 10; owner: Compliance)."""
import os
import sys

from mcp.server.mcpserver import MCPServer

from kestrel import vendors

server = MCPServer("mock-identity-vendor")


@server.tool()
def verify_identity(name: str, dob: str, id_number: str) -> dict:
    """Verify one person against the vendor's records. Returns verified or failed, with a reference."""
    return vendors.verify_identity(name, dob, id_number)


if __name__ == "__main__":
    if "--stdio" in sys.argv:
        server.run(transport="stdio")
    else:
        server.run(transport="streamable-http", host="0.0.0.0", port=int(os.environ.get("PORT", "8091")),
                   stateless_http=True)
