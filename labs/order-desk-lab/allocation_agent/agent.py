"""The allocation agent (owner: Operations).

Its tools call operations' own code, which authorizes every request against
operations' policy using the identity the A2A request carries (never anything
the model writes), reserves stock for four hours, and names no other customer.
ALLOCATION_DELAY_S makes the agent slow, for the fallback test (lab step 4).
"""
import asyncio
import json
import os

from google.adk.agents import Agent
from google.adk.tools import LongRunningFunctionTool
from google.adk.tools.tool_context import ToolContext

from harbor.operations import Operations

MODEL = os.environ.get("ALLOCATION_MODEL", "gemini-3.6-flash")
VERSION = "allocation-agent 3.2.0"
_ops = None


def ops() -> Operations:
    global _ops
    if _ops is None:
        _ops = Operations()
    return _ops


def _meta(tool_context: ToolContext) -> dict:
    """The caller's identity and cost center, from the A2A request's metadata."""
    return dict(tool_context.custom_metadata.get("a2a_metadata") or {})


def check_availability(sku: str) -> list[dict]:
    """Free stock for one item at each warehouse. Stock committed to other customers is a count, never a name."""
    return ops().availability(sku)


async def reserve_stock(order_id: str, lines: list[dict], ship_to: str, tool_context: ToolContext) -> dict:
    """Propose an allocation from free stock and reserve it for four hours.

    lines: [{"sku": ..., "qty": ...}]. Returns reserved (with reservation_id and
    expires_at), planner_needed (with the shortfall), or rejected (with the reason).
    """
    delay = float(os.environ.get("ALLOCATION_DELAY_S", "0"))
    if delay:
        await asyncio.sleep(delay)
    return ops().reserve(order_id, lines, ship_to, _meta(tool_context))


def confirm_reservation(reservation_id: str, tool_context: ToolContext) -> dict:
    """Turn a held reservation into an allocation, once the order is confirmed."""
    return ops().confirm(reservation_id, _meta(tool_context))


def ask_planner(order_id: str, shortfall: list[dict]) -> dict:
    """Hand a shortfall to an operations planner. The task waits in input-required until the planner answers."""
    return {"status": "waiting_for_planner", "order_id": order_id, "shortfall": shortfall}


INSTRUCTION = """You are Harbor's allocation agent, run by operations. A message starting ALLOCATE asks you to
allocate an order: check availability for each item, then call reserve_stock once. If the result is
planner_needed, call ask_planner. A message starting CONFIRM asks you to confirm a reservation with
confirm_reservation. Finish with one line: RESULT followed by the JSON result of your last tool call.
Never name other customers; never promise stock that reserve_stock did not reserve."""


def build(model=None) -> Agent:
    return Agent(name="harbor_allocation_agent", model=model or MODEL, instruction=INSTRUCTION,
                 description="Finds and reserves stock for large or urgent orders across Harbor warehouses.",
                 tools=[check_availability, reserve_stock, confirm_reservation, LongRunningFunctionTool(ask_planner)])


root_agent = build()
