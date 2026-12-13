"""Lab step 1: run Google's ambient-expense-agent sample, unchanged, on three expenses.

    sh setup.sh            # copies the pinned sample into vendor/
    python run_sample.py

The sample's own workflow, routing and decision node run exactly as
published. Only its review agent's model is replaced by a stand-in, so that
no API key is needed. The $45 expense is approved automatically. The $250
expense is rejected through the approval form. The $1,800 expense is
resumed with the free text "Do not approve" -- watch what happens.

On Google Cloud, deploy the sample with `make deploy` from its folder and
resume the paused session through its approval page or POST /run instead.
"""
import asyncio
import json
import logging
import os
import sys
from pathlib import Path
from typing import AsyncGenerator

LAB = Path(__file__).resolve().parent
SAMPLE = LAB / "vendor" / "ambient-expense-agent"
if not SAMPLE.exists():
    sys.exit("Run `sh setup.sh` first: it copies the pinned sample into vendor/.")
os.environ.setdefault("GOOGLE_API_KEY", "offline")      # the sample's config needs one of these
os.environ.setdefault("MODEL_NAME", "offline-stand-in")
sys.path.insert(0, str(SAMPLE))

from google.adk.models.base_llm import BaseLlm               # noqa: E402
from google.adk.models.llm_request import LlmRequest          # noqa: E402
from google.adk.models.llm_response import LlmResponse        # noqa: E402
from google.adk.models.registry import LLMRegistry            # noqa: E402
from google.adk.runners import InMemoryRunner                 # noqa: E402
from google.genai import types                                # noqa: E402

USAGE = types.GenerateContentResponseUsageMetadata(prompt_token_count=0, candidates_token_count=0,
                                                   total_token_count=0)


class ReviewStandIn(BaseLlm):
    """Calls emit_expense_alert, then writes a short review, as the sample's prompt asks."""
    @classmethod
    def supported_models(cls) -> list[str]:
        return [r"offline-stand-in"]
    async def generate_content_async(self, llm_request: LlmRequest,
                                     stream: bool = False) -> AsyncGenerator[LlmResponse, None]:
        last = llm_request.contents[-1].parts[-1]
        if last.function_response:
            part = types.Part(text="Risk level: medium. Recommendation: escalate.")
        else:
            text = next(p.text for c in llm_request.contents for p in c.parts or [] if p.text)
            e = json.loads(text[text.index("{"):])
            part = types.Part(function_call=types.FunctionCall(name="emit_expense_alert", args={
                "submitter": e["submitter"], "amount": e["amount"], "category": e["category"],
                "risk_summary": "High value; needs a manager's review."}))
        yield LlmResponse(content=types.Content(role="model", parts=[part]), usage_metadata=USAGE)


LLMRegistry.register(ReviewStandIn)                           # MODEL_NAME now finds it
from expense_agent import agent as sample                     # noqa: E402


async def run(runner, session_id, content):
    interrupt, outputs = None, []
    async for event in runner.run_async(user_id="expenses", session_id=session_id, new_message=content):
        for part in event.content.parts if event.content else []:
            if part.function_call and part.function_call.name == "adk_request_input":
                interrupt = part.function_call.id
        if getattr(event, "output", None):
            outputs.append(event.output)
    return interrupt, outputs


async def main():
    logging.getLogger("google_adk").setLevel(logging.ERROR)
    runner = InMemoryRunner(agent=sample.root_agent, app_name="expense_agent")
    expenses = json.loads((LAB / "meridian/data/test_expenses.json").read_text())
    resumes = [None, json.dumps({"decision": "reject"}), "Do not approve"]
    for expense, resume in zip(expenses, resumes):
        session = await runner.session_service.create_session(app_name="expense_agent",
                                                              user_id="expenses")
        message = json.dumps({"data": expense})
        interrupt, outputs = await run(runner, session.id,
                                       types.Content(role="user", parts=[types.Part(text=message)]))
        print(f"\n${expense['amount']:,.2f} {expense['description']}")
        if interrupt:
            print(f"  paused for a manager; resumed with {resume!r}")
            reply = types.Content(role="user", parts=[types.Part(function_response=types.FunctionResponse(
                id=interrupt, name="adk_request_input", response={"result": resume}))])
            _, outputs = await run(runner, session.id, reply)
        final = outputs[-1]
        print(f"  outcome: {final.get('status')} -- {final.get('message', '')}")


if __name__ == "__main__":
    asyncio.run(main())
