"""Where the tables live: BigQuery, or a local DuckDB file with the same SQL.

    wh = connect()                       # reads LARKSPUR_WAREHOUSE
    wh.load("in_passages", rows)         # append rows (a load job in BigQuery)
    wh.query(sql("reconcile"), run_id="R-...")   # BigQuery SQL, @parameters

Every query in this lab is written once, in BigQuery's GoogleSQL, with
unqualified table names and @named parameters. In BigQuery the dataset is
the job's default dataset. Locally, sqlglot translates the same SQL to
DuckDB, so what you run on your laptop is what you will run in the cloud.

Environment:
  LARKSPUR_WAREHOUSE   local (default) or bigquery
  LARKSPUR_DB          local file, default runs/warehouse.duckdb
  GOOGLE_CLOUD_PROJECT, BQ_DATASET (default larkspur_coding), BQ_LOCATION (default US)
"""
import json
import os
import tempfile
from datetime import date, datetime
from pathlib import Path

from .schema import BY_NAME, TABLES

LAB = Path(__file__).resolve().parents[1]
DUCK_TYPES = {"STRING": "VARCHAR", "INT64": "BIGINT", "FLOAT64": "DOUBLE", "BOOL": "BOOLEAN",
              "DATE": "DATE", "TIMESTAMP": "TIMESTAMP"}


def sql(name: str) -> str:
    """The text of sql/<name>.sql."""
    return (LAB / "sql" / f"{name}.sql").read_text()


def _plain(v):
    if isinstance(v, datetime):
        return v.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(v, date):
        return v.isoformat()
    return v


class Warehouse:
    kind = "base"

    def create_tables(self, replace: bool = False): ...
    def load(self, table: str, rows: list[dict]): ...
    def query(self, text: str, **params) -> list[dict]: ...
    def drop_all(self): ...

    def scalar(self, text: str, **params):
        rows = self.query(text, **params)
        return next(iter(rows[0].values())) if rows else None


class LocalWarehouse(Warehouse):
    """DuckDB in one file. The SQL is translated from BigQuery's dialect by sqlglot."""
    kind = "local"

    def __init__(self, path: str | Path | None = None):
        import duckdb
        self.path = Path(path or os.environ.get("LARKSPUR_DB", LAB / "runs" / "warehouse.duckdb"))
        if str(self.path) != ":memory:":
            self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = duckdb.connect(str(self.path))
        self.name = f"duckdb:{self.path.name}"

    def create_tables(self, replace: bool = False):
        for t in TABLES:
            if replace:
                self.db.execute(f"DROP TABLE IF EXISTS {t.name}")
            cols = ", ".join(f"{c.name} {DUCK_TYPES[c.type]}{' NOT NULL' if c.mode == 'REQUIRED' else ''}"
                             for c in t.columns)
            self.db.execute(f"CREATE TABLE IF NOT EXISTS {t.name} ({cols})")

    def load(self, table: str, rows: list[dict]):
        if not rows:
            return
        cols = BY_NAME[table].columns
        spec = "{" + ", ".join(f"'{c.name}': '{DUCK_TYPES[c.type]}'" for c in cols) + "}"
        with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as f:
            for r in rows:
                f.write(json.dumps({c.name: _plain(r.get(c.name)) for c in cols}) + "\n")
            tmp = f.name
        try:
            names = ", ".join(c.name for c in cols)
            self.db.execute(f"INSERT INTO {table} ({names}) SELECT {names} FROM "
                            f"read_json('{tmp}', format='newline_delimited', columns={spec})")
        finally:
            os.unlink(tmp)

    def translate(self, text: str) -> str:
        import sqlglot
        return ";\n".join(sqlglot.transpile(text, read="bigquery", write="duckdb"))

    def query(self, text: str, **params) -> list[dict]:
        cur = self.db.execute(self.translate(text), {k: _plain(v) for k, v in params.items()} or None)
        if cur.description is None:
            return []
        names = [d[0] for d in cur.description]
        return [dict(zip(names, row)) for row in cur.fetchall()]

    def drop_all(self):
        self.db.close()
        if self.path.exists():
            self.path.unlink()


class BigQueryWarehouse(Warehouse):
    """One BigQuery dataset. Rows arrive by load job (free, and all-or-nothing per call)."""
    kind = "bigquery"

    def __init__(self, project: str | None = None, dataset: str | None = None, location: str | None = None):
        from google.cloud import bigquery
        self.bq = bigquery
        self.project = project or os.environ["GOOGLE_CLOUD_PROJECT"]
        self.dataset = dataset or os.environ.get("BQ_DATASET", "larkspur_coding")
        self.location = location or os.environ.get("BQ_LOCATION", "US")
        self.client = bigquery.Client(project=self.project, location=self.location)
        self.ref = f"{self.project}.{self.dataset}"
        self.name = f"bigquery:{self.ref}"

    def _schema(self, table: str):
        return [self.bq.SchemaField(c.name, c.type, mode=c.mode, description=c.description)
                for c in BY_NAME[table].columns]

    def create_tables(self, replace: bool = False):
        ds = self.bq.Dataset(self.ref)
        ds.location = self.location
        ds.description = "Larkspur Health coding design (Chapter 10 lab). Synthetic data only."
        self.client.create_dataset(ds, exists_ok=True)
        for t in TABLES:
            tid = f"{self.ref}.{t.name}"
            if replace:
                self.client.delete_table(tid, not_found_ok=True)
            table = self.bq.Table(tid, schema=self._schema(t.name))
            table.description = t.description
            if t.partition:
                table.time_partitioning = self.bq.TimePartitioning(field=t.partition)
            if t.cluster:
                table.clustering_fields = list(t.cluster)
            self.client.create_table(table, exists_ok=True)

    def load(self, table: str, rows: list[dict]):
        if not rows:
            return
        cfg = self.bq.LoadJobConfig(schema=self._schema(table),
                                    source_format=self.bq.SourceFormat.NEWLINE_DELIMITED_JSON,
                                    write_disposition=self.bq.WriteDisposition.WRITE_APPEND)
        names = [c.name for c in BY_NAME[table].columns]
        payload = [{k: _plain(r.get(k)) for k in names} for r in rows]
        self.client.load_table_from_json(payload, f"{self.ref}.{table}", job_config=cfg).result()

    def query(self, text: str, **params) -> list[dict]:
        qp = []
        for k, v in params.items():
            if isinstance(v, bool):
                t = "BOOL"
            elif isinstance(v, int):
                t = "INT64"
            elif isinstance(v, float):
                t = "FLOAT64"
            elif isinstance(v, datetime):
                t, v = "TIMESTAMP", v
            elif isinstance(v, date):
                t = "DATE"
            else:
                t = "STRING"
            qp.append(self.bq.ScalarQueryParameter(k, t, v))
        cfg = self.bq.QueryJobConfig(default_dataset=self.ref, query_parameters=qp)
        result = self.client.query(text, job_config=cfg).result()
        return [dict(row.items()) for row in result]

    def drop_all(self):
        self.client.delete_dataset(self.ref, delete_contents=True, not_found_ok=True)


def connect(kind: str | None = None) -> Warehouse:
    kind = kind or os.environ.get("LARKSPUR_WAREHOUSE", "local")
    if kind == "bigquery":
        return BigQueryWarehouse()
    if kind == "local":
        return LocalWarehouse()
    raise ValueError(f"LARKSPUR_WAREHOUSE must be local or bigquery, not {kind!r}")
