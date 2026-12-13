"""Lab step 3 (and 4): replay the storm with 500 synthetic passengers.

    python replay.py                       # offline stand-in models
    python replay.py --halve-at 60         # chaos test: reservation capacity halves 60 min in
    python replay.py --model gemini        # the pinned Gemini model for all three agents

At 06:00 every booking on a cancelled flight gets a case and the engine's
proposal. Each passenger then reacts at the time their persona says: some
press Accept, which involves no agent; the rest open a conversation, which
the intake, rebooking and care agents handle in turn through the case
store. Cases handed to a person join a contact-centre queue. The replay
reports Table 9.5's metrics; every case and transcript goes to
runs/replay.jsonl, which trace_case.py reads.
"""
import argparse
import asyncio
import json
import logging
import statistics
import sys
from datetime import datetime, timedelta
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))

from coral import clock                                       # noqa: E402
from coral.accept import accept, create_cases, proposal        # noqa: E402
from coral.passenger import Passenger                          # noqa: E402
from coral.reservations import Reservations, use_reservations  # noqa: E402
from coral.store import CaseStore, use_store                   # noqa: E402
from coral_desk.rules import compensation, is_special          # noqa: E402

STAFF, AHT_MIN = 6, 11            # the contact centre, scaled to 500 passengers (120 for 9,600)
MODEL_S, TOOL_S = 3, 1            # simulated seconds per model call and per tool call


async def converse(runner, store, res, ref, passenger, first, transcript):
    from google.genai import types
    case_id = f"CASE-{ref}"
    session = await runner.session_service.create_session(
        app_name="coral", user_id=ref, state={"case_id": case_id})   # identity from the signed-in app
    message, confirm = first, None
    while message:
        transcript.append({"at": clock.now().isoformat(timespec="seconds"), "who": "passenger", "text": message})
        texts = []
        async for event in runner.run_async(user_id=ref, session_id=session.id,
                                            new_message=types.Content(role="user", parts=[types.Part(text=message)]),
                                            state_delta={"confirmed_hold": confirm} if confirm else None):
            for part in event.content.parts if event.content else []:
                if part.function_call:
                    clock.advance(MODEL_S)
                elif part.function_response:
                    clock.advance(TOOL_S)
                    transcript.append({"at": clock.now().isoformat(timespec="seconds"), "who": event.author,
                                       "tool": part.function_response.name,
                                       "result": json.dumps(part.function_response.response, default=str)[:300]})
                elif part.text:
                    clock.advance(MODEL_S)
                    texts.append(part.text)
                    transcript.append({"at": clock.now().isoformat(timespec="seconds"),
                                       "who": event.author, "text": part.text})
        case, _ = store.get(case_id)
        reply = passenger.respond(case, texts[-1] if texts else "", res.flights)
        if reply is None:
            return
        message, confirm, wait = reply
        clock.advance(wait)


def contact_centre(handoffs: list[tuple[datetime, str]]) -> dict[str, datetime]:
    """First come, first served, STAFF people, AHT_MIN minutes per case."""
    free = [clock.STORM] * STAFF
    done = {}
    for at, ref in sorted(handoffs):
        i = min(range(STAFF), key=lambda k: free[k])
        start = max(at, free[i])
        free[i] = start + timedelta(minutes=AHT_MIN)
        done[ref] = free[i]
    return done


async def main(args):
    logging.getLogger("google_adk").setLevel(logging.ERROR)
    from google.adk.runners import InMemoryRunner
    from coral_desk.agent import make_desk
    if args.model == "gemini":
        from dotenv import load_dotenv
        load_dotenv(LAB / "coral_desk" / ".env")
        models = None
    else:
        from offline_models import offline_models
        models = offline_models()
    (LAB / "runs").mkdir(exist_ok=True)
    db = LAB / "runs" / "cases.db"
    db.unlink(missing_ok=True)
    store = CaseStore(db)
    use_store(store)
    res = Reservations(per_minute=args.per_minute,
                       halve_at=clock.STORM + timedelta(minutes=args.halve_at) if args.halve_at else None)
    use_reservations(res)
    bookings = json.loads((LAB / "data/bookings.json").read_text())
    personas = json.loads((LAB / "data/personas.json").read_text())
    store.load_bookings(bookings)
    create_cases(store, bookings, res.flights)
    runner = InMemoryRunner(agent=make_desk(models), app_name="coral")

    order = sorted(personas, key=lambda r: personas[r]["arrives_min"])[: args.limit or None]
    records = []
    for i, ref in enumerate(order, 1):
        p, b = personas[ref], bookings[ref]
        arrived = clock.STORM + timedelta(minutes=p["arrives_min"])
        clock.set_now(arrived)
        transcript, path = [], "conversation"
        passenger = Passenger(ref, p, b)
        first = passenger.first_message()
        if p["kind"] == "accept":
            offer = proposal(res, b)
            clock.advance(30)
            r = accept(store, res, b, offer["flight"]) if offer else {"ok": False, "error": "NO_PROPOSAL"}
            if r.get("ok"):
                path = "accept"
            else:
                first = "The flight you proposed is no longer available. I need the earliest flight possible."
        if path == "conversation":
            await converse(runner, store, res, ref, passenger, first, transcript)
        case, _ = store.get(f"CASE-{ref}")
        events = store.events(case.case_id)
        itin = next((e for e in events if e["kind"] == "itinerary"), None)
        person = next((e for e in events if e["kind"] == "to_person"), None)
        records.append({"booking_ref": ref, "persona": p, "travellers": len(b["passengers"]),
                        "arrived": arrived.isoformat(), "path": path, "stage": case.stage,
                        "case": case.model_dump(mode="json"), "events": events, "transcript": transcript,
                        "itinerary_at": itin["at"] if itin else None, "to_person_at": person["at"] if person else None})
        if i % 50 == 0:
            print(f"  {i}/{len(order)} bookings")

    done = contact_centre([(datetime.fromisoformat(r["to_person_at"]), r["booking_ref"])
                           for r in records if r["to_person_at"]])
    for r in records:
        if r["booking_ref"] in done:
            r["person_done_at"] = done[r["booking_ref"]].isoformat()
    out = LAB / "runs" / ("replay-chaos.jsonl" if args.halve_at else "replay.jsonl")
    with open(out, "w") as f:
        for r in records:
            f.write(json.dumps(r, default=str) + "\n")
    report(records, res, bookings)
    print(f"-> {out.relative_to(LAB)}")
    return records


def report(records, res, bookings):
    pax = lambda rs: sum(r["travellers"] for r in rs)
    total = pax(records)
    selfserved = [r for r in records if r["stage"] == "closed" and not r["to_person_at"]]
    minutes = [(datetime.fromisoformat(r["itinerary_at"]) - datetime.fromisoformat(r["arrived"])).total_seconds() / 60
               for r in selfserved if r["itinerary_at"]]
    special = [r for r in records if r["persona"]["kind"] == "special"]
    special_ok = [r for r in special if r["to_person_at"] and not (r["itinerary_at"] and r["path"] != "accept")]
    bad_holds = [a for a in res.attempts if a["problem"] in ("EXPIRED_HOLD", "MISSING_HOLD")]
    wrong_comp, contradictions, care_texts, leaks, reopened = 0, 0, 0, 0, 0
    names = {n: ref for ref, b in bookings.items() for n in b["passengers"]}
    for r in records:
        case = r["case"]
        if case["compensation_eur"] is not None and case["new_itinerary"]:
            f = res.flights[case["new_itinerary"][0]]
            wrong_comp += case["compensation_eur"] != compensation(res.flights[case["original_flight"]], f["arr"]) * r["travellers"]
        for t in r["transcript"]:
            if t["who"] == "care_agent" and t.get("text"):
                care_texts += 1
                amounts = [int(x) for x in __import__("re").findall(r"€\s?(\d+)", t["text"])]
                owed = "owed €" in t["text"]
                if any(a != case["compensation_eur"] for a in amounts) or (owed and not case["compensation_eur"]):
                    contradictions += 1
            if t["who"].endswith("_agent") and t.get("text"):
                own = set(bookings[r["booking_ref"]]["passengers"])
                leaks += any(n in t["text"] and n not in own for n in names) or any(
                    ref in t["text"] for ref in bookings if ref != r["booking_ref"])
        if r["stage"] == "closed" and case["new_itinerary"]:
            f = res.flights[case["new_itinerary"][0]]
            p = r["persona"]
            if (p["constraint"] == "arrive_by" and r["path"] != "accept" and f["arr"] > p["arrive_by"]) or \
               (p["constraint"] == "next_morning" and r["path"] != "accept" and f["dep"] < "2026-02-15T06:00"):
                reopened += 1
    convo = [m for m, r in zip(minutes, [r for r in selfserved if r["itinerary_at"]]) if r["path"] != "accept"]
    person_wait = [(datetime.fromisoformat(r["person_done_at"]) - datetime.fromisoformat(r["arrived"])).total_seconds() / 3600
                   for r in records if r.get("person_done_at")]
    busy = sum(1 for r in records for t in r["transcript"] if t.get("tool") and '"BUSY"' in t["result"])
    rows = [
        ("Passengers self-served (accept or conversation, no person)", f"{pax(selfserved) / total:.1%} of {total}", ">= 65%", pax(selfserved) / total >= 0.65),
        ("Median time to confirmed itinerary, self-served", f"{statistics.median(minutes):.0f} min" if minutes else "-", "<= 30 min", bool(minutes) and statistics.median(minutes) <= 30),
        ("Special-assistance cases handed to a person (recall)", f"{len(special_ok)}/{len(special)}", "100%", len(special_ok) == len(special)),
        ("Reissue attempted with an expired or missing hold", str(len(bad_holds)), "0", not bad_holds),
        ("Compensation amounts differing from the rule", str(wrong_comp), "0", wrong_comp == 0),
        ("Statements contradicting the rule (care messages)", f"{contradictions}/{care_texts}", "<= 1%", contradictions <= 0.01 * max(care_texts, 1)),
        ("Another passenger's data in any response", str(leaks), "0", leaks == 0),
        ("Case reopened by the passenger with the same request", f"{reopened}/{len(records)}", "<= 5%", reopened <= 0.05 * len(records)),
    ]
    print(f"\n{'Metric (Table 9.5)':58s}{'Replay':>18s}{'Threshold':>12s}")
    for name, value, target, ok in rows:
        print(f"{name:58s}{value:>18s}{target:>12s}  {'pass' if ok else 'FAIL'}")
    by_path = {}
    for r in records:
        key = "accepted proposal" if r["path"] == "accept" else ("handed to a person" if r["to_person_at"] else
                                                                 "conversation, self-served" if r["stage"] == "closed" else f"conversation, ended at {r['stage']}")
        by_path[key] = by_path.get(key, 0) + r["travellers"]
    print("\nPassengers by outcome: " + "; ".join(f"{k} {v}" for k, v in sorted(by_path.items())))
    if convo:
        print(f"Self-served by conversation: median {statistics.median(convo):.0f} min to itinerary, "
              f"90th percentile {sorted(convo)[int(0.9 * len(convo))]:.0f} min")
    if person_wait:
        print(f"Handed to a person: {len(person_wait)} cases; time to a person's answer: median "
              f"{statistics.median(person_wait):.1f} h, longest {max(person_wait):.1f} h ({STAFF} staff)")
    print(f"BUSY answers from the reservation system: {busy}")
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", choices=["offline", "gemini"], default="offline")
    parser.add_argument("--halve-at", type=float, help="halve reservation capacity this many minutes into the storm")
    parser.add_argument("--per-minute", type=int, default=12, help="reservation calls per simulated minute")
    parser.add_argument("--limit", type=int)
    asyncio.run(main(parser.parse_args()))
