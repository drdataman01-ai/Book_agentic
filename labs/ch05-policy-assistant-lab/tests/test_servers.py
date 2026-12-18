"""The two HR MCP servers, through the MCP protocol, as the agent and front end call them."""
import asyncio
import json
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from conftest import LAB


def call(script, tool, calls):
    async def run():
        params = StdioServerParameters(command=sys.executable, args=[str(LAB / script), "--stdio"])
        async with stdio_client(params) as (r, w), ClientSession(r, w) as s:
            await s.initialize()
            out = []
            for args in calls:
                res = await s.call_tool(tool, args)
                out.append(res.structured_content or json.loads(res.content[0].text))
            return out
    return asyncio.run(run())


def test_directory_returns_the_profile():
    [p] = call("hr_directory_server.py", "get_profile", [{"email": "DE.Manager@alderfinch.example"}])
    assert p == {"ok": True, "email": "de.manager@alderfinch.example", "country": "DE",
                 "grade": 8, "is_manager": True}


def test_directory_does_not_guess_unknown_people():
    [p] = call("hr_directory_server.py", "get_profile", [{"email": "ceo@example.com"}])
    assert p == {"ok": False, "error": "NOT_FOUND"}


def test_one_ticket_per_conversation():
    args = {"conversation_id": "c-1", "employee_email": "uk.grade4@alderfinch.example",
            "question": "Can I bring my dog?", "found": []}
    first, second = call("hr_ticket_server.py", "create_ticket", [args, args])
    assert first["ticket_id"] == second["ticket_id"] and second["duplicate"] is True


def test_the_agent_has_no_write_tools():
    from app.agent import root_agent
    assert [getattr(t, "__name__", getattr(t, "name", "")) for t in root_agent.tools] == \
        ["search_policies"]
