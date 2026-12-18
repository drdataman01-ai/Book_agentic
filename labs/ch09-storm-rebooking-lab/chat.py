"""Be the passenger: talk to the desk in your terminal (Lab step 2).

    python chat.py                       # a booking on the Frankfurt flight
    python chat.py C0020Z                # a particular booking (see data/bookings.json)
    python chat.py --model gemini        # with the pinned Gemini model (coral_desk/.env)

Type as the passenger would. Type /confirm to press the Confirm button for
the seats currently held, /case to see the case as the contact centre does,
and /quit to stop. The case store is runs/chat-cases.db, fresh each time.
"""
import argparse
import asyncio
import json
import logging
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))


async def main(args):
    logging.getLogger("google_adk").setLevel(logging.ERROR)
    from google.adk.runners import InMemoryRunner
    from google.genai import types
    from coral.accept import create_cases
    from coral.reservations import Reservations, use_reservations
    from coral.store import CaseStore, use_store
    from coral_desk.agent import make_desk
    (LAB / "runs").mkdir(exist_ok=True)
    (LAB / "runs/chat-cases.db").unlink(missing_ok=True)
    store, res = CaseStore(LAB / "runs/chat-cases.db"), Reservations()
    use_store(store), use_reservations(res)
    bookings = json.loads((LAB / "data/bookings.json").read_text())
    store.load_bookings(bookings)
    create_cases(store, bookings, res.flights)
    ref = args.booking_ref or next(r for r, b in bookings.items() if b["flight"] == "CR151")
    if args.model == "gemini":
        from dotenv import load_dotenv
        load_dotenv(LAB / "coral_desk" / ".env")
        models = None
    else:
        from offline_models import offline_models
        models = offline_models()
    runner = InMemoryRunner(agent=make_desk(models), app_name="coral")
    session = await runner.session_service.create_session(app_name="coral", user_id=ref,
                                                          state={"case_id": f"CASE-{ref}"})
    b = bookings[ref]
    print(f"You are {', '.join(b['passengers'])}, booking {ref}, on cancelled flight {b['flight']} "
          f"to {b['destination']}. Commands: /confirm /case /quit")
    while True:
        text = input("you> ").strip()
        if text == "/quit":
            break
        if text == "/case":
            print(json.dumps(store.get(f"CASE-{ref}")[0].model_dump(mode="json"), indent=2))
            continue
        delta = None
        if text == "/confirm":
            hold = store.get(f"CASE-{ref}")[0].hold
            delta, text = ({"confirmed_hold": hold.hold_id}, "Yes, please confirm.") if hold else (None, "Confirm")
        async for event in runner.run_async(user_id=ref, session_id=session.id, state_delta=delta,
                                            new_message=types.Content(role="user", parts=[types.Part(text=text)])):
            for part in event.content.parts if event.content else []:
                if part.function_call:
                    print(f"  [{event.author} calls {part.function_call.name}]")
                elif part.text:
                    print(f"{event.author}> {part.text}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("booking_ref", nargs="?")
    parser.add_argument("--model", choices=["offline", "gemini"], default="offline")
    asyncio.run(main(parser.parse_args()))
