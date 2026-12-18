"""Tests for step 4's callback, with stand-ins for ADK's tool context."""
from types import SimpleNamespace

from support_agent.callbacks import MAX_TOOL_CALLS, limit_tool_calls


def tool_context():
    return SimpleNamespace(state={}, session=SimpleNamespace(id="s-1"))


def test_code_sets_the_idempotency_key():
    args = {"order_number": "A20417", "line_id": "L2", "quantity": 1}
    tool = SimpleNamespace(name="start_return")
    assert limit_tool_calls(tool, args, tool_context()) is None
    assert args["idempotency_key"] == "s-1:A20417:L2:1"


def test_tool_budget_ends_a_loop():
    ctx, tool = tool_context(), SimpleNamespace(name="get_order_status")
    results = [limit_tool_calls(tool, {}, ctx) for _ in range(MAX_TOOL_CALLS + 1)]
    assert results[:-1] == [None] * MAX_TOOL_CALLS
    assert results[-1]["error"] == "TOOL_BUDGET"
