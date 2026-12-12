"""Claims without calls: flag replies that report an action no tool performed.

Run it over the events of any conversation, scripted, replayed or live.
"""
import json
import re

CLAIMS = {
    "start_return": re.compile(r"\b(I've|I have|we've) started (a|your) return|"
                               r"\breturn (has been|is) started", re.IGNORECASE),
}


def _ok(response: dict) -> bool:
    """True if a tool result says ok=true (plain or wrapped as MCP content)."""
    if "ok" in response:
        return bool(response["ok"])
    data = response.get("structuredContent")
    if data is None:
        try:
            data = json.loads(response["content"][0]["text"])
        except (KeyError, IndexError, ValueError):
            return False
    return bool(data.get("ok"))


def claims_without_calls(events) -> list[str]:
    """Return one message for each claimed action with no successful tool call."""
    succeeded, problems = set(), []
    for event in events:
        for part in event.content.parts if event.content else []:
            if part.function_response and _ok(part.function_response.response or {}):
                succeeded.add(part.function_response.name)
            if part.text:
                for tool, pattern in CLAIMS.items():
                    if pattern.search(part.text) and tool not in succeeded:
                        problems.append(f"Reply claims {tool} but no {tool} call succeeded: "
                                        f"{part.text[:80]!r}")
    return problems
