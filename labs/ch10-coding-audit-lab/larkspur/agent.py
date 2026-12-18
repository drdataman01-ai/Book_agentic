"""The coding agent (Level 4, read-only): proposes codes for one stay from its frozen chart.

It reads no live system. Code gives it the stay's snapshot from in_passages,
and its only tools are the code-set server's two read-only lookups, at most
twelve calls per stay. It has no write tool: it replies with JSON, and code
checks the reply and writes the output tables.
"""
import os
import sys
from pathlib import Path

from google.adk.agents import Agent
from google.adk.tools.mcp_tool import McpToolset, StdioConnectionParams, StreamableHTTPConnectionParams
from mcp import StdioServerParameters

LAB = Path(__file__).resolve().parents[1]
MODEL = os.environ.get("CODING_MODEL", "gemini-3.6-flash")
AGENT_VERSION = "coding_agent@1.0"
MAX_TOOL_CALLS = 12


def instruction(prompt_version: str) -> str:
    return (LAB / "prompts" / f"coding_{prompt_version}.txt").read_text()


def code_set_tools() -> McpToolset:
    if url := os.environ.get("CODE_SET_URL"):
        return McpToolset(connection_params=StreamableHTTPConnectionParams(url=url, timeout=30),
                          tool_filter=["search_codes", "code_details"])
    params = StdioServerParameters(command=sys.executable, args=[str(LAB / "code_set_server.py"), "--stdio"],
                                   env={**os.environ, "PYTHONPATH": str(LAB)})
    return McpToolset(connection_params=StdioConnectionParams(server_params=params, timeout=60),
                      tool_filter=["search_codes", "code_details"])


def tool_budget(tool, args, tool_context):
    """before_tool_callback: at most twelve lookups per stay, counted in code."""
    used = tool_context.state.get("temp:tool_calls", 0)
    if used >= MAX_TOOL_CALLS:
        return {"error": "Tool budget of 12 calls reached. Reply with the JSON now."}
    tool_context.state["temp:tool_calls"] = used + 1
    return None


def make_agent(prompt_version: str = "v1", model=None) -> Agent:
    return Agent(name="coding_agent", model=model or MODEL, instruction=instruction(prompt_version),
                 tools=[code_set_tools()], before_tool_callback=tool_budget)


def packet(encounter: dict, passages: list[dict], code_set: str) -> str:
    """The user message: one stay's frozen chart, one passage per line."""
    head = (f"Encounter: {encounter['encounter_id']} ({encounter['facility']}; admitted {encounter['admit_at']}; "
            f"discharged {encounter['discharge_at']})\nCode set: {code_set}\nPassages:")
    body = "\n".join(f"[{p['passage_id']}] ({p['doc_type']}; {p['author_role']}; signed {p['signed_at']}) {p['text']}"
                     for p in sorted(passages, key=lambda p: (p['doc_id'], int(p['passage_id'].rsplit('.p', 1)[1]))))
    return f"{head}\n{body}"
