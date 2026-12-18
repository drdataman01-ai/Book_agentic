"""The case agent (Level 4): gathers what an analyst would and writes a case summary.

It reads through two read-only MCP servers -- fraud analytics' scoring server
and the cards team's card-history server -- with at most eight tool calls.
It has no write tools and states no conclusion: the analyst decides.
"""
import os
import sys
from pathlib import Path

from google.adk.agents import Agent
from google.adk.tools.mcp_tool import McpToolset, StdioConnectionParams, StreamableHTTPConnectionParams
from mcp import StdioServerParameters

LAB = Path(__file__).resolve().parents[1]
MODEL = os.environ.get("CASE_MODEL", "gemini-3.6-flash")
MAX_TOOL_CALLS = 8

INSTRUCTION = """You prepare the case summary for a Northgate fraud analyst reviewing one flagged
card-not-present transaction. Gather the facts with your tools, then write the summary.

Write exactly four short sections:
1. What happened: amount, merchant category, channel, date.
2. Why it was flagged: in plain language, the model's top factors from explain_score.
   Cite each factor you mention as {factor:name}, using the factor names explain_score
   returns, for example {factor:amount_vs_history}. Cite only factors explain_score lists
   among the transaction's top factors, and never a factor you inferred yourself.
3. What is unusual for this cardholder, compared with their own recent history.
4. Similar cases and their outcomes.

Do not say whether the transaction is fraud, and do not recommend a decision: the analyst
decides. Never include a full card number or a person's name. Use at most eight tool calls."""


def _toolset(script: str, url_var: str, tools: list[str]) -> McpToolset:
    if url := os.environ.get(url_var):
        from google.auth.transport.requests import Request
        from google.oauth2 import id_token
        return McpToolset(connection_params=StreamableHTTPConnectionParams(url=url, timeout=30),
                          tool_filter=tools, header_provider=lambda ctx: {
                              "Authorization": f"Bearer {id_token.fetch_id_token(Request(), url.removesuffix('/mcp'))}"})
    params = StdioServerParameters(command=sys.executable, args=[str(LAB / script), "--stdio"],
                                   env={**os.environ, "PYTHONPATH": str(LAB)})
    return McpToolset(connection_params=StdioConnectionParams(server_params=params, timeout=60),
                      tool_filter=tools)


def tool_budget(tool, args, tool_context):
    """before_tool_callback: at most eight calls per summary, counted in code."""
    used = tool_context.state.get("temp:tool_calls", 0)
    if used >= MAX_TOOL_CALLS:
        return {"error": "Tool budget of 8 calls reached. Write the summary now."}
    tool_context.state["temp:tool_calls"] = used + 1
    return None


def make_agent(model=None) -> Agent:
    return Agent(
        name="case_agent", model=model or MODEL, instruction=INSTRUCTION,
        tools=[_toolset("scoring_server.py", "SCORING_URL", ["explain_score", "similar_cases"]),
               _toolset("card_history_server.py", "CARD_HISTORY_URL",
                        ["recent_txns", "devices", "merchant_profile"])],
        before_tool_callback=tool_budget)


root_agent = make_agent()
