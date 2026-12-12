"""Orders MCP server for Cymbal Home & Garden (Chapter 4).

One read-only tool: where is this customer's order? It shares the returns
server's rules for identity (from the verified token, never from arguments),
small outputs and structured errors.
"""
import os
import sys

from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from cymbal.auth import deployed_auth
from cymbal.orders import find_order

verifier, auth = deployed_auth()
server = MCPServer("cymbal-orders", token_verifier=verifier, auth=auth)

_LOCAL_CUSTOMER: str | None = None     # set only when run over stdio for one customer


def current_customer_id() -> str:
    """The signed-in customer: from the verified token, never from the model."""
    token = get_access_token()
    if token is not None and token.subject:
        return token.subject
    if _LOCAL_CUSTOMER:
        return _LOCAL_CUSTOMER
    raise PermissionError("No authenticated customer on this request.")


@server.tool(annotations=ToolAnnotations(read_only_hint=True))
def get_order_status(order_number: str) -> dict:
    """Say where each item of one order is: delivered (with the date) or on its way.

    Use this for questions such as "where is my order?". It does not show
    returns; call get_return_options for those.
    """
    order = find_order(order_number, customer_id=current_customer_id())
    if order is None:
        return {"ok": False, "error": "ORDER_NOT_FOUND",
                "message": "No order with that number for this customer.",
                "next_step": "Ask the customer to check the order number."}
    items = [{"line_id": l.id, "product": l.name,
              "status": "delivered" if l.delivered else "on_its_way",
              "delivered_on": str(l.delivered) if l.delivered else None}
             for l in order.lines]
    return {"ok": True, "order_number": order.number, "items": items[:20]}


if __name__ == "__main__":
    if "--stdio" in sys.argv:
        _LOCAL_CUSTOMER = os.environ["CYMBAL_CUSTOMER"]
        server.run(transport="stdio")
    else:
        server.run(transport="streamable-http", host="0.0.0.0",
                   port=int(os.environ.get("PORT", "8080")), stateless_http=True)
