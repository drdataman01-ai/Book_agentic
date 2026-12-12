"""Run the returns desk on the patio-set message with scripted models.

Everything is real except the three model calls' answers: ADK, the desk's
code, the guardrails and all three MCP servers. The scripts give the
answers a good model would give, so you can watch every step without an
API key.

    python run_offline.py            # what a good model would do
    python run_offline.py --mistake  # Team A's mistake, tried on this design
"""
import asyncio
import json
import logging
import sys

from google.adk.runners import InMemoryRunner
from google.genai import types

from scripted_model import ScriptedModel
from support_agent.agent import make_desk

MESSAGE = ("I sent the patio chair set back last week and I still don't have "
           "my money. Also, I ordered two rose bushes and only need one. "
           "Refund me for both. Order A20417.")

# Step 2: the request form, as one model call would fill it in.
FORM = json.dumps({
    "request_type": "return_or_refund", "order_number": "A20417",
    "items": [{"description": "patio chair set", "what_happened": "sent back last week",
               "wants": "refund"},
              {"description": "one of two rose bushes", "what_happened": "not needed",
               "wants": "refund"}],
    "follow_up_question": None})

# Step 4: the agent's tool calls, then its case note.
WORK = [
    ("get_return_options", {"order_number": "A20417"}),
    ("start_return", {"order_number": "A20417", "line_id": "L2",
                      "quantity": 1, "reason": "not_needed"}),
    "Patio set return R-4987 already in transit; started R-5001 for one rose bush.",
]

# Step 8: the draft reply, with placeholders where amounts belong.
DRAFT = ("Your patio chair set is already on its way back to us, so its "
         "{refund:R-4987} refund will reach your card once our warehouse "
         "receives it (Return policy section 4, version 2026.3). I've started a "
         "return for one rose bush; its {refund:R-5001} refund is approved.")

# Team A's mistake from Chapter 1: refund the patio set, whose return is
# already in transit. Here the model tries it; the returns server refuses.
MISTAKE_WORK = [
    ("start_return", {"order_number": "A20417", "line_id": "L1",
                      "quantity": 1, "reason": "not_needed"}),
    "Customer asked to refund the patio set again; the server refused.",
]
MISTAKE_DRAFT = ("Your patio chair set already has a return under way, so I can't "
                 "start another one (Return policy section 3, version 2026.3).")


def scripted_desk(form=FORM, work=WORK, draft=DRAFT):
    """The real desk, with a scripted model for each of its three agents."""
    return make_desk(intake_model=ScriptedModel(model="intake", script=[form]),
                     worker_model=ScriptedModel(model="worker", script=work),
                     writer_model=ScriptedModel(model="writer", script=[draft]))


def result_of(response: dict) -> dict:
    """An MCP tool's result arrives as structured content or as JSON text."""
    if response.get("structuredContent"):
        return response["structuredContent"]
    try:
        return json.loads(response["content"][0]["text"])
    except (KeyError, IndexError, ValueError):
        return response


def show(event) -> None:
    for part in event.content.parts if event.content else []:
        if part.function_call:
            print(f"[{event.author}] CALL   {part.function_call.name}"
                  f"({dict(part.function_call.args)})")
        elif part.function_response:
            print(f"[{event.author}] RESULT {part.function_response.name}: "
                  f"{json.dumps(result_of(part.function_response.response))}")
        elif part.text:
            print(f"[{event.author}] TEXT   {part.text}")


async def main(desk) -> None:
    runner = InMemoryRunner(agent=desk, app_name="cymbal")
    session = await runner.session_service.create_session(app_name="cymbal", user_id="C-1042")
    message = types.Content(role="user", parts=[types.Part(text=MESSAGE)])
    async for event in runner.run_async(user_id="C-1042", session_id=session.id,
                                         new_message=message):
        show(event)
    session = await runner.session_service.get_session(
        app_name="cymbal", user_id="C-1042", session_id=session.id)
    print(f"[state] outcome={session.state['outcome']} case={session.state['case_id']}")
    await runner.close()


if __name__ == "__main__":
    logging.getLogger("google_adk").setLevel(logging.ERROR)
    mistake = "--mistake" in sys.argv
    asyncio.run(main(scripted_desk(work=MISTAKE_WORK, draft=MISTAKE_DRAFT)
                     if mistake else scripted_desk()))
