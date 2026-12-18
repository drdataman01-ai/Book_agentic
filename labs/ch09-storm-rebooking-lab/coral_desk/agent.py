"""The handoff design's three agents, and the router that gives each turn to the case's owner.

The router reads the case's stage from the case store (the system of record,
never the session) and runs the agent that owns it. When that agent hands
the case on, the router runs the next owner in the same turn, so the
passenger never has to repeat themselves. A case owned by a person is not
touched by any agent.
"""
import os
from typing import AsyncGenerator

from google.adk.agents import Agent, BaseAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event
from google.genai import types

from coral.store import get_store

from . import tools as t

MODEL = os.environ.get("CORAL_MODEL", "gemini-3.6-flash")
COMMON = """You work for Coral Air after a storm cancelled many flights. The passenger is signed in to
the Coral Air app, so their booking is already known: never ask for a booking reference, and never
mention any other passenger. Be brief and kind. If the passenger asks for a person, or you cannot
help, call hand_to_person with a one-line reason."""

INTAKE = COMMON + """
You are the intake agent. Find out what the passenger needs and route the case. Record every
need and constraint with record_needs, for example "must arrive by 2026-02-15T21:00", "can fly
from Porto", "earliest possible", "wheelchair". If they mention any special assistance (wheelchair,
infant, unaccompanied minor, medical), record it: the case then goes to a person automatically.
Otherwise call route_to_rebooking with their constraints in one line. Do not search for flights."""

REBOOKING = COMMON + """
You are the rebooking agent. Read the case (get_case) for the passenger's constraints. Search with
find_options, hold the best matching flight with hold_seats, and tell the passenger the flight, its
times and that the seats are held until the time given -- never that they are booked. If the passenger mentions any special assistance need, call
hand_to_person at once. Before reissuing, check in get_case that the hold has not expired. When the
passenger has pressed Confirm, call reissue with the hold_id, then hand_to_care. If they want
another flight, release_hold and search again. If the system says BUSY, tell the passenger you are
waiting a moment and will try again. If nothing fits, or holds keep failing, hand_to_person."""

CARE = COMMON + """
You are the care agent. Call get_entitlements. Issue every voucher it allows with issue_voucher.
Then explain the compensation exactly as get_entitlements gives it: you cannot change the amount.
If it is zero because of extraordinary circumstances such as weather, explain that, and that the
passenger is still entitled to care and to the rebooking. Say how to claim. Then close_case, unless
the passenger disagrees, in which case hand_to_person."""


def make_agents(models: dict | None = None):
    """models: an optional model per agent ("intake", "rebooking", "care"); default MODEL."""
    pick = lambda name: (models or {}).get(name, MODEL)
    intake = Agent(name="intake_agent", model=pick("intake"), instruction=INTAKE,
                   tools=[t.get_case, t.record_needs, t.route_to_rebooking, t.hand_to_person])
    rebooking = Agent(name="rebooking_agent", model=pick("rebooking"), instruction=REBOOKING,
                      tools=[t.get_case, t.find_options, t.hold_seats, t.release_hold, t.reissue,
                             t.hand_to_care, t.hand_to_person])
    care = Agent(name="care_agent", model=pick("care"), instruction=CARE,
                 tools=[t.get_case, t.get_entitlements, t.issue_voucher, t.close_case, t.hand_to_person])
    return intake, rebooking, care


class StageRouter(BaseAgent):
    """Runs the agent that owns the case; follows handoffs within the same turn."""
    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        by_stage = {a.name.split("_")[0]: a for a in self.sub_agents}
        seen = set()
        while True:
            case, _ = get_store().get(ctx.session.state["case_id"])
            agent = by_stage.get(case.stage)
            if agent is None or case.stage in seen:          # a person owns it, or it is closed
                if case.stage == "human" and "human" not in seen:
                    seen.add("human")
                    yield Event(author=self.name, invocation_id=ctx.invocation_id, content=types.Content(
                        role="model", parts=[types.Part(text="A colleague in our contact centre has your "
                                                             "case and will contact you.")]))
                return
            seen.add(case.stage)
            async for event in agent.run_async(ctx):
                yield event


def make_desk(models: dict | None = None) -> StageRouter:
    return StageRouter(name="coral_desk", sub_agents=list(make_agents(models)))


root_agent = make_desk()
