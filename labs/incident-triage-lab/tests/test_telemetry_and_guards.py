"""The telemetry tools' limits, correlation, and the brief guardrail."""
import json

import pytest

from parcelpoint.correlate import correlate
from parcelpoint.telemetry import TelemetryError, get_telemetry
from triage_agent.guards import EVIDENCE, MAX_TOOL_CALLS, clean_brief, enforce_budget
from conftest import LAB


class Ctx:
    def __init__(self, state):
        self.state = state


def test_windows_are_bounded_and_services_known():
    t = get_telemetry(False)
    with pytest.raises(TelemetryError):
        t.error_rate("lockers-api", "2026-11-02T00:00:00Z", "2026-11-02T03:00:00Z")
    with pytest.raises(TelemetryError):
        t.error_rate("mainframe", "2026-11-02T01:00:00Z", "2026-11-02T02:00:00Z")


def test_log_search_is_capped_at_50_lines():
    r = get_telemetry(False).search_logs("lockers-api", "2026-11-12T09:00:00Z", "2026-11-12T10:30:00Z",
                                         "connection pool", 500)
    assert r["matched"] > 50 and len(r["lines"]) == 50


def test_correlation_pages_once_per_incident():
    alerts = [json.loads(l) for l in (LAB / "data/alerts.jsonl").open()]
    groups = [g for g in correlate(alerts) if not g["noise"]]
    assert len(groups) == 10
    assert len(correlate(alerts)) < sum(a["state"] == "firing" for a in alerts) / 1.9


def test_the_guardrail_keeps_only_evidence_the_tools_returned():
    brief = {"hypotheses": [
        {"cause": "deploy", "evidence": ["C-3101", "M:made-up"]},
        {"cause": "a hunch", "evidence": []},
        {"cause": "invented", "evidence": ["L-999999"]}]}
    cleaned, removed = clean_brief(brief, {"C-3101"})
    assert cleaned["hypotheses"] == [{"cause": "deploy", "evidence": ["C-3101"]}]
    assert removed == ["a hunch", "invented"]


def test_evidence_ids_are_found_in_mcp_text_results():
    payload = json.dumps({"content": [{"text": json.dumps({"lines": [{"evidence_id": "L-000042"}]})}]})
    assert EVIDENCE.findall(payload) == ["L-000042"]


def test_the_tool_budget_is_enforced_in_code():
    ctx = Ctx({"temp:tool_calls": MAX_TOOL_CALLS, "temp:started": 1e18})
    assert "budget" in enforce_budget(None, {}, ctx)["error"]
