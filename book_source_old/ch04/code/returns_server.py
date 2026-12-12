"""Returns MCP server for Cymbal Home & Garden (Chapter 5), abridged.

Task-shaped tools; identity from the verified access token, never from
arguments; enumerated inputs; refund policy enforced here, once;
idempotent writes; structured, actionable errors.
"""
from datetime import date, timedelta
from typing import Literal

from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from cymbal.orders import find_order, returns_store

server = MCPServer("cymbal-returns")  # auth settings: see the repository

RETURN_WINDOW = timedelta(days=90)
AUTO_REFUND_LIMIT = 150.00              # above this, a person must approve
Reason = Literal["damaged", "defective", "wrong_item", "not_needed", "late"]


def current_customer_id() -> str:
    token = get_access_token()          # set by the server's auth middleware
    if token is None or not token.subject:
        raise PermissionError("No authenticated customer on this request.")
    return token.subject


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
                     "status": r["status"], "refund": r["refund"]}
                    for r in returns_store.open_returns(order.number)]
    return {"ok": True, "order_number": order.number,
            "returnable_lines": lines[:20], "open_returns": open_returns}


WRITE = ToolAnnotations(destructive_hint=False, idempotent_hint=True)


@server.tool(annotations=WRITE)
def start_return(order_number: str, line_id: str, quantity: int,
                 reason: Reason, idempotency_key: str) -> dict:
    """Start a return for one order line and say what happens next.

    Refunds up to $150 are approved automatically; larger ones are queued
    for a person and the customer should expect an answer within one day.
    An item that is already being returned cannot be returned again.
    Safe to retry with the same idempotency_key.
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
    return returns_store.create(customer, order.number, line_id, quantity,
                                reason, refund, status, key=idempotency_key)


if __name__ == "__main__":
    server.run(transport="streamable-http")
