"""The eleven tables of the coding design (Section 10.5), as one definition.

setup_warehouse.py turns these into BigQuery tables, or DuckDB tables when
you run locally, and `python setup_warehouse.py --print-ddl` prints the
BigQuery DDL (sql/schema_bigquery.sql is that output).

Four groups of tables:
  ref_   reference data the design depends on, versioned (the code set)
  in_    INPUT tables: the frozen snapshot of each chart, taken by code
  out_   OUTPUT tables: what the agent proposed and what the checks found,
         plus the run manifest. Written once per run, never updated.
  coder_actions, billing_releases: what people decided and what left
         the building. Appended, never updated.
"""
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Col:
    name: str
    type: str                       # BigQuery type: STRING, INT64, FLOAT64, BOOL, DATE, TIMESTAMP
    mode: str = "REQUIRED"          # REQUIRED or NULLABLE
    description: str = ""


@dataclass(frozen=True)
class Table:
    name: str
    description: str
    columns: list = field(default_factory=list)
    partition: str | None = None    # a DATE column
    cluster: tuple = ()


TABLES = [
    Table("ref_code_set", "The diagnosis code set in force, one row per code and version.", [
        Col("code_set", "STRING", description="Version, such as icd10cm-fy2027-lab"),
        Col("code", "STRING"), Col("description", "STRING"),
        Col("billable", "BOOL", description="False for header codes that need more characters"),
        Col("severity", "STRING", description="The lab's severity level: major, minor or none"),
        Col("family", "STRING", "NULLABLE", "The lab's diagnosis family, for principal diagnoses"),
    ], cluster=("code_set", "code")),

    Table("in_batches", "One row per snapshot batch: which stays, as of when, from where.", [
        Col("batch_id", "STRING"), Col("as_of", "TIMESTAMP", description="Chart state frozen at this time"),
        Col("taken_at", "TIMESTAMP"), Col("source", "STRING", description="System and server version read"),
        Col("discharge_from", "DATE"), Col("discharge_to", "DATE"),
        Col("n_encounters", "INT64"), Col("n_ready", "INT64"),
        Col("batch_sha256", "STRING", description="Hash over every encounter's snapshot hash"),
    ]),

    Table("in_encounters", "One row per stay in a batch, with the hash of its frozen chart.", [
        Col("batch_id", "STRING"), Col("encounter_id", "STRING"), Col("facility", "STRING"),
        Col("patient_ref", "STRING", description="A reference, never a name or record number"),
        Col("admit_at", "TIMESTAMP"), Col("discharge_at", "TIMESTAMP"),
        Col("payer_class", "STRING"), Col("discharge_disposition", "STRING"),
        Col("ready", "BOOL", description="True when a signed discharge summary existed at as_of"),
        Col("not_ready_reason", "STRING", "NULLABLE"),
        Col("n_documents", "INT64"), Col("n_passages", "INT64"),
        Col("snapshot_sha256", "STRING"),
    ], cluster=("batch_id", "encounter_id")),

    Table("in_passages", "The frozen chart: every paragraph of every signed document, as of the batch.", [
        Col("batch_id", "STRING"), Col("batch_date", "DATE"), Col("encounter_id", "STRING"),
        Col("passage_id", "STRING", description="Document ID and paragraph, such as E-10042-D5.p2"),
        Col("doc_id", "STRING"), Col("doc_type", "STRING"),
        Col("author_role", "STRING", description="physician, nurse, dietitian, lab, ..."),
        Col("signed_at", "TIMESTAMP"), Col("text", "STRING"),
    ], partition="batch_date", cluster=("encounter_id",)),

    Table("out_runs", "The run manifest: one row per agent run, written last.", [
        Col("run_id", "STRING"), Col("batch_id", "STRING"), Col("run_date", "DATE"),
        Col("started_at", "TIMESTAMP"), Col("finished_at", "TIMESTAMP"),
        Col("purpose", "STRING", description="production or replay"),
        Col("agent", "STRING"), Col("model", "STRING"), Col("prompt_version", "STRING"),
        Col("checks_version", "STRING"), Col("code_set", "STRING"),
        Col("n_in", "INT64"), Col("n_coded", "INT64"), Col("n_exceptions", "INT64"),
        Col("n_lines", "INT64"), Col("n_blocked", "INT64"),
        Col("input_sha256", "STRING"), Col("output_sha256", "STRING"),
    ]),

    Table("out_suggestions", "Every code the agent proposed, with the checks' verdict. One row per line.", [
        Col("run_id", "STRING"), Col("run_date", "DATE"), Col("encounter_id", "STRING"),
        Col("line_no", "INT64"), Col("code", "STRING"), Col("role", "STRING", description="principal or secondary"),
        Col("rationale", "STRING"), Col("confidence", "FLOAT64"),
        Col("status", "STRING", description="passed or blocked"),
        Col("failures", "STRING", "NULLABLE", "Comma-separated check failures when blocked"),
        Col("row_sha256", "STRING", description="Hash of this row and its evidence"),
    ], partition="run_date", cluster=("run_id", "encounter_id")),

    Table("out_evidence", "The passages each line cites. One row per line and passage.", [
        Col("run_id", "STRING"), Col("encounter_id", "STRING"), Col("line_no", "INT64"),
        Col("passage_id", "STRING"),
    ], cluster=("run_id", "encounter_id")),

    Table("out_tool_calls", "Every tool call the agent made, with a summary of the result.", [
        Col("run_id", "STRING"), Col("encounter_id", "STRING"), Col("seq", "INT64"),
        Col("tool", "STRING"), Col("arguments", "STRING"), Col("result", "STRING"),
    ], cluster=("run_id", "encounter_id")),

    Table("out_exceptions", "Stays the run did not code, and why.", [
        Col("run_id", "STRING"), Col("encounter_id", "STRING"), Col("reason", "STRING"),
        Col("detail", "STRING", "NULLABLE"),
    ]),

    Table("coder_actions", "What each coder did with each line: accept, reject, resequence or add.", [
        Col("action_id", "STRING"), Col("run_id", "STRING"), Col("encounter_id", "STRING"),
        Col("line_no", "INT64", "NULLABLE", "The agent's line; empty for a code the coder added"),
        Col("code", "STRING"), Col("role", "STRING", "NULLABLE"),
        Col("action", "STRING"), Col("reason_code", "STRING", "NULLABLE"),
        Col("evidence_passage_id", "STRING", "NULLABLE", "The passage the coder relied on for an added code"),
        Col("coder_ref", "STRING"), Col("acted_at", "TIMESTAMP"),
    ], cluster=("run_id", "encounter_id")),

    Table("billing_releases", "The final codes released to billing, one row per stay.", [
        Col("release_id", "STRING"), Col("run_id", "STRING"), Col("encounter_id", "STRING"),
        Col("principal", "STRING"), Col("codes", "STRING", description="Principal, then sorted secondaries, joined by |"),
        Col("codes_sha256", "STRING"), Col("group_id", "STRING"), Col("tier", "STRING"),
        Col("weight", "FLOAT64"), Col("released_at", "TIMESTAMP"), Col("released_by", "STRING"),
    ], cluster=("encounter_id",)),
]

BY_NAME = {t.name: t for t in TABLES}


def bigquery_ddl(dataset: str = "larkspur_coding") -> str:
    out = []
    for t in TABLES:
        cols = ",\n".join(f"  {c.name} {c.type}{' NOT NULL' if c.mode == 'REQUIRED' else ''}"
                          + (f" OPTIONS(description=\"{c.description}\")" if c.description else "")
                          for c in t.columns)
        extra = ""
        if t.partition:
            extra += f"\nPARTITION BY {t.partition}"
        if t.cluster:
            extra += f"\nCLUSTER BY {', '.join(t.cluster)}"
        out.append(f"CREATE TABLE IF NOT EXISTS {dataset}.{t.name} (\n{cols}\n){extra}\n"
                   f"OPTIONS(description=\"{t.description}\");\n")
    return "\n".join(out)
