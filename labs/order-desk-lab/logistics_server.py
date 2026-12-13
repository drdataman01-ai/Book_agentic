"""Logistics' delivery options, as an MCP server (owner: Logistics).

    python logistics_server.py          # streamable HTTP on port 8096
    python logistics_server.py --stdio
"""
import os
import sys

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from harbor.logistics import delivery_options as options

VERSION = os.environ.get("LOGISTICS_VERSION", "logistics-tools 2.0.0")
server = MCPServer("harbor-logistics")


@server.tool(annotations=ToolAnnotations(read_only_hint=True))
def delivery_options(warehouse: str, ship_to: str, units: int, ship_date: str) -> list[dict]:
    """What the carriers can deliver from one warehouse to a city, and when, fastest first."""
    return options(warehouse, ship_to, units, ship_date)


if __name__ == "__main__":
    if "--stdio" in sys.argv:
        server.run(transport="stdio")
    else:
        server.run(transport="streamable-http", host="0.0.0.0", port=int(os.environ.get("PORT", "8096")),
                   stateless_http=True)
