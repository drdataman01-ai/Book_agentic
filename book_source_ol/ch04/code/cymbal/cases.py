"""Support cases, as the CRM keeps them (owner: support operations)."""
from itertools import count

_ids = count(1)

# C-2210 already has an open complaint about order A21003, with a person.
CASES: list[dict] = [
    {"case_id": "CASE-0000", "customer_id": "C-2210", "order_number": "A21003",
     "outcome": "to_person", "summary": "Potting mix arrived split open.",
     "open": True},
]


def open_cases(customer_id: str) -> list[dict]:
    return [c for c in CASES if c["customer_id"] == customer_id and c["open"]]


def record(customer_id: str, order_number: str | None, outcome: str,
           summary: str, reply: str) -> dict:
    case = {"case_id": f"CASE-{next(_ids):04d}", "customer_id": customer_id,
            "order_number": order_number, "outcome": outcome,
            "summary": summary[:300], "reply": reply,
            "open": outcome in ("to_person", "waiting_for_review")}
    CASES.append(case)
    return case
