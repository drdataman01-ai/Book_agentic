"""The BigQuery code path, end to end, against a fake client.

The fake stands in for google.cloud.bigquery.Client only. Everything else is
the real library: Dataset, Table, SchemaField, TimePartitioning,
LoadJobConfig, QueryJobConfig and ScalarQueryParameter. The fake checks what
BigQuery would check (required fields present, values in the declared types,
a default dataset on every query, typed parameters, SQL that parses as
GoogleSQL) and then runs the work in DuckDB. It returns TIMESTAMP values with
a UTC time zone, as BigQuery does, so the hashes are tested against that too.
"""
import asyncio
import re
from datetime import datetime, timezone

import pytest
import sqlglot

from larkspur import codeset
from larkspur.pipeline import run_coding, take_snapshot
from larkspur.schema import BY_NAME
from larkspur.verify import verify_releases, verify_run
from larkspur.warehouse import BigQueryWarehouse, LocalWarehouse, sql
from offline_model import offline_model
from review import review

PATTERNS = {"TIMESTAMP": r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$", "DATE": r"^\d{4}-\d{2}-\d{2}$"}


class _Done:
    def result(self):
        return self


class _Row(dict):
    def items(self):
        return super().items()


class FakeClient:
    def __init__(self, project=None, location=None):
        self.project, self.location = project, location
        self.backing = LocalWarehouse(":memory:")
        self.tables, self.loads, self.queries = {}, 0, 0

    def create_dataset(self, ds, exists_ok=False):
        assert ds.location == "US"

    def delete_table(self, tid, not_found_ok=False):
        self.tables.pop(tid, None)

    def create_table(self, table, exists_ok=False):
        self.tables[table.table_id] = table
        if len(self.tables) == len(BY_NAME):
            self.backing.create_tables()

    def load_table_from_json(self, rows, table_id, job_config=None):
        name = table_id.split(".")[-1]
        assert job_config.source_format == "NEWLINE_DELIMITED_JSON"
        assert job_config.write_disposition == "WRITE_APPEND"
        cols = {f.name: f for f in job_config.schema}
        assert list(cols) == [c.name for c in BY_NAME[name].columns]
        for r in rows:
            for k, f in cols.items():
                v = r.get(k)
                if v is None:
                    assert f.mode == "NULLABLE", f"{name}.{k} is REQUIRED"
                    continue
                if f.field_type in PATTERNS:
                    assert isinstance(v, str) and re.match(PATTERNS[f.field_type], v), f"{name}.{k}={v!r}"
                elif f.field_type == "BOOLEAN" or f.field_type == "BOOL":
                    assert isinstance(v, bool)
                elif f.field_type in ("INTEGER", "INT64"):
                    assert isinstance(v, int) and not isinstance(v, bool)
                elif f.field_type in ("FLOAT", "FLOAT64"):
                    assert isinstance(v, (int, float))
                else:
                    assert isinstance(v, str)
        self.backing.load(name, rows)
        self.loads += 1
        return _Done()

    def query(self, text, job_config=None):
        assert job_config.default_dataset.dataset_id == "larkspur_coding"
        sqlglot.parse(text, read="bigquery")
        params = {}
        for p in job_config.query_parameters:
            assert p.type_ in ("STRING", "INT64", "FLOAT64", "BOOL", "DATE", "TIMESTAMP")
            params[p.name] = p.value
        self.queries += 1
        rows = self.backing.query(text, **params)
        out = []
        for r in rows:
            out.append(_Row({k: v.replace(tzinfo=timezone.utc) if isinstance(v, datetime) else v
                             for k, v in r.items()}))
        return _Result(out)

    def delete_dataset(self, ref, delete_contents=False, not_found_ok=False):
        pass


class _Result(list):
    def result(self):
        return self


@pytest.fixture(scope="module")
def bq():
    from google.cloud import bigquery
    real = bigquery.Client
    bigquery.Client = FakeClient
    try:
        wh = BigQueryWarehouse(project="lab-project", dataset="larkspur_coding", location="US")
    finally:
        bigquery.Client = real
    wh.create_tables()
    wh.load("ref_code_set", codeset.rows())
    asyncio.run(take_snapshot(wh, "B-BQ", "2026-11-09", "2026-11-15", "2026-11-16 06:00:00"))
    m = asyncio.run(run_coding(wh, "B-BQ", "v1", offline_model("v1"), progress=None))
    review(wh, m["run_id"])
    return wh, m["run_id"]


def test_tables_are_partitioned_and_clustered(bq):
    wh, _ = bq
    t = wh.client.tables
    assert t["in_passages"].time_partitioning.field == "batch_date"
    assert t["out_suggestions"].time_partitioning.field == "run_date"
    assert t["out_suggestions"].clustering_fields == ["run_id", "encounter_id"]
    assert len(t) == 11


def test_every_write_is_a_load_job(bq):
    wh, _ = bq
    assert wh.client.loads >= 11


@pytest.mark.parametrize("control", ["c1_reconcile", "c2_grounding", "c3_provider_source", "c4_valid_codes",
                                     "c6_coder_actions"])
def test_controls_through_bigquery(bq, control):
    wh, run_id = bq
    assert wh.query(sql(control), run_id=run_id) == []


def test_hashes_verify_with_bigquery_timestamps(bq):
    wh, run_id = bq
    v = verify_run(wh, run_id)
    assert v["ok"], v["problems"]
    assert verify_releases(wh, run_id)["ok"]
