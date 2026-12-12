"""Callbacks for step 4's agent: code that ADK runs before every tool call."""
from typing import Any

from google.adk.tools.base_tool import BaseTool
from google.adk.tools.tool_context import ToolContext

MAX_TOOL_CALLS = 6              # Table 2.8, step 4: at most six calls


def limit_tool_calls(tool: BaseTool, args: dict[str, Any],
                     tool_context: ToolContext) -> dict | None:
    """Before each tool call: enforce the budget and set the idempotency key."""
    used = tool_context.state.get("tool_calls", 0) + 1
    tool_context.state["tool_calls"] = used
    if used > MAX_TOOL_CALLS:
        return {"ok": False, "error": "TOOL_BUDGET",
                "next_step": "Stop calling tools and write your case note."}
    if tool.name == "start_return":
        # The key comes from code, not from the model: the same request in the
        # same conversation always gets the same key, so a retry is harmless.
        args["idempotency_key"] = "{}:{}:{}:{}".format(
            tool_context.session.id, args.get("order_number"),
            args.get("line_id"), args.get("quantity"))
    return None                         # None means: run the tool as asked
