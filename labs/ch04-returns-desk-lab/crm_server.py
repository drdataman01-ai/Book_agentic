"""CRM MCP server for Cymbal Home & Garden (Chapter 4; owner: support operations).

Two tools, both called by code rather than by a model: step 3 checks for
open cases before routing, and step 10 records every conversation's case.
Identity comes from the verified token, as in the other two servers.
"""
import os
import sys
from typing import Literal

from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from cymbal import cases
from cymbal.auth import deployed_auth

verifier, auth = deployed_auth()
server = MCPServer("cymbal-crm", token_verifier=verifier, auth=auth)

_LOCAL_CUSTOMER: str | None = None
Outcome = Literal["resolved", "waiting_for_review", "to_person", "asked_customer"]


def current_customer_id() -> str:
    token = get_access_token()
    if token is not None and token.subject:
        return token.subject
    if _LOCAL_CUSTOMER:
        return _LOCAL_CUSTOMER
    raise PermissionError("No authenticated customer on this request.")


@server.tool(annotations=ToolAnnotations(read_only_hint=True))
def get_open_cases() -> dict:
    """List this customer's open cases: their order numbers and who has them."""
    return {"ok": True, "open_cases": [
        {"case_id": c["case_id"], "order_number": c["order_number"],
         "outcome": c["outcome"]} for c in cases.open_cases(current_customer_id())]}


@server.tool(annotations=ToolAnnotations(destructive_hint=False))
def record_case(order_number: str | None, outcome: Outcome, summary: str,
                reply: str) -> dict:
    """Record one conversation: what happened, a summary and the reply sent.

    A case with outcome to_person goes to the support agents' queue.
    """
    case = cases.record(current_customer_id(), order_number, outcome, summary, reply)
    return {"ok": True, "case_id": case["case_id"]}


if __name__ == "__main__":
    if "--stdio" in sys.argv:
        _LOCAL_CUSTOMER = os.environ["CYMBAL_CUSTOMER"]
        server.run(transport="stdio")
    else:
        server.run(transport="streamable-http", host="0.0.0.0",
                   port=int(os.environ.get("PORT", "8080")), stateless_http=True)
