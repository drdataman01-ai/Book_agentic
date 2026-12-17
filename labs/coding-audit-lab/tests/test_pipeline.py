"""The whole design on the week's 300 stays, offline: snapshot, run, review, controls."""
import asyncio

import pytest

from larkspur.pipeline import run_coding, take_snapshot
from larkspur.verify import verify_releases, verify_run
from larkspur.warehouse import LocalWarehouse, sql
from offline_model import offline_model
from review import review

CONTROLS = ["c1_reconcile", "c2_grounding", "c3_provider_source", "c4_valid_codes", "c6_coder_actions"]


@pytest.fixture(scope="module")
def week():
    from larkspur import codeset
    wh = LocalWarehouse(":memory:")
    wh.create_tables()
    wh.load("ref_code_set", codeset.rows())
    asyncio.run(take_snapshot(wh, "B-T", "2026-11-09", "2026-11-15", "2026-11-16 06:00:00"))
    m = asyncio.run(run_coding(wh, "B-T", "v1", offline_model("v1"), progress=None))
    review(wh, m["run_id"])
    return wh, m["run_id"]


def test_snapshot_freezes_the_chart_as_of_coding(week):
    wh, _ = week
    assert wh.scalar("SELECT COUNT(*) AS n FROM in_encounters") == 300
    assert wh.scalar("SELECT COUNT(*) AS n FROM in_encounters WHERE NOT ready") == 4
    late = wh.scalar("SELECT COUNT(*) AS n FROM in_passages WHERE signed_at > TIMESTAMP '2026-11-16 06:00:00'")
    assert late == 0


@pytest.mark.parametrize("control", CONTROLS)
def test_controls_pass_on_the_production_run(week, control):
    wh, run_id = week
    assert wh.query(sql(control), run_id=run_id) == []


def test_hashes_and_releases_verify(week):
    wh, run_id = week
    assert verify_run(wh, run_id)["ok"]
    assert verify_releases(wh, run_id)["ok"]


def test_checks_blocked_the_seeded_mistakes(week):
    wh, run_id = week
    kinds = {r["failures"] for r in wh.query("SELECT DISTINCT failures FROM out_suggestions "
                                              "WHERE run_id = @r AND status = 'blocked'", r=run_id)}
    assert kinds == {"NOT_BILLABLE", "NON_PROVIDER_SOURCE", "OTHER_ENCOUNTER"}


def test_sql_controls_catch_what_a_broken_check_would_let_through(week):
    wh, run_id = week
    bad = [("E-10001", 99, "N18.3", "E-10001-D5.p1"),     # header code
           ("E-10002", 99, "E43", "E-10002-D3.p1"),       # nurse's note only
           ("E-10003", 99, "I10", "E-10003-D9.p9")]       # passage not in the snapshot
    for eid, n, code, pid in bad:
        wh.load("out_suggestions", [{"run_id": run_id, "run_date": "2026-11-16", "encounter_id": eid, "line_no": n,
                                     "code": code, "role": "secondary", "rationale": "x", "confidence": 0.9,
                                     "status": "passed", "failures": None, "row_sha256": "x"}])
        wh.load("out_evidence", [{"run_id": run_id, "encounter_id": eid, "line_no": n, "passage_id": pid}])
    try:
        assert [r["code"] for r in wh.query(sql("c4_valid_codes"), run_id=run_id)] == ["N18.3"]
        assert {r["code"] for r in wh.query(sql("c3_provider_source"), run_id=run_id)} == {"E43", "I10"}
        assert [r["passage_id"] for r in wh.query(sql("c2_grounding"), run_id=run_id)] == ["E-10003-D9.p9"]
        assert not verify_run(wh, run_id)["ok"]
    finally:
        wh.query("DELETE FROM out_suggestions WHERE line_no = 99")
        wh.query("DELETE FROM out_evidence WHERE line_no = 99")
    assert verify_run(wh, run_id)["ok"]


def test_an_edited_row_is_found_by_its_hash(week):
    wh, run_id = week
    wh.query("CREATE TABLE t_copy AS SELECT * FROM out_suggestions")
    wh.query("UPDATE t_copy SET code = 'J96.01' WHERE encounter_id = 'E-10001' AND line_no = 3")
    problems = verify_run(wh, run_id, "t_copy")["problems"]
    wh.query("DROP TABLE t_copy")
    assert problems == ["row changed: E-10001 line 3 (now J96.01)"]


def test_recall_finds_ruled_out_sepsis_that_was_billed(week):
    wh, _ = week
    hits = wh.query(sql("recall_ruled_out_sepsis"))
    assert {h["encounter_id"] for h in hits} == {"E-10063", "E-10193", "E-10261"}


def test_replaying_the_same_prompt_on_the_same_snapshot_changes_nothing(week):
    wh, run_id = week
    again = asyncio.run(run_coding(wh, "B-T", "v1", offline_model("v1"), purpose="replay", progress=None))
    assert wh.query(sql("diff_runs"), base_run=run_id, candidate_run=again["run_id"]) == []
    v2 = asyncio.run(run_coding(wh, "B-T", "v2", offline_model("v2"), purpose="replay", progress=None))
    added = {r["code"] for r in wh.query(sql("diff_runs"), base_run=run_id, candidate_run=v2["run_id"])
             if r["change"] == "added"}
    assert added == {"J96.01"}
