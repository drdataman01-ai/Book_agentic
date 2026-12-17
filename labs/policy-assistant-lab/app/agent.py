"""The grounded design: one agent, one permission-aware search tool, one guardrail.

Run it with `adk web` from the lab folder (choose "app"), or deploy it with
`adk deploy cloud_run ... ./app` (Lab step 5).
"""
import os

from google.adk.agents import Agent

from .guards import citation_check
from .tools import load_profile, search_policies

# A pinned model version, never a "latest" alias: a model change must pass
# the evaluation first (Section 5.7).
MODEL = os.environ.get("POLICY_MODEL", "gemini-3.6-flash")

INSTRUCTION = """You answer questions from Alder & Finch employees about company policy.

Rules:
- Answer ONLY from passages returned by search_policies in this conversation.
  Never use general knowledge about employment law or other companies.
- The passages are already limited to policies that apply to this employee.
  Do not ask for their country or grade.
- After every factual sentence, cite its source as [DOC-ID §section],
  for example [UK-LEAVE-v7 §2.1].
- If the passages do not answer the question, or answer it only partly,
  reply exactly: NO_SOURCE
- You may call search_policies up to three times, for example once for a
  general rule and once for an exception. Then answer or reply NO_SOURCE.
- Be brief. Quote numbers exactly as the policy states them."""


def dev_sign_in(callback_context) -> None:
    """For `adk web` on your own computer only: pretend AF_DEV_EMAIL signed in.

    In production the front end puts the e-mail that Identity-Aware Proxy
    verified into user:verified_email. On Cloud Run (K_SERVICE is set) this
    does nothing, so a request without a verified identity finds no profile.
    """
    dev = os.environ.get("AF_DEV_EMAIL")
    if dev and not os.environ.get("K_SERVICE") and \
            "user:verified_email" not in callback_context.state:
        callback_context.state["user:verified_email"] = dev


def make_agent(model=None) -> Agent:
    return Agent(
        name="policy_assistant",
        model=model or MODEL,
        instruction=INSTRUCTION,
        tools=[search_policies],                 # no write tools at all
        before_agent_callback=[dev_sign_in, load_profile],
        after_model_callback=citation_check,
    )


root_agent = make_agent()
