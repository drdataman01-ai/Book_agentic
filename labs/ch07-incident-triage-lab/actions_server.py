"""Actions MCP server for Parcelpoint (Chapter 7; owner: SRE team).

Code calls it in step 6 of Table 7.3, after step 4's checks; the agent has
no action tools at all. Every request is re-authorized here with the
catalog's rule, in a context the server builds from telemetry.
"""
import os
import sys

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from parcelpoint.actions import ActionServer

server = MCPServer("parcelpoint-actions")
actions = ActionServer(change_freeze=os.environ.get("CHANGE_FREEZE") == "1")


def _request(name, incident_id, service, target, at, approval):
    return actions.request(incident_id, name, service, target, at, approval)


@server.tool(annotations=ToolAnnotations(destructive_hint=False))
def scale_within_limits(incident_id: str, service: str, at: str, approval: str = "") -> dict:
    """Scale one service up within its configured replica limit."""
    return _request("scale_within_limits", incident_id, service, None, at, approval or None)


@server.tool(annotations=ToolAnnotations(destructive_hint=False))
def restart_one(incident_id: str, service: str, instance: str, at: str, approval: str = "") -> dict:
    """Restart a single instance that is failing health checks while its peers are healthy."""
    return _request("restart_one", incident_id, service, instance, at, approval or None)


@server.tool(annotations=ToolAnnotations(destructive_hint=False))
def rollback_last(incident_id: str, service: str, at: str, approval: str = "") -> dict:
    """Roll back the service's last deployment or configuration change (Tier 2: needs approval)."""
    return _request("rollback_last", incident_id, service, None, at, approval or None)


if __name__ == "__main__":
    if "--stdio" in sys.argv:
        server.run(transport="stdio")
    else:
        server.run(transport="streamable-http", host="0.0.0.0",
                   port=int(os.environ.get("PORT", "8080")), stateless_http=True)
