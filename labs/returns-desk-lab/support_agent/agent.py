"""Cymbal's returns desk (Chapter 4): Team B's design, step by step.

The numbered steps are the rows of Table 2.8; steps 5 to 7 run inside the
returns server and order management, not here.
"""
import json
import os
from typing import AsyncGenerator

from google.adk.agents import BaseAgent, LlmAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event, EventActions
from google.genai import types

from cymbal import policy
from .callbacks import limit_tool_calls
from .connections import call_tool, toolset
from .form import RequestForm
from .guards import ReplyRejected, check_and_fill, screen

MODEL = os.environ.get("SUPPORT_MODEL", "gemini-3.6-flash")

TO_PERSON = ("Thank you for your message. I've passed it to a colleague, "
             "who will reply within one business day.")

# ---------------------------------------------------------------- step 2
INTAKE = """Read the customer's messages to Cymbal Home & Garden and fill in the
request form. Do not answer the customer. If the request is about an order
but no order number is given, write one short, friendly follow_up_question
asking for it; otherwise leave follow_up_question null."""

# ---------------------------------------------------------------- step 4
def worker_instruction(context) -> str:
    return f"""You handle one customer's return or order-status request for
Cymbal Home & Garden. The request form is:
{json.dumps(context.state.get("request_form"), indent=1)}

- For "where is my order?", call get_order_status.
- For returns, call get_return_options first. Start a return only for a
  line_id it lists, with start_return, one line at a time. If the refund
  may be over $150, add a one-sentence review_note for the specialist.
- If an item already has a return under way, do not start another one.
- Stop when every item on the form has a return or an explanation.
Then write a one-sentence case note for the CRM; the customer never sees it.
The refund rules are enforced by the returns system; do not decide them."""

# ---------------------------------------------------------------- step 8
def writer_instruction(context) -> str:
    return f"""Write Cymbal Home & Garden's reply to the customer in at most four
short sentences, using only these facts and policy passages.

Facts: {json.dumps(context.state.get("facts_for_writer"), indent=1)}
Policy passages: {json.dumps(context.state.get("passages"), indent=1)}

Never write an amount or a date yourself. Write a placeholder instead, and
code fills it in: {{refund:RETURN_ID}}, {{return_by:LINE_ID}} or
{{delivered_on:LINE_ID}}. Cite the passage that supports what you say,
exactly as (Return policy section N, version V). Never say that a return
was started unless it is listed under returns_started."""


def make_desk(intake_model=MODEL, worker_model=MODEL, writer_model=MODEL) -> "ReturnsDesk":
    intake = LlmAgent(name="intake", model=intake_model, instruction=INTAKE,
                      output_schema=RequestForm)
    worker = LlmAgent(
        name="returns_worker", model=worker_model, instruction=worker_instruction,
        tools=[toolset("orders_server.py", "ORDERS_URL", ["get_order_status"]),
               toolset("returns_server.py", "RETURNS_URL",
                       ["get_return_options", "start_return"])],
        before_tool_callback=limit_tool_calls)
    writer = LlmAgent(name="writer", model=writer_model, instruction=writer_instruction)
    return ReturnsDesk(name="returns_desk", intake=intake, worker=worker, writer=writer,
                       description="Answers Cymbal customers' return and order-status requests.")


class ReturnsDesk(BaseAgent):
    """The workflow of Figure 1.3: code decides the order of the steps."""
    intake: LlmAgent
    worker: LlmAgent
    writer: LlmAgent

    def __init__(self, **fields):
        super().__init__(sub_agents=[fields["intake"], fields["worker"],
                                     fields["writer"]], **fields)

    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        message = " ".join(p.text or "" for p in ctx.user_content.parts)
        state = ctx.session.state
        order, note = None, ""

        # Step 1: screen the untrusted message before any model sees it.
        if screen(message):
            outcome, reply, note = "to_person", TO_PERSON, "Message tried to instruct the system."
        else:
            # Step 2: one model call fills in the request form.
            form = RequestForm.model_validate_json(await self._text_of(self.intake, ctx))
            order = form.order_number.strip().upper() if form.order_number else None
            yield self._state(ctx, request_form=form.model_dump())

            # Step 3: code checks the form and routes the request.
            cases = await call_tool("crm_server.py", "CRM_URL", "get_open_cases", {}, state)
            open_orders = {c["order_number"] for c in cases["open_cases"]}
            if form.request_type in ("complaint", "wants_person", "other") \
                    or (order and order in open_orders):
                outcome, reply = "to_person", TO_PERSON
                note = f"Routed to a person: {form.request_type}."
            elif order is None:
                outcome = "asked_customer"
                reply = form.follow_up_question or "Could you tell me your order number?"
            else:
                # Step 4: the agent works out what each item needs.
                results = []
                async for event in self.worker.run_async(ctx):
                    results += _tool_results(event)
                    if event.is_final_response():
                        note = event.content.parts[0].text if event.content else ""
                    else:
                        yield event                     # tool calls and results
                facts = _facts(results)

                # Step 8: retrieve policy passages; one model call drafts the reply.
                passages = policy.search(_policy_query(facts, message))
                yield self._state(ctx, facts_for_writer=facts["for_writer"],
                                  passages=passages)
                draft = await self._text_of(self.writer, ctx)

                # Step 9: check the draft against the tool results; fill in values.
                try:
                    reply = check_and_fill(draft, facts, passages)
                    outcome = ("waiting_for_review" if facts["pending_review"]
                               else "resolved")
                except ReplyRejected as reason:
                    outcome, reply = "to_person", TO_PERSON
                    note += f" Reply held back: {reason}"

        # Step 10: record the case, then send the reply.
        case = await call_tool("crm_server.py", "CRM_URL", "record_case",
                               {"order_number": order, "outcome": outcome,
                                "summary": note, "reply": reply}, state)
        yield Event(author=self.name, invocation_id=ctx.invocation_id,
                    content=types.Content(role="model", parts=[types.Part(text=reply)]),
                    actions=EventActions(state_delta={"case_id": case["case_id"],
                                                      "outcome": outcome}))

    async def _text_of(self, agent: LlmAgent, ctx: InvocationContext) -> str:
        """Run a one-call agent and return its text, without showing it."""
        text = ""
        async for event in agent.run_async(ctx):
            if event.content and event.content.parts:
                text = "".join(p.text or "" for p in event.content.parts)
        return text

    def _state(self, ctx: InvocationContext, **values) -> Event:
        return Event(author=self.name, invocation_id=ctx.invocation_id,
                     actions=EventActions(state_delta=values))


# ------------------------------------------------- facts from tool results

def _tool_results(event: Event) -> list[tuple[str, dict]]:
    out = []
    for part in event.content.parts if event.content else []:
        if part.function_response:
            response = part.function_response.response or {}
            data = response.get("structuredContent")
            if data is None and response.get("content"):
                data = json.loads(response["content"][0]["text"])
            out.append((part.function_response.name, data or response))
    return out


def _facts(results: list[tuple[str, dict]]) -> dict:
    """Everything the reply may state, taken only from tool results."""
    refunds, dates, started, open_returns, refused, status = {}, {}, [], [], [], []
    for name, r in results:
        if name == "get_return_options" and r.get("ok"):
            for line in r["returnable_lines"]:
                dates[("return_by", line["line_id"])] = line["return_by"]
            for o in r["open_returns"]:
                refunds[o["return_id"]] = o["refund"]
                open_returns.append({k: o[k] for k in ("return_id", "product", "status")})
        elif name == "start_return" and r.get("ok"):
            refunds[r["return_id"]] = r["refund"]
            started.append({k: r[k] for k in ("return_id", "product", "quantity", "status")})
        elif name == "start_return":
            refused.append({"error": r.get("error"), "message": r.get("message")})
        elif name == "get_order_status" and r.get("ok"):
            for item in r["items"]:
                if item["delivered_on"]:
                    dates[("delivered_on", item["line_id"])] = item["delivered_on"]
                status.append({k: item[k] for k in ("line_id", "product", "status")})
    started_ids = {s["return_id"] for s in started}
    return {
        "refunds": refunds, "dates": dates, "returns_started": started,
        "pending_review": any(s["status"] == "pending_review" for s in started),
        "for_writer": {"returns_started": started,
                       "open_returns": [o for o in open_returns
                                        if o["return_id"] not in started_ids],
                       "refused": refused, "order_items": status,
                       "placeholders": sorted([f"{{refund:{k}}}" for k in refunds] +
                                              [f"{{{k}:{v}}}" for k, v in dates])},
    }


def _policy_query(facts: dict, message: str) -> str:
    """Words for the policy search, chosen by code from what happened."""
    words = [message]
    statuses = {s["status"] for s in facts["returns_started"]} | \
               {o["status"] for o in facts["for_writer"]["open_returns"]}
    errors = {r["error"] for r in facts["for_writer"]["refused"]}
    if statuses & {"approved", "in_transit"}:
        words.append("refund timing paid received warehouse")
    if "pending_review" in statuses:
        words.append("refund approval reviewed specialist")
    if "ALREADY_RETURNING" in errors:
        words.append("one refund per item already under way")
    if "OUTSIDE_WINDOW" in errors:
        words.append("return window 90 days delivered")
    return " ".join(words)


root_agent = make_desk()
