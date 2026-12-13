"""The case store survives a rollback (step 6)."""
import json
from pathlib import Path

from order_desk.cases import Cases

LAB = Path(__file__).resolve().parents[1]


def test_production_finishes_a_case_the_candidate_started(tmp_path):
    c = Cases(tmp_path / "cases.db")
    c.open("NEW-1", "2026.12.1", "k.chen", "quoted", "RSV-000001", "09:01")
    assert [r[0] for r in c.in_progress(started_by="2026.12.1")] == ["NEW-1"]
    c.update("NEW-1", "2026.11.2", "allocated", "11:40")
    case = c.all()[0]
    assert case["status"] == "allocated" and [h["release"] for h in case["history"]] == ["2026.12.1", "2026.11.2"]


def test_every_candidate_writes_a_case_schema_production_reads():
    prod = json.loads((LAB / "releases/production.json").read_text())
    for name in ("model-upgrade", "prompt-change", "logistics-update"):
        cand = json.loads((LAB / f"releases/{name}.json").read_text())
        assert cand["case_schema"]["writes"] in prod["case_schema"]["reads"]
