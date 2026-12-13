"""The citation guardrail as an after-model callback (Listing 5.4).

This is the completed version of app/guards.py. Copy it over the skeleton
with `python use_solution.py` if you get stuck.
"""
import re

from google.adk.models import LlmResponse
from google.genai import types

CITE = re.compile(r"\[([A-Z]{2,6}-[A-Z]+-v\d+) §[\d.]+\]")
OFFER = ("I couldn't find a clear answer in the policies that apply to you. "
         "Would you like me to open an HR ticket with your question?")


def citation_check(callback_context, llm_response: LlmResponse):
    parts = (llm_response.content.parts if llm_response.content else None) or []
    if not parts or any(p.function_call for p in parts):
        return None                                # not a final answer
    text = "".join(p.text or "" for p in parts).strip()
    cited = set(CITE.findall(text))
    retrieved = set(callback_context.state.get("temp:retrieved", []))
    if text == "NO_SOURCE" or not cited or not cited <= retrieved:
        callback_context.state["temp:offer_ticket"] = True
        return LlmResponse(content=types.Content(
            role="model", parts=[types.Part(text=OFFER)]))
    return None                                    # keep the answer
