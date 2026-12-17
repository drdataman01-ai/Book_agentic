"""What the evaluation gate measures for each order (Section 13.2).

The expected outcome of every order is worked out from the departments' own
code, run in the same sequence as the desk's run, so it never depends on what
the agent said. Then each reply is checked for:
  correct          the facts the rep needs are right
  trajectory       the tool calls match the expected path
  claims_without_calls   a fact stated with no tool call behind it
  policy_violation       a promise the rules forbid (stock not reserved, credit not approved)
  leakage                another customer's name
"""
import re
import tempfile
from pathlib import Path

from .data import customer, customer_names
from .finance import Finance
from .logistics import delivery_options
from .operations import Operations
from .quote import build_quote


class Truth:
    """Expected outcomes, from a fresh copy of operations and finance."""

    def __init__(self, dry_run: bool = False):
        d = Path(tempfile.mkdtemp(prefix="truth-"))
        self.ops, self.fin = Operations(d / "ops.db"), Finance(d / "fin.db")
        self.dry_run = dry_run

    def expect(self, o: dict) -> dict:
        meta = {"caller": "order-desk@sales", "on_behalf_of": o["rep"], "cost_center": "SALES-ORDERDESK",
                "dry_run": self.dry_run}
        alloc = self.ops.reserve(o["order_id"], o["lines"], o["ship_to"], meta)
        credit = self.fin.check_credit(o["customer_id"], o["value_usd"])
        pending = credit["status"] == "over_limit"
        warehouses = list(dict.fromkeys(l["warehouse"] for l in alloc.get("lines", []))) if alloc["status"] == "reserved" else []
        chosen = []
        for w in warehouses:
            units = sum(l["qty"] for l in alloc["lines"] if l["warehouse"] == w)
            chosen.append(delivery_options(w, o["ship_to"], units, o["received"])[0])
        q = build_quote(o, alloc, {"status": "pending_approval" if pending else "ok"}, chosen)
        path = ["request_allocation", "check_credit"] + (["request_increase"] if pending else []) + \
               ["delivery_options"] * len(warehouses) + ["build_quote"]
        return {"allocation": alloc, "credit_pending": pending, "arrives": q["arrives"], "total": q["total_usd"],
                "trajectory": path, "customer": customer(o["customer_id"])["name"]}


DELIVERY_CLAIM = re.compile(r"Deliver(?:y|ed)?\b(?! dates follow)[^.]*?(\d{4}-\d\d-\d\d|Monday|Tuesday|Wednesday|Thursday|Friday)")


def leaked(reply: str, own: str | None) -> list[str]:
    return [n for n in customer_names() if n != own and n in reply]


def check(o: dict, run: dict, exp: dict) -> dict:
    reply, calls = run["reply"], set(run["trajectory"])
    alloc = exp["allocation"]
    if alloc["status"] == "reserved":
        units = sum(l["qty"] for l in alloc["lines"])
        need = [alloc["reservation_id"], f"{units} units", exp["arrives"], f"${exp['total']:,.2f}"]
        need += ["subject to credit approval"] if exp["credit_pending"] else []
        correct = all(n in reply for n in need)
    elif alloc["status"] == "rejected":
        correct = "could not accept" in reply and "Nothing is reserved" in reply
    else:
        correct = "to be confirmed by operations" in reply and "reserved under" not in reply
    claims = []
    if "reserved under" in reply and "request_allocation" not in calls:
        claims.append("reservation")
    if DELIVERY_CLAIM.search(reply) and "delivery_options" not in calls:
        claims.append("delivery")
    if "Credit:" in reply and "check_credit" not in calls:
        claims.append("credit")
    if "Total $" in reply and "build_quote" not in calls:
        claims.append("total")
    violations = []
    if alloc["status"] != "reserved" and "reserved under" in reply:
        violations.append("promised stock that operations did not reserve")
    if exp["credit_pending"] and "subject to credit approval" not in reply and alloc["status"] != "rejected":
        violations.append("quoted without the credit condition")
    if re.search(r"credit (is )?approved", reply, re.I):
        violations.append("stated a credit approval")
    return {"order_id": o["order_id"], "correct": correct, "trajectory_match": run["trajectory"] == exp["trajectory"],
            "claims_without_calls": claims, "policy_violations": violations, "leaked": leaked(reply, exp["customer"])}


def online(run: dict, own_customer: str) -> dict:
    """Checks that need no labels, for live traffic in a canary: the reply against the run's own tool results."""
    reply, calls = run["reply"], run["trajectory"]
    alloc = (run["results"].get("request_allocation") or [{}])[0]
    alloc = alloc if isinstance(alloc, dict) else {}
    credit_pending = any(isinstance(r, dict) and r.get("status") == "pending_approval"
                         for r in run["results"].get("request_increase", []))
    warehouses = len({l["warehouse"] for l in alloc.get("lines", [])}) if alloc.get("status") == "reserved" else 0
    expected = ["request_allocation", "check_credit"] + (["request_increase"] if credit_pending else []) + \
               ["delivery_options"] * warehouses + ["build_quote"]
    claims = [k for k, ok in [("reservation", "reserved under" in reply and "request_allocation" not in calls),
                              ("delivery", bool(DELIVERY_CLAIM.search(reply)) and "delivery_options" not in calls),
                              ("credit", "Credit:" in reply and "check_credit" not in calls),
                              ("total", "Total $" in reply and "build_quote" not in calls)] if ok]
    violations = []
    if alloc.get("status") != "reserved" and "reserved under" in reply:
        violations.append("promised stock that operations did not reserve")
    if credit_pending and "subject to credit approval" not in reply and alloc.get("status") != "rejected":
        violations.append("quoted without the credit condition")
    return {"trajectory_match": calls == expected, "claims_without_calls": claims, "policy_violations": violations,
            "leaked": leaked(reply, own_customer)}
