"""The order-desk agent (owner: Sales), built from a release file.

    adk web .                 # the agent in order_desk/; paste the ORDER line from data/delta_order.txt
    DESK_MODEL=offline adk web .              # the same, with the stand-in model

A release pins everything that can change the desk's behavior: the model, the
prompt version, the tool versions and the evaluation sets (Section 12.2).
  - Allocation (operations) is an A2A agent: request_allocation calls it with a
    deadline and a fallback, as the rep it acts for (allocation_client.py).
  - Credit (finance) and delivery options (logistics) are MCP tools.
  - The quote is built by sales' quote workflow, a sub-agent.
In shadow mode the desk runs without effect: the allocation is a dry run and no
credit request is filed.

Lab step 6: shadow_guard is a skeleton; `python use_solution.py` copies in the completed version.
"""
import json
import os
import sys
from pathlib import Path
from typing import AsyncGenerator

from google.adk.agents import Agent, BaseAgent
from google.adk.agents.invocation_context import InvocationContext
from google.adk.events import Event
from google.adk.tools.agent_tool import AgentTool
from google.adk.tools.mcp_tool import McpToolset, StdioConnectionParams, StreamableHTTPConnectionParams
from google.adk.tools.tool_context import ToolContext
from google.genai import types
from mcp import StdioServerParameters

from harbor.quote import build_quote as quote
from . import allocation_client

LAB = Path(__file__).resolve().parents[1]
RELEASE = os.environ.get("DESK_RELEASE", "releases/production.json")
SIDE_EFFECTS = {"request_increase"}


def load_release(path: str | Path) -> dict:
    r = json.loads((LAB / path).read_text())
    r["instruction"] = (LAB / "order_desk" / "prompts" / f"{r['prompt']}.txt").read_text()
    return r


async def request_allocation(order_id: str, lines: list[dict], ship_to: str, needed_by: str, emergency: bool,
                             tool_context: ToolContext) -> dict:
    """Ask operations' allocation agent to reserve stock for the order's lines ([{"sku", "qty"}]).

    Returns reserved (reservation_id, expires_at, lines by warehouse), planner_needed, rejected, or
    pending if the agent missed the deadline; then operations will confirm stock separately.
    """
    rep = tool_context.state.get("rep") or os.environ.get("DESK_REP", "r.alvarez")    # the signed-in rep
    out = await allocation_client.call("ALLOCATE", {"order_id": order_id, "lines": lines, "ship_to": ship_to,
                                                    "needed_by": needed_by, "emergency": emergency},
                                       rep=rep, dry_run=bool(tool_context.state.get("shadow")))
    if out.get("status") == "pending":
        tool_context.state["pending_allocation_task"] = out["task_id"]
    return out


class QuoteWorkflow(BaseAgent):
    """Sales' existing quote workflow: code, run as a sub-agent through AgentTool."""

    async def _run_async_impl(self, ctx: InvocationContext) -> AsyncGenerator[Event, None]:
        text = "".join(p.text or "" for p in ctx.user_content.parts)
        try:
            req = json.loads(text[text.index("{"):])
            out = quote(req["order"], req.get("allocation", {}), req.get("credit", {}), req.get("deliveries", []))
        except (ValueError, KeyError) as e:
            out = {"error": f"build_quote needs JSON with order, allocation, credit and deliveries: {e}"}
        yield Event(author=self.name, invocation_id=ctx.invocation_id,
                    content=types.Content(role="model", parts=[types.Part(text=json.dumps(out))]))


def _toolset(script: str, url_var: str, tools: list[str], env: dict | None = None) -> McpToolset:
    if url := os.environ.get(url_var):
        from google.auth.transport.requests import Request
        from google.oauth2 import id_token
        return McpToolset(connection_params=StreamableHTTPConnectionParams(url=url, timeout=30), tool_filter=tools,
                          header_provider=lambda ctx: {
                              "Authorization": f"Bearer {id_token.fetch_id_token(Request(), url.removesuffix('/mcp'))}"})
    params = StdioServerParameters(command=sys.executable, args=[str(LAB / script), "--stdio"],
                                   env={**os.environ, "PYTHONPATH": str(LAB), **(env or {})})
    return McpToolset(connection_params=StdioConnectionParams(server_params=params, timeout=60), tool_filter=tools)


def shadow_guard(tool, args, tool_context):
    """before_tool_callback: in shadow mode, tools with side effects answer without acting."""
    # SKELETON (Lab step 6). When tool_context.state["shadow"] is true and tool.name is in SIDE_EFFECTS,
    # return a result for the model instead of running the tool: {"request_id": "SHADOW-NOT-FILED",
    # "status": "pending_approval", "note": ...}. Return None to let the tool run.
    raise NotImplementedError("Lab step 6: write shadow_guard (see solution/agent.py)")


def build(release: dict | None = None, model=None) -> Agent:
    release = release or load_release(RELEASE)
    logistics_env = {"LOGISTICS_VERSION": release["tools"]["logistics"]}
    return Agent(
        name="order_desk", model=model or release["model"], instruction=release["instruction"],
        description=f"Harbor order desk, release {release['release']}",
        tools=[request_allocation,
               _toolset("finance_server.py", "FINANCE_URL", ["check_credit", "request_increase"]),
               _toolset("logistics_server.py", "LOGISTICS_URL", ["delivery_options"], logistics_env),
               AgentTool(QuoteWorkflow(name="build_quote", description=(
                   "Sales' quote workflow. Pass one JSON object with order, allocation, credit and deliveries.")))],
        before_tool_callback=shadow_guard)


def _root():
    release = load_release(RELEASE)
    model = None
    if os.environ.get("DESK_MODEL") == "offline":          # adk web without an API key
        sys.path.insert(0, str(LAB))
        from offline_models import OrderDeskWriter
        model = OrderDeskWriter.for_release(release)
    return build(release, model)


root_agent = _root() if os.environ.get("DESK_BUILD_ON_IMPORT", "1") == "1" else None
