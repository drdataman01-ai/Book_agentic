"""Telemetry MCP server for Parcelpoint (Chapter 7; owner: SRE team).

Four read-only, task-shaped tools (Table 7.3), each limited to one service
and a window of at most two hours, plus a search of the runbooks and past
incidents. It serves the ten recorded incidents in data/; a deployed
version would read Cloud Monitoring and Cloud Logging instead.
"""
import os
import sys

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from parcelpoint.telemetry import TelemetryError, get_telemetry

server = MCPServer("parcelpoint-telemetry")
READ = ToolAnnotations(read_only_hint=True)


def _safe(fn, *args):
    try:
        return fn(*args)
    except TelemetryError as e:
        return {"error": str(e)}


@server.tool(annotations=READ)
def error_rate(service: str, start: str, end: str) -> dict:
    """Error rate of one service between two times (ISO 8601 UTC, e.g. 2026-11-02T01:15:00Z),
    at most 2 hours apart. Returns baseline, peak, onset and an evidence_id."""
    return _safe(get_telemetry().error_rate, service, start, end)


@server.tool(annotations=READ)
def latency(service: str, start: str, end: str, percentile: int = 95) -> dict:
    """Latency (percentile 50, 95 or 99, in ms) of one service between two times,
    at most 2 hours apart. Returns baseline, peak, onset and an evidence_id."""
    return _safe(get_telemetry().latency, service, start, end, percentile)


@server.tool(annotations=READ)
def search_logs(service: str, start: str, end: str, text: str = "", limit: int = 20) -> dict:
    """Search one service's logs between two times for lines containing every word of `text`
    (empty text: warnings and errors). At most 50 lines; secrets are redacted.
    Each line has an evidence_id."""
    return _safe(get_telemetry().search_logs, service, start, end, text, limit)


@server.tool(annotations=READ)
def recent_changes(service: str, before: str, hours: int = 6) -> dict:
    """Deployments and configuration changes to one service in the `hours` (at most 24)
    before a time. Each change's evidence_id is its change ID."""
    return _safe(get_telemetry().recent_changes, service, before, hours)


@server.tool(annotations=READ)
def search_runbooks(text: str) -> dict:
    """Search the runbooks and past incidents. Returns at most three, each with an evidence_id."""
    return get_telemetry().search_runbooks(text)


if __name__ == "__main__":
    if "--stdio" in sys.argv:
        server.run(transport="stdio")
    else:
        server.run(transport="streamable-http", host="0.0.0.0",
                   port=int(os.environ.get("PORT", "8080")), stateless_http=True)
