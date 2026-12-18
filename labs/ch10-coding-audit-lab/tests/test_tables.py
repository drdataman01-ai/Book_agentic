"""The warehouse layer, hashes and code set: no model, no MCP server."""
from datetime import datetime
from pathlib import Path

from larkspur import codeset, hashing
from larkspur.schema import TABLES, bigquery_ddl

LAB = Path(__file__).resolve().parents[1]


def test_schema_file_is_the_generated_ddl():
    assert (LAB / "sql" / "schema_bigquery.sql").read_text() == bigquery_ddl()


def test_eleven_tables_and_partitions_are_dates():
    assert len(TABLES) == 11
    for t in TABLES:
        cols = {c.name: c.type for c in t.columns}
        if t.partition:
            assert cols[t.partition] == "DATE"
        assert all(c in cols for c in t.cluster) and len(t.cluster) <= 4


def test_load_and_query_with_bigquery_sql(wh):
    rows = wh.query("SELECT code, billable FROM ref_code_set WHERE code_set = @cs AND NOT billable", cs=codeset.CODE_SET)
    assert rows == [{"code": "N18.3", "billable": False}]
    n = wh.scalar("SELECT COUNTIF(severity = 'major') AS n FROM ref_code_set")
    assert n == 6


def test_search_puts_the_header_first_for_the_short_phrase():
    assert codeset.search("CKD stage 3")[0]["code"] == "N18.3"
    assert codeset.search("Chronic kidney disease stage 3 unspecified")[0]["code"] == "N18.30"
    assert codeset.search("Severe sepsis with acute organ dysfunction")[0]["code"] == "R65.20"


def test_snapshot_hash_ignores_how_the_warehouse_returns_timestamps():
    enc = {"encounter_id": "E-1", "facility": "F", "patient_ref": "PT-1", "admit_at": "2026-11-12 10:00:00",
           "discharge_at": "2026-11-14 10:00:00", "payer_class": "Medicare", "discharge_disposition": "home"}
    p = {"passage_id": "E-1-D1.p1", "doc_id": "E-1-D1", "doc_type": "Note", "author_role": "physician",
         "signed_at": "2026-11-12 11:00:00", "text": "Hypertension."}
    as_returned = {**enc, "admit_at": datetime(2026, 11, 12, 10), "discharge_at": datetime(2026, 11, 14, 10)}
    assert hashing.snapshot_hash(enc, [p]) == hashing.snapshot_hash(as_returned, [{**p, "signed_at": datetime(2026, 11, 12, 11)}])
    assert hashing.snapshot_hash(enc, [p]) != hashing.snapshot_hash(enc, [{**p, "text": "Hypertension, resolved."}])


def test_row_hash_covers_code_and_evidence():
    row = {"run_id": "R-1", "encounter_id": "E-1", "line_no": 1, "code": "E78.5", "role": "secondary",
           "rationale": "x", "confidence": 0.93, "status": "passed", "failures": None}
    h = hashing.suggestion_hash(row, ["E-1-D5.p2"])
    assert h != hashing.suggestion_hash({**row, "code": "J96.01"}, ["E-1-D5.p2"])
    assert h != hashing.suggestion_hash(row, ["E-1-D5.p3"])
    assert h == hashing.suggestion_hash({**row, "confidence": 0.9300001}, ["E-1-D5.p2"])
