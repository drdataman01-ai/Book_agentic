"""Print one passenger's case: every handoff, every tool call and the whole conversation.

    python trace_case.py                  # a case that went through all three agents and a person
    python trace_case.py C0123K           # a particular booking
    python trace_case.py --chaos C0123K   # from the chaos replay

It reads runs/replay.jsonl (or runs/replay-chaos.jsonl), written by replay.py.
"""
import argparse
import json
from pathlib import Path

LAB = Path(__file__).resolve().parent

parser = argparse.ArgumentParser()
parser.add_argument("booking_ref", nargs="?")
parser.add_argument("--chaos", action="store_true")
args = parser.parse_args()
records = [json.loads(l) for l in (LAB / "runs" / ("replay-chaos.jsonl" if args.chaos else "replay.jsonl")).open()]
if args.booking_ref:
    r = next(x for x in records if x["booking_ref"] == args.booking_ref)
else:                     # the deliverable: intake -> rebooking -> care -> a person
    r = next(x for x in records if x["case"]["stage"] == "human"
             and any("care_agent" in h for h in x["case"]["history"]))
case = r["case"]
print(f"Booking {r['booking_ref']}: {r['travellers']} traveller(s) on cancelled flight {case['original_flight']} "
      f"(cause: {case['cause']}); reacted at {r['arrived'][11:16]}; persona: {r['persona']['kind']}, "
      f"{r['persona']['constraint']}")
print("\nHandoffs (the case's history field):")
for h in case["history"]:
    print(f"  - {h}")
print(f"\nFinal stage: {case['stage']}, owner: {case['owner']}; itinerary {case['new_itinerary'] or '-'}; "
      f"compensation {case['compensation_eur']} EUR; a person answered at {r.get('person_done_at', '-')[11:16] or '-'}")
print("\nConversation:")
for t in r["transcript"]:
    who = t["who"].replace("_agent", "")
    if t.get("text"):
        print(f"  {t['at'][11:19]} {who:10s} {t['text']}")
    else:
        print(f"  {t['at'][11:19]} {who:10s}   [{t['tool']}] {t['result'][:110]}")
