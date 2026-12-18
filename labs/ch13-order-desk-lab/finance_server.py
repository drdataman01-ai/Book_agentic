"""Finance's credit tools, as an MCP server (owner: Finance).

    python finance_server.py            # streamable HTTP on port 8095
    python finance_server.py --stdio
"""
import os
import sys

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from harbor.finance import Finance

VERSION = "finance-tools 1.4.0"
server = MCPServer("harbor-finance")


@server.tool(annotations=ToolAnnotations(read_only_hint=True))
def check_credit(customer_id: str, amount: float) -> dict:
    """Check an order amount against the customer's available credit. Returns ok or over_limit."""
    return Finance().check_credit(customer_id, amount)


@server.tool(annotations=ToolAnnotations(read_only_hint=False, idempotent_hint=False))
def request_increase(customer_id: str, amount: float, reason: str) -> dict:
    """Ask a credit manager to approve an order above the limit. Files a request; the answer comes later."""
    return Finance().request_increase(customer_id, amount, reason)


if __name__ == "__main__":
    if "--stdio" in sys.argv:
        server.run(transport="stdio")
    else:
        server.run(transport="streamable-http", host="0.0.0.0", port=int(os.environ.get("PORT", "8095")),
                   stateless_http=True)
