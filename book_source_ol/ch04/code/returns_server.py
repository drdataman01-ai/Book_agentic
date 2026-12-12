"""Returns MCP server for Cymbal Home & Garden (Chapter 4).

Task-shaped tools; identity from the verified access token, never from
arguments; enumerated inputs; refund policy enforced here, once;
idempotent writes; structured, actionable errors.
"""
import os
import sys
from datetime import date, timedelta
from typing import Literal

from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from cymbal.auth import deployed_auth
from cymbal.orders import decide, find_order, returns_store

verifier, auth = deployed_auth()          # (None, None) when run locally
server = MCPServer("cymbal-returns", token_verifier=verifier, auth=auth)

RETURN_WINDOW = timedelta(days=90)
AUTO_REFUND_LIMIT = 150.00              # above this, a person must approve
Reason = Literal["damaged", "defective", "wrong_item", "not_needed", "late"]
_LOCAL_CUSTOMER: str | None = None     # set only when run over stdio for one customer


def current_customer_id() -> str:
    """The signed-in customer: from the verified token, never from the model."""
    token = get_access_token()          # set by the server's auth middleware
    if token is not None and token.subject:
        return token.subject
    if _LOCAL_CUSTOMER:                 # local development: one customer per process
        return _LOCAL_CUSTOMER
    raise PermissionError("No authenticated customer on this request.")


def _error(code: str, message: str, next_step: str) -> dict:
    return {"ok": False, "error": code, "message": message,
            "next_step": next_step}


def _not_found() -> dict:
    return _error("ORDER_NOT_FOUND",
                  "No order with that number for this customer.",
                  "Ask the customer to check the order number.")


@server.tool(annotations=ToolAnnotations(read_only_hint=True))
def get_return_options(order_number: str) -> dict:
    """List what the customer can still return on one order, and open returns.

    Use this before start_return. Returns at most 20 lines, each with
    line_id, product name, returnable quantity, price and the last return
    date, plus the returns already under way and their status.
    """
    order = find_order(order_number, customer_id=current_customer_id())
    if order is None:
        return _not_found()
    lines = []
    for l in order.lines:
        left = l.qty - returns_store.quantity_in_returns(order.number, l.id)
        in_window = l.delivered and date.today() <= l.delivered + RETURN_WINDOW
        if in_window and left > 0:
            lines.append({"line_id": l.id, "product": l.name, "qty": left,
                          "price": l.price,
                          "return_by": str(l.delivered + RETURN_WINDOW)})
    open_returns = [{"return_id": r["return_id"], "line_id": r["line_id"],
                     "product": r["product"], "status": r["status"],
                     "refund": r["refund"]}
                    for r in returns_store.open_returns(order.number)]
    return {"ok": True, "order_number": order.number,
            "returnable_lines": lines[:20], "open_returns": open_returns}


WRITE = ToolAnnotations(destructive_hint=False, idempotent_hint=True)


@server.tool(annotations=WRITE)
def start_return(order_number: str, line_id: str, quantity: int,
                 reason: Reason, idempotency_key: str,
                 review_note: str = "") -> dict:
    """Start a return for one order line and say what happens next.

    Refunds up to $150 are approved automatically; larger ones are queued
    for a returns specialist, who sees review_note: one sentence on what
    the customer said. An item that is already being returned cannot be
    returned again. Safe to retry with the same idempotency_key.
    """
    customer = current_customer_id()
    if (done := returns_store.get(idempotency_key)) is not None:
        return done                         # repeat call, same result
    order = find_order(order_number, customer_id=customer)
    if order is None:
        return _not_found()
    line = next((l for l in order.lines if l.id == line_id), None)
    if not line:
        return _error("LINE_NOT_FOUND",
                      "That item is not on this customer's order.",
                      "Call get_return_options; use a listed line_id.")
    if not 1 <= quantity <= line.qty:
        return _error("BAD_QUANTITY", f"Quantity must be 1 to {line.qty}.",
                      "Confirm the quantity with the customer.")
    if quantity > line.qty - returns_store.quantity_in_returns(order.number,
                                                                line.id):
        return _error("ALREADY_RETURNING",
                      "A return for this item is already under way.",
                      "Give the customer the open return's status.")
    if not line.delivered or date.today() > line.delivered + RETURN_WINDOW:
        return _error("OUTSIDE_WINDOW",
                      "This item is outside the 90-day return window.",
                      "Explain the policy; offer a person if disputed.")
    refund = round(line.price * quantity, 2)
    status = "approved" if refund <= AUTO_REFUND_LIMIT else "pending_review"
    return returns_store.create(customer, order.number, line_id, line.name,
                                quantity, reason, refund, status,
                                key=idempotency_key, review_note=review_note)


# ----------------------------------------------------------------------
# Step 6: for the returns specialists' review screen, never for the agent.

@server.tool(annotations=WRITE)
def decide_refund(return_id: str, approve: bool, reason: str) -> dict:
    """Approve or reject a refund that is waiting for review."""
    token = get_access_token()
    if token is None or "returns:review" not in (token.scopes or []):
        return _error("NOT_ALLOWED", "Only returns specialists can decide refunds.",
                      "Do not retry.")
    return decide(return_id, approve, reason, reviewer=token.subject)


if __name__ == "__main__":
    if "--stdio" in sys.argv:           # started by a local agent for one customer
        _LOCAL_CUSTOMER = os.environ["CYMBAL_CUSTOMER"]
        server.run(transport="stdio")
    else:                               # deployed: identity comes from each request's token
        server.run(transport="streamable-http", host="0.0.0.0",
                   port=int(os.environ.get("PORT", "8080")), stateless_http=True)
