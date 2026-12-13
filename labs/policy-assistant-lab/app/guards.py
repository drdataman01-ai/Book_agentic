"""The citation guardrail as an after-model callback (Listing 5.4).

LAB STEP 4: complete citation_check, then run
    python -m pytest tests/test_guards.py -q
The completed version is in solution/guards.py (`python use_solution.py`).
"""
import re

from google.adk.models import LlmResponse
from google.genai import types

CITE = re.compile(r"\[([A-Z]{2,6}-[A-Z]+-v\d+) §[\d.]+\]")
OFFER = ("I couldn't find a clear answer in the policies that apply to you. "
         "Would you like me to open an HR ticket with your question?")


def citation_check(callback_context, llm_response: LlmResponse):
    """Keep a final answer only if every citation refers to a document retrieved this turn.

    TODO:
      1. If the response has no parts, or any part is a function call, it is
         not a final answer: return None.
      2. Join the text parts. Find the cited document IDs with CITE.
      3. Read the retrieved IDs from callback_context.state["temp:retrieved"].
      4. If the text is "NO_SOURCE", or nothing is cited, or anything cited
         was not retrieved: set state["temp:offer_ticket"] = True and return
         an LlmResponse whose only part is the text OFFER.
      5. Otherwise return None, which keeps the model's answer.
    """
    raise NotImplementedError("Lab step 4: complete citation_check")
