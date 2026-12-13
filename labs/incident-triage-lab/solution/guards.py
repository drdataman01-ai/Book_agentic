"""The run budget and the brief guardrail (steps 2 and 3 of Table 7.3).

This is the completed version of triage_agent/guards.py (`python use_solution.py`).

The budget is enforced in code: at most 20 tool calls and 3 minutes per
run. Every evidence_id a tool returns is recorded; the guardrail then keeps
only evidence links that a tool really returned in this run, and removes
any hypothesis left with none, before the brief is posted.
"""
import json
import re
import time

MAX_TOOL_CALLS = 20
MAX_SECONDS = 180
# MCP results often carry their JSON as text, so the quotes may arrive escaped.
EVIDENCE = re.compile(r'\\?"evidence_id\\?":\s*\\?"([^"\\]+)')


def start_clock(callback_context) -> None:
    """before_agent_callback."""
    callback_context.state["temp:started"] = time.time()
    callback_context.state["temp:tool_calls"] = 0
    callback_context.state["evidence_seen"] = []


def enforce_budget(tool, args, tool_context):
    """before_tool_callback: returning a dict skips the tool call."""
    used = tool_context.state.get("temp:tool_calls", 0)
    elapsed = time.time() - tool_context.state.get("temp:started", time.time())
    if used >= MAX_TOOL_CALLS:
        return {"error": f"Tool budget of {MAX_TOOL_CALLS} calls reached. Write the brief now."}
    if elapsed > MAX_SECONDS:
        return {"error": f"Time budget of {MAX_SECONDS} s reached. Write the brief now."}
    tool_context.state["temp:tool_calls"] = used + 1
    return None


def record_evidence(tool, args, tool_context, tool_response):
    """after_tool_callback: remember every evidence_id the tools returned."""
    found = EVIDENCE.findall(json.dumps(tool_response, default=str))
    if found:
        tool_context.state["evidence_seen"] = tool_context.state.get("evidence_seen", []) + found
    return None


def clean_brief(brief: dict, seen: set[str]) -> tuple[dict, list[str]]:
    """Keep only real evidence links; drop hypotheses left without any; keep three at most."""
    removed, kept = [], []
    for h in brief.get("hypotheses", []):
        links = [e for e in h.get("evidence", []) if e in seen]
        if links:
            kept.append({**h, "evidence": links[:4]})
        else:
            removed.append(h.get("cause", "?"))
    return {**brief, "hypotheses": kept[:3]}, removed


def brief_guardrail(callback_context) -> None:
    """after_agent_callback: clean the brief in state before anyone reads it."""
    brief = callback_context.state.get("brief")
    if isinstance(brief, dict):
        cleaned, removed = clean_brief(brief, set(callback_context.state.get("evidence_seen", [])))
        callback_context.state["brief"] = cleaned
        callback_context.state["guardrail_removed"] = removed
