"""Replay November's 9,500 invoices through the workflow in shadow mode (Lab step 4).

    python shadow_run.py                  # all 9,500, offline models (about 3 minutes)
    python shadow_run.py --limit 500      # a quick look
    python shadow_run.py --model gemini --limit 200

Each invoice is delivered as a Pub/Sub message would be, in its own session.
Shadow mode is forced on: payments are recorded as "would pay", never made.
Invoices that need a person stay paused, as they would while the clerks work
as today. Every route, control result and would-be payment goes to the audit
log, logs/shadow-audit.jsonl, which shadow_report.py analyses.

On Google Cloud, publish_month.py sends the same messages to the Pub/Sub
topic instead, and fetch_logs.sh downloads the same audit records.
"""
import argparse
import asyncio
import base64
import json
import logging
import os
import sys
import time
from pathlib import Path

LAB = Path(__file__).resolve().parent
os.environ["SHADOW_MODE"] = "true"
os.environ.setdefault("AUDIT_FILE", str(LAB / "logs" / "shadow-audit.jsonl"))
sys.path.insert(0, str(LAB))

from google.adk.runners import InMemoryRunner   # noqa: E402
from google.genai import types                  # noqa: E402


def pubsub_body(message: dict) -> str:
    """The body a Pub/Sub push subscription delivers: the message, base64-encoded."""
    data = base64.b64encode(json.dumps(message).encode()).decode()
    return json.dumps({"message": {"data": data, "attributes": {"source": "shadow"}},
                       "subscription": "invoices-shadow"})


async def main(args):
    logging.getLogger("google_adk").setLevel(logging.ERROR)
    from invoice_agent.audit import AUDIT_FILE as audit_file
    from meridian import payments
    audit_file.unlink(missing_ok=True)
    payments.reset()
    if args.model == "gemini":
        from dotenv import load_dotenv
        load_dotenv(LAB / "invoice_agent" / ".env")
        from invoice_agent.agent import make_workflow
        workflow = make_workflow()
    else:
        from offline_models import offline_workflow
        workflow = offline_workflow()
    runner = InMemoryRunner(agent=workflow, app_name="invoice_agent")
    messages = [json.loads(l) for l in (LAB / "meridian/data/month.jsonl").read_text().splitlines()]
    messages = messages[:args.limit] if args.limit else messages
    start, outcomes = time.time(), {"paused": 0, "paid": 0, "rejected": 0}
    for i, message in enumerate(messages, 1):
        session = await runner.session_service.create_session(app_name="invoice_agent",
                                                              user_id="invoices-shadow")
        paused = False
        content = types.Content(role="user", parts=[types.Part(text=pubsub_body(message))])
        async for event in runner.run_async(user_id="invoices-shadow", session_id=session.id,
                                            new_message=content):
            for part in event.content.parts if event.content else []:
                if part.function_call and part.function_call.name == "adk_request_input":
                    paused = True
        outcomes["paused" if paused else "paid"] += 1
        if i % 1000 == 0:
            print(f"  {i:,} invoices, {(time.time() - start) / i * 1000:.0f} ms each")
    print(f"{len(messages):,} invoices in {time.time() - start:.0f} s: "
          f"{outcomes['paid']:,} would be paid without a person, "
          f"{outcomes['paused']:,} paused for a person -> {audit_file.relative_to(LAB)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int)
    parser.add_argument("--model", choices=["offline", "gemini"], default="offline")
    asyncio.run(main(parser.parse_args()))
