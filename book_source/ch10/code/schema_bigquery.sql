CREATE TABLE IF NOT EXISTS larkspur_coding.ref_code_set (
  code_set STRING NOT NULL OPTIONS(description="Version, such as icd10cm-fy2027-lab"),
  code STRING NOT NULL,
  description STRING NOT NULL,
  billable BOOL NOT NULL OPTIONS(description="False for header codes that need more characters"),
  severity STRING NOT NULL OPTIONS(description="The lab's severity level: major, minor or none"),
  family STRING OPTIONS(description="The lab's diagnosis family, for principal diagnoses")
)
CLUSTER BY code_set, code
OPTIONS(description="The diagnosis code set in force, one row per code and version.");

CREATE TABLE IF NOT EXISTS larkspur_coding.in_batches (
  batch_id STRING NOT NULL,
  as_of TIMESTAMP NOT NULL OPTIONS(description="Chart state frozen at this time"),
  taken_at TIMESTAMP NOT NULL,
  source STRING NOT NULL OPTIONS(description="System and server version read"),
  discharge_from DATE NOT NULL,
  discharge_to DATE NOT NULL,
  n_encounters INT64 NOT NULL,
  n_ready INT64 NOT NULL,
  batch_sha256 STRING NOT NULL OPTIONS(description="Hash over every encounter's snapshot hash")
)
OPTIONS(description="One row per snapshot batch: which stays, as of when, from where.");

CREATE TABLE IF NOT EXISTS larkspur_coding.in_encounters (
  batch_id STRING NOT NULL,
  encounter_id STRING NOT NULL,
  facility STRING NOT NULL,
  patient_ref STRING NOT NULL OPTIONS(description="A reference, never a name or record number"),
  admit_at TIMESTAMP NOT NULL,
  discharge_at TIMESTAMP NOT NULL,
  payer_class STRING NOT NULL,
  discharge_disposition STRING NOT NULL,
  ready BOOL NOT NULL OPTIONS(description="True when a signed discharge summary existed at as_of"),
  not_ready_reason STRING,
  n_documents INT64 NOT NULL,
  n_passages INT64 NOT NULL,
  snapshot_sha256 STRING NOT NULL
)
CLUSTER BY batch_id, encounter_id
OPTIONS(description="One row per stay in a batch, with the hash of its frozen chart.");

CREATE TABLE IF NOT EXISTS larkspur_coding.in_passages (
  batch_id STRING NOT NULL,
  batch_date DATE NOT NULL,
  encounter_id STRING NOT NULL,
  passage_id STRING NOT NULL OPTIONS(description="Document ID and paragraph, such as E-10042-D5.p2"),
  doc_id STRING NOT NULL,
  doc_type STRING NOT NULL,
  author_role STRING NOT NULL OPTIONS(description="physician, nurse, dietitian, lab, ..."),
  signed_at TIMESTAMP NOT NULL,
  text STRING NOT NULL
)
PARTITION BY batch_date
CLUSTER BY encounter_id
OPTIONS(description="The frozen chart: every paragraph of every signed document, as of the batch.");

CREATE TABLE IF NOT EXISTS larkspur_coding.out_runs (
  run_id STRING NOT NULL,
  batch_id STRING NOT NULL,
  run_date DATE NOT NULL,
  started_at TIMESTAMP NOT NULL,
  finished_at TIMESTAMP NOT NULL,
  purpose STRING NOT NULL OPTIONS(description="production or replay"),
  agent STRING NOT NULL,
  model STRING NOT NULL,
  prompt_version STRING NOT NULL,
  checks_version STRING NOT NULL,
  code_set STRING NOT NULL,
  n_in INT64 NOT NULL,
  n_coded INT64 NOT NULL,
  n_exceptions INT64 NOT NULL,
  n_lines INT64 NOT NULL,
  n_blocked INT64 NOT NULL,
  input_sha256 STRING NOT NULL,
  output_sha256 STRING NOT NULL
)
OPTIONS(description="The run manifest: one row per agent run, written last.");

CREATE TABLE IF NOT EXISTS larkspur_coding.out_suggestions (
  run_id STRING NOT NULL,
  run_date DATE NOT NULL,
  encounter_id STRING NOT NULL,
  line_no INT64 NOT NULL,
  code STRING NOT NULL,
  role STRING NOT NULL OPTIONS(description="principal or secondary"),
  rationale STRING NOT NULL,
  confidence FLOAT64 NOT NULL,
  status STRING NOT NULL OPTIONS(description="passed or blocked"),
  failures STRING OPTIONS(description="Comma-separated check failures when blocked"),
  row_sha256 STRING NOT NULL OPTIONS(description="Hash of this row and its evidence")
)
PARTITION BY run_date
CLUSTER BY run_id, encounter_id
OPTIONS(description="Every code the agent proposed, with the checks' verdict. One row per line.");

CREATE TABLE IF NOT EXISTS larkspur_coding.out_evidence (
  run_id STRING NOT NULL,
  encounter_id STRING NOT NULL,
  line_no INT64 NOT NULL,
  passage_id STRING NOT NULL
)
CLUSTER BY run_id, encounter_id
OPTIONS(description="The passages each line cites. One row per line and passage.");

CREATE TABLE IF NOT EXISTS larkspur_coding.out_tool_calls (
  run_id STRING NOT NULL,
  encounter_id STRING NOT NULL,
  seq INT64 NOT NULL,
  tool STRING NOT NULL,
  arguments STRING NOT NULL,
  result STRING NOT NULL
)
CLUSTER BY run_id, encounter_id
OPTIONS(description="Every tool call the agent made, with a summary of the result.");

CREATE TABLE IF NOT EXISTS larkspur_coding.out_exceptions (
  run_id STRING NOT NULL,
  encounter_id STRING NOT NULL,
  reason STRING NOT NULL,
  detail STRING
)
OPTIONS(description="Stays the run did not code, and why.");

CREATE TABLE IF NOT EXISTS larkspur_coding.coder_actions (
  action_id STRING NOT NULL,
  run_id STRING NOT NULL,
  encounter_id STRING NOT NULL,
  line_no INT64 OPTIONS(description="The agent's line; empty for a code the coder added"),
  code STRING NOT NULL,
  role STRING,
  action STRING NOT NULL,
  reason_code STRING,
  evidence_passage_id STRING OPTIONS(description="The passage the coder relied on for an added code"),
  coder_ref STRING NOT NULL,
  acted_at TIMESTAMP NOT NULL
)
CLUSTER BY run_id, encounter_id
OPTIONS(description="What each coder did with each line: accept, reject, resequence or add.");

CREATE TABLE IF NOT EXISTS larkspur_coding.billing_releases (
  release_id STRING NOT NULL,
  run_id STRING NOT NULL,
  encounter_id STRING NOT NULL,
  principal STRING NOT NULL,
  codes STRING NOT NULL OPTIONS(description="Principal, then sorted secondaries, joined by |"),
  codes_sha256 STRING NOT NULL,
  group_id STRING NOT NULL,
  tier STRING NOT NULL,
  weight FLOAT64 NOT NULL,
  released_at TIMESTAMP NOT NULL,
  released_by STRING NOT NULL
)
CLUSTER BY encounter_id
OPTIONS(description="The final codes released to billing, one row per stay.");
