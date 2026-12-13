"""HR ticketing MCP server for Alder & Finch (Chapter 5; owner: HR Systems).

Step 6 of the grounded design: create a ticket for an HR generalist, but
only after the employee has clicked to confirm. The front end calls this
tool; the agent has no write tools at all. Each conversation can create at
most one ticket, because the conversation ID is the idempotency key (the
last row of the failure walk-through).
"""
import itertools
import os
import sys

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

server = MCPServer("af-hr-ticketing")
TICKETS: dict[str, dict] = {}          # conversation_id -> ticket
_numbers = itertools.count(1)


@server.tool(annotations=ToolAnnotations(destructive_hint=False, idempotent_hint=True))
def create_ticket(conversation_id: str, employee_email: str, question: str,
                  found: list[str]) -> dict:
    """Open an HR ticket with the employee's question and the documents found.

    Calling it again for the same conversation returns the same ticket.
    """
    if conversation_id in TICKETS:
        return {"ok": True, "duplicate": True, **TICKETS[conversation_id]}
    ticket = {"ticket_id": f"HR-{next(_numbers):05d}", "employee_email": employee_email,
              "question": question, "found": found, "queue": "hr-generalists",
              "respond_within": "1 business day"}
    TICKETS[conversation_id] = ticket
    return {"ok": True, "duplicate": False, **ticket}


if __name__ == "__main__":
    if "--stdio" in sys.argv:
        server.run(transport="stdio")
    else:
        server.run(transport="streamable-http", host="0.0.0.0",
                   port=int(os.environ.get("PORT", "8080")), stateless_http=True)
