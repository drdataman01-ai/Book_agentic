"""Payments MCP server for Meridian Foods (Chapter 6; owner: Treasury).

One write tool, schedule_payment. It takes no bank details: payment goes to
the account on the supplier master, which only treasury can change. It
refuses a second payment of the same invoice. With SHADOW_MODE=true (the
default) it records what it would have paid and pays nothing.
"""
import os
import sys

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from meridian import payments

server = MCPServer("meridian-payments")
SHADOW = os.environ.get("SHADOW_MODE", "true").lower() != "false"


@server.tool(annotations=ToolAnnotations(destructive_hint=False, idempotent_hint=True))
def schedule_payment(invoice_key: str, supplier_id: str, amount: float, pay_by: str) -> dict:
    """Schedule payment of one approved invoice by the pay_by date (YYYY-MM-DD)."""
    return payments.schedule_payment(invoice_key, supplier_id, amount, pay_by, shadow=SHADOW)


if __name__ == "__main__":
    if "--stdio" in sys.argv:
        server.run(transport="stdio")
    else:
        server.run(transport="streamable-http", host="0.0.0.0",
                   port=int(os.environ.get("PORT", "8080")), stateless_http=True)
