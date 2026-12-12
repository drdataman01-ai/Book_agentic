"""Orders and returns for the returns MCP server, with synthetic sample data.

The functions mirror what the order-management team's system offers: look up
one customer's order, and record returns. Dates are relative to today so the
sample data and the tests keep working on any day.
"""
from dataclasses import dataclass, field
from datetime import date, timedelta
from itertools import count


@dataclass(frozen=True)
class Line:
    id: str
    name: str
    qty: int
    price: float
    delivered: date | None          # None while the item is still on its way


@dataclass(frozen=True)
class Order:
    number: str
    customer_id: str
    lines: tuple[Line, ...]


def _days_ago(n: int) -> date:
    return date.today() - timedelta(days=n)


# Sample data. A20417 is the order in the Chapter 1 story: the patio chair set
# is already being returned, and one of the two rose bushes is not needed.
_ORDERS = {
    "A20417": Order("A20417", "C-1042", (
        Line("L1", "Patio chair set, 4 chairs", 1, 389.00, _days_ago(21)),
        Line("L2", "Rose bush 'Iceberg', 3-gallon", 2, 24.00, _days_ago(12)),
    )),
    "A18850": Order("A18850", "C-1042", (
        Line("L1", "Cordless hedge trimmer", 1, 289.00, _days_ago(30)),
        Line("L2", "Garden hose, 50 ft", 1, 39.00, _days_ago(120)),
        Line("L3", "Raised bed kit", 1, 129.00, None),
    )),
    "A21003": Order("A21003", "C-2210", (
        Line("L1", "Bag of potting mix, 40 qt", 3, 14.50, _days_ago(5)),
    )),
}


def find_order(order_number: str, customer_id: str) -> Order | None:
    """Return the order only if it belongs to this customer; otherwise None.

    A wrong customer and a wrong number look the same to the caller, so the
    answer never reveals that someone else's order exists.
    """
    order = _ORDERS.get(order_number.strip().upper())
    if order is None or order.customer_id != customer_id:
        return None
    return order


@dataclass
class ReturnsStore:
    """Returns recorded so far, keyed by return id and by idempotency key."""
    _by_key: dict = field(default_factory=dict)
    _returns: list = field(default_factory=list)
    _ids: count = field(default_factory=lambda: count(5001))

    def get(self, idempotency_key: str) -> dict | None:
        return self._by_key.get(idempotency_key)

    def open_returns(self, order_number: str, line_id: str | None = None) -> list[dict]:
        """Returns on this order (and line) that have not been rejected."""
        return [r for r in self._returns
                if r["order_number"] == order_number
                and (line_id is None or r["line_id"] == line_id)
                and r["status"] != "rejected"]

    def quantity_in_returns(self, order_number: str, line_id: str) -> int:
        return sum(r["quantity"] for r in self.open_returns(order_number, line_id))

    def create(self, customer_id, order_number, line_id, product, quantity,
               reason, refund, status, key, review_note="") -> dict:
        record = {
            "ok": True,
            "return_id": f"R-{next(self._ids)}",
            "customer_id": customer_id,
            "order_number": order_number,
            "line_id": line_id,
            "product": product,
            "quantity": quantity,
            "reason": reason,
            "refund": refund,
            "status": status,
            "next_step": ("Refund issued to the original payment method within 3 business days."
                          if status == "approved" else
                          "A returns specialist will review this refund within one business day."),
        }
        if status == "pending_review":
            record["review_note"] = review_note[:300]   # for the specialist (step 6)
        self._returns.append(record)
        self._by_key[key] = record
        return record

    def find(self, return_id: str) -> dict | None:
        return next((r for r in self._returns if r["return_id"] == return_id), None)

    def pending_review(self) -> list[dict]:
        """Refunds waiting for a returns specialist, oldest first."""
        return [r for r in self._returns if r["status"] == "pending_review"]

    def add_existing(self, record: dict) -> None:
        """Load a return that was started before (for example, on the web form)."""
        self._returns.append(record)


returns_store = ReturnsStore()

# The patio chair set was sent back six days ago through the web form. The
# package is with the carrier; the refund is issued when the warehouse scans it.
returns_store.add_existing({
    "ok": True, "return_id": "R-4987", "customer_id": "C-1042",
    "order_number": "A20417", "line_id": "L1",
    "product": "Patio chair set, 4 chairs", "quantity": 1,
    "reason": "not_needed", "refund": 389.00, "status": "in_transit",
    "next_step": "Refund issued when the warehouse receives the package.",
})


# ----------------------------------------------------------------------
# Steps 6 and 7 happen in order management, never in the agent.

PAYMENTS: list[dict] = []           # refunds paid to customers' cards


def decide(return_id: str, approve: bool, reason: str, reviewer: str) -> dict:
    """Step 6: a returns specialist approves or rejects a queued refund."""
    record = returns_store.find(return_id)
    if record is None or record["status"] != "pending_review":
        return {"ok": False, "error": "NOT_PENDING",
                "message": "This return is not waiting for review."}
    record["status"] = "approved" if approve else "rejected"
    record["decision"] = {"by": reviewer, "reason": reason}
    pay_if_ready(record)
    return {"ok": True, "return_id": return_id, "status": record["status"]}


def receive(return_id: str) -> None:
    """The warehouse scans a returned package (step 7's trigger)."""
    record = returns_store.find(return_id)
    record["received"] = True
    if record["status"] == "in_transit":
        record["status"] = "approved"   # sent back through the web form
    pay_if_ready(record)


def pay_if_ready(record: dict) -> None:
    """Step 7: pay once the return is approved and the item has arrived.

    The amount is the one the returns server worked out; nothing the agent
    wrote reaches this function.
    """
    if record["status"] == "approved" and record.get("received") \
            and not record.get("paid"):
        record["paid"] = True
        PAYMENTS.append({"return_id": record["return_id"],
                         "customer_id": record["customer_id"],
                         "amount": record["refund"]})
