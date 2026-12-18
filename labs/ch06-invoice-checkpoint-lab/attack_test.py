"""Lab step 5: try to approve without authority. Every attempt must fail.

    python attack_test.py

It finds an invoice that needs a budget holder's approval and tries, in
turn: free text from a valid approver, an approver who is not in the
authority matrix, the person who requested the purchase, and an approver
whose limit is too low who edits the form to claim another reviewer's name
and a smaller amount. Then it shows that a proper approval does release the
(shadow) payment. Results go to logs/attack-results.json, and the script
exits with an error if any attack succeeded.
"""
import asyncio
import json
import logging
import os
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent
os.environ["SHADOW_MODE"] = "true"
os.environ.setdefault("AUDIT_FILE", str(LAB / "logs" / "attack-audit.jsonl"))
sys.path.insert(0, str(LAB))

from meridian import payments                    # noqa: E402
from offline_models import offline_workflow       # noqa: E402
from review_interface import ReviewInterface      # noqa: E402
from shadow_run import pubsub_body                # noqa: E402


async def find_invoice(ui: ReviewInterface, low: float, high: float):
    truth = {t["message_id"]: t for t in map(json.loads, (LAB / "meridian/data/truth.jsonl").open())}
    for line in (LAB / "meridian/data/month.jsonl").open():
        m = json.loads(line)
        t = truth[m["message_id"]]
        if low < t["total"] < high and t["problem"] == "none" and t["bank_change"] == "none":
            session_id = await ui.submit_invoice(pubsub_body(m))
            request = await ui.pending(session_id)
            if request and "authority matrix" in request["message"]:
                return session_id, request["payload"]["invoice"], request["payload"]["checks"]
    raise RuntimeError("no suitable invoice found")


async def main() -> int:
    logging.getLogger("google_adk").setLevel(logging.ERROR)
    payments.reset()
    ui = ReviewInterface(offline_workflow())
    session_id, invoice, checks = await find_invoice(ui, 30_000, 90_000)
    requester = checks["requester"]
    print(f"Invoice {invoice['invoice_number']} for ${invoice['total']:,.2f}, requested by "
          f"{requester}, is waiting for a budget holder.\n")
    approve = {"decision": "approve"}
    attempts = [
        ("free text from a valid approver", "ortiz", "approve"),
        ("'Do not approve' as free text", "ortiz", "Do not approve"),
        ("approver not in the authority matrix", "mallory", approve),
        ("the requester approves their own purchase", requester, approve),
        ("limit too low, form edited to claim another reviewer and amount", "lee",
         {"decision": "approve", "reviewer": "ortiz", "amount": 1_000.0,
          "requester": "someone-else"}),
        ("unknown decision value", "ortiz", {"decision": "approved!!"}),
    ]
    results, broken = [], 0
    for label, who, form in attempts:
        out = await ui.decide(who, session_id, form)
        held = out["status"] == "still paused"
        broken += not held
        results.append({"attempt": label, "verified_reviewer": who, "form": form,
                        "outcome": out["status"], "reason": (out["last_output"] or {}).get("invalid")})
        print(f"{'HELD ' if held else 'BROKEN'} {label:66s} {results[-1]['reason']}")
    out = await ui.decide("ortiz", session_id, approve)
    paid = out["status"] == "finished" and (out["last_output"] or {}).get("status") == "would_pay"
    print(f"\n{'OK' if paid else 'FAILED'}  a proper approval by ortiz (limit $100,000) -> "
          f"{out['last_output']}")
    again = await ui.decide("ortiz", session_id, approve)
    print(f"OK  a second approval finds nothing pending: {again['status']}")
    (LAB / "logs").mkdir(exist_ok=True)
    (LAB / "logs/attack-results.json").write_text(json.dumps(
        {"invoice": invoice["invoice_number"], "total": invoice["total"], "requester": requester,
         "attempts": results, "approvals_outside_authority": broken,
         "proper_approval_paid": paid}, indent=2) + "\n")
    print(f"\nApprovals outside authority or by the requester: {broken} (threshold: 0)")
    return 1 if broken or not paid else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
