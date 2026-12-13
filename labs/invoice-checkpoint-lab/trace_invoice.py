"""Lab step 3: send one invoice through the workflow and print every step it took.

    python trace_invoice.py                     # the first invoice of the month
    python trace_invoice.py N-029212            # a particular one
    python trace_invoice.py --kind duplicate    # the first duplicate (or overcharge, fraud, none)

It prints the audit records the workflow wrote for that invoice and, if the
workflow paused, what the reviewer is asked and what they may decide.
"""
import argparse
import asyncio
import json
import logging
import os
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent
os.environ.setdefault("AUDIT_FILE", str(LAB / "logs" / "trace-audit.jsonl"))
sys.path.insert(0, str(LAB))

from invoice_agent.audit import AUDIT_FILE      # noqa: E402
from offline_models import offline_workflow      # noqa: E402
from review_interface import ReviewInterface     # noqa: E402
from shadow_run import pubsub_body               # noqa: E402


async def main(args):
    logging.getLogger("google_adk").setLevel(logging.ERROR)
    truth = {t["message_id"]: t for t in map(json.loads, (LAB / "meridian/data/truth.jsonl").open())}
    month = [json.loads(l) for l in (LAB / "meridian/data/month.jsonl").open()]
    if args.message_id:
        message = next(m for m in month if m["message_id"] == args.message_id)
    else:
        message = next(m for m in month if not args.kind or truth[m["message_id"]]["problem"] == args.kind)
    AUDIT_FILE.unlink(missing_ok=True)
    ui = ReviewInterface(offline_workflow())
    session_id = await ui.submit_invoice(pubsub_body(message))
    t = truth[message["message_id"]]
    print(f"{message['message_id']} ({message['channel']}), answer key: problem={t['problem']}, "
          f"loss=${t['loss']:,.2f}, bank change={t['bank_change']}\n")
    for record in map(json.loads, AUDIT_FILE.open()):
        record.pop("time"), record.pop("message_id", None)
        print(f"  {record.pop('kind'):16s} {json.dumps(record)[:150]}")
    request = await ui.pending(session_id)
    if request:
        print(f"\nPAUSED: {request['message']}\n  may decide: {request['payload'].get('decisions')}"
              f"\n  respond by: {request['payload'].get('respond_by', '-')}")
        if request["payload"].get("evidence"):
            print("  evidence pack:", json.dumps(request["payload"]["evidence"], indent=2)[:800])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("message_id", nargs="?")
    parser.add_argument("--kind", choices=["none", "duplicate", "overcharge", "fraud"])
    asyncio.run(main(parser.parse_args()))
