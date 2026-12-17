# Lab 10: Tables an Auditor Can Query

This repository is the lab for Chapter 10 of *Designing Agentic AI Solutions: Ten Business Cases with RAG, Agents, and MCP* by Chris Kuo (Innovation Press). It builds Larkspur Health's coding design for inpatient stays: a coding agent proposes diagnosis codes, code checks every line, a certified coder decides, and the final codes go to billing. Every step reads from or writes to tables in BigQuery, so any claim can be reconstructed, every run can be reconciled, and an auditor's question becomes a query.

The design follows Table 10.3 of the book. Its idea is simple to say: **the agent reads only an input table and writes only through an output table.** Code freezes each chart as it stood when coding began (`in_passages`), with a hash. The agent cites passages from that snapshot by ID. Its proposals, the checks' verdicts, every tool call and every exception are written once per run, with a manifest written last (`out_runs`). Coders' decisions and billing releases are appended, never updated. Seven controls test the whole chain with SQL and hashes.

Everything runs on your own computer without an API key or a cloud account, against a local DuckDB file that runs the same BigQuery SQL. Set two environment variables and the same scripts build the tables in BigQuery, in your Google Cloud trial project.

## What is in this repository

| Step of Table 10.3 | What happens | Where |
|---|---|---|
| 1 | The chart is frozen as of the start of coding, through the EHR's MCP server | `snapshot.py`, `ehr_server.py`, `larkspur/pipeline.py` (`take_snapshot`) |
| 2 | The agent proposes codes from the snapshot, looking codes up through the code-set MCP server | `larkspur/agent.py`, `prompts/`, `code_set_server.py` |
| 3 | Code checks every line and the proposal as a whole | `larkspur/checks.py` (you write it), `larkspur/proposal.py` |
| 4 | Code writes the output tables, then the manifest | `larkspur/pipeline.py` (`run_coding`), `run_coding.py` |
| 5 | A coder accepts, resequences, rejects or adds, citing the chart | `larkspur/coder.py` (simulated), `review.py` |
| 6 | The final codes go to billing | `review.py`, `billing_releases` |
| 7 | Controls C1 to C7 run on every production run | `sql/c*.sql`, `larkspur/verify.py`, `audit_pack.py` |

The other files support the lab:

- `make_charts.py` generates Larkspur's synthetic week: 300 inpatient stays discharged from 9 to 15 November 2026 at three hospitals, 1,540 signed chart documents and an answer key. Sixteen documents are signed after coding begins: twelve physician addenda and four late discharge summaries. The data is already in `data/`; the script regenerates exactly the same files.
- `larkspur/schema.py` defines the eleven tables once; `sql/schema_bigquery.sql` is the BigQuery DDL it generates.
- `larkspur/warehouse.py` runs the lab's SQL in BigQuery, or in DuckDB after translating it with `sqlglot`. Every query in `sql/` is written in BigQuery's GoogleSQL.
- `larkspur/hashing.py` computes the snapshot, row, batch and output hashes; `larkspur/grouper.py` is the lab's small payment grouper.
- `reconstruct.py`, `replay.py`, `recall.py` and `tamper_test.py` are the auditor's tools of steps 7 to 10.
- `offline_model.py` holds a stand-in for the agent's model, with one behavior for each prompt version (see "A note on the stand-in" below).
- `solution/checks.py` is the completed version of the file you write in step 2. `tests/` holds 38 tests, none of which needs a model or a cloud account; one file drives the BigQuery code path through a fake client.

## Setup

You need Python 3.12 or later. From the repository's folder:

```bash
python -m venv .venv
source .venv/bin/activate          # on Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m pytest -q                # 32 tests fail until you finish step 2 (see below)
```

The packages are pinned to the versions used in the book: `google-adk` 2.16.1, `mcp` 2.3.0, `google-cloud-bigquery` 3.47.2, `duckdb` 2.0.1, `sqlglot` 30.41.0 and `pytest` 8.4.2.

### Local or BigQuery

By default the tables live in `runs/warehouse.duckdb`. To build them in BigQuery instead, sign in once and set two variables in every terminal you use:

```bash
gcloud auth application-default login
export LARKSPUR_WAREHOUSE=bigquery
export GOOGLE_CLOUD_PROJECT=your-trial-project-id
# optional: export BQ_DATASET=larkspur_coding  BQ_LOCATION=US
```

Every write is a load job, which is free; the whole lab queries well under 1 GB. Use a project with billing enabled, such as your trial project: the BigQuery sandbox runs every step except the tamper test in step 10, which needs an `UPDATE` statement, and the sandbox does not allow DML. The data is synthetic. Never load real patient data into a lab project.

## Lab steps

The goal of the lab is to build the design's input and output tables, run the agent between them, and produce the evidence an auditor would ask for: seven controls, one reconstruction, a release decision, a recall and a tamper test.

### Step 1: create the tables

```bash
python setup_warehouse.py
python setup_warehouse.py --print-ddl | less     # the BigQuery DDL
```

Read `sql/schema_bigquery.sql`. The tables come in four groups: reference (`ref_code_set`), input (`in_batches`, `in_encounters`, `in_passages`), output (`out_runs`, `out_suggestions`, `out_evidence`, `out_tool_calls`, `out_exceptions`) and people (`coder_actions`, `billing_releases`). Find the grain of each table, the line that says what one row is, and the column that ties it to the run or the batch. In BigQuery, open the dataset in the console and look at the partitioning and clustering of `in_passages` and `out_suggestions`.

### Step 2: write the checks

Open `larkspur/checks.py`. Two functions are skeletons. `check_line` returns the failures for one proposed code: unknown, not billable, no evidence, a passage from another stay, a passage not in this stay's snapshot, or no passage written by a provider. `check_proposal` returns the failures for the proposal as a whole: no principal, more than one, or a duplicate code. Run the tests as you go:

```bash
python -m pytest -q tests/test_checks.py
```

If you want to skip ahead, `python use_solution.py` copies in the completed version.

### Step 3: freeze the week's charts

```bash
python snapshot.py
```

The script starts the EHR's MCP server, lists the stays discharged from 9 to 15 November, reads each chart as of 06:00 on 16 November and writes the input tables. You should see 300 stays, 296 ready to code and 3,527 passages. Four stays have no signed discharge summary yet; they are in the batch, marked not ready. Run the script again and it refuses: a batch is never overwritten.

### Step 4: run the agent

```bash
python run_coding.py
```

For each ready stay, code reads the snapshot from `in_passages`, gives it to the agent, checks the reply and keeps every line, passed or blocked. With the stand-in model you should see 296 stays coded and 4 exceptions (not ready), 1,036 lines, and 49 lines blocked: 26 `NOT_BILLABLE` (the header code N18.3 for "CKD stage 3"), 18 `NON_PROVIDER_SOURCE` (severe malnutrition from a dietitian's note alone) and 5 `OTHER_ENCOUNTER` (a passage ID from the neighboring stay). The run ID is saved in `runs/last_production_run.txt`.

Query the output yourself. Locally, `duckdb runs/warehouse.duckdb` opens the file (install the DuckDB command line, or use Python); in BigQuery, use the console. Try `SELECT tool, arguments, result FROM out_tool_calls LIMIT 10`.

To run the agent on Gemini, fill in `larkspur/.env` (see `.env.example`) and run `python run_coding.py --model gemini --limit 20`. A run with `--limit` codes only part of the batch, so control C1 will list the stays it skipped. That is C1 working.

### Step 5: the coders review and release

```bash
python review.py
```

The simulated coders record one action per line and add what is missing, each added code citing a passage. You should see 296 stays released, with 981 lines accepted, 52 rejected (49 of them blocked by the checks), 3 resequenced and 31 codes added: 26 corrections of N18.3 to N18.30 and 5 blocked lines that were right except for the citation. That is 9.6 coder minutes per stay against 28 from scratch, on the lab's assumptions in `larkspur/coder.py`.

### Step 6: test the controls

```bash
python audit_pack.py
```

`evidence/README.md` lists each control with its objective, owner, test and result, and each control's rows are in a CSV beside it. All seven should pass. Then read the run's figures at the bottom. The external audit, with the answer key as the auditor, finds 3 stays overpaid by $4,550 in all. Every control passed, and yet three claims are wrong. Find out why in step 9.

| Control | Test |
|---|---|
| C1 Every stay comes out once, coded or excepted | `sql/c1_reconcile.sql` |
| C2 Every cited passage exists in that stay's snapshot | `sql/c2_grounding.sql` |
| C3 Every passed code is documented by a provider | `sql/c3_provider_source.sql` |
| C4 Every passed code is billable in the code set in force | `sql/c4_valid_codes.sql` |
| C5 Input and output unchanged since the run | `larkspur/verify.py` (`verify_run`) |
| C6 Coders act only on real lines; added codes cite the chart | `sql/c6_coder_actions.sql` |
| C7 Billing received exactly what the record says | `larkspur/verify.py` (`verify_releases`) |

C2 to C4 repeat in SQL what `checks.py` did in Python. Why test the same thing twice? Because the checks are code that will change, and the controls test the tables, whatever wrote them. `tests/test_pipeline.py` shows the controls catching lines that a broken check let through.

### Step 7: reconstruct one stay

```bash
python reconstruct.py E-10193
```

The script answers "why was this claim coded this way?" from the tables alone, in the six parts of the book's audit-trail evidence: who it was for, what was read (with the snapshot's hash recomputed now), which model, prompt and code set, every tool call, every decision a person made, and what went to billing. E-10193 is a stay where the agent coded sepsis as principal from the admission note, and the coder accepted it. The discharge summary, a few lines further down the same snapshot, says sepsis was ruled out.

### Step 8: replay a candidate prompt and decide

```bash
python replay.py                 # prompt v2 on the same frozen batch
python replay.py --prompt v1     # the production prompt again
```

Prompt v2 asks the agent to "capture the full severity of illness". The replay runs it on exactly the input the production run read, so every difference is the prompt's. You should see v2 drop sepsis in the 6 stays where it was ruled out, and add acute respiratory failure (J96.01) in 30 stays where a physician wrote "mild respiratory distress, on 2 L nasal cannula". Each of those 30 lines cites a physician's passage, so every control passes. Precision against the answer key falls from 99.4% to 97.0%, and the expected case-mix index rises 2.6%, about $57,000 on one week's stays. The release rule, written before the replay, says do not release. Replaying v1 shows no differences at all: same input, same versions, same output.

### Step 9: recall, and charts that changed

```bash
python recall.py
```

First, a recall. Compliance learns that prompt v1 sometimes codes sepsis that a physician ruled out. Because the frozen charts are in `in_passages`, one query (`sql/recall_ruled_out_sepsis.sql`) finds the released stays: E-10063, E-10193 and E-10261, about $4,550 to refund, the three that the audit in step 6 found. Second, the script reads every chart again as of 23 November and compares its hash with the snapshot's. Sixteen charts changed: 12 coded stays got a physician addendum after coding (rebill review), and 4 got their discharge summary (now ready to code).

### Step 10: tamper with a row and catch it

```bash
python tamper_test.py
```

On a copy of `out_suggestions`, the script changes one hyperlipidemia line to acute respiratory failure, a code that pays more. `verify_run` finds the row by its own hash. Then the script recomputes the row's hash, as a careful forger would, and the run's output hash in the manifest still catches it. In BigQuery the script also reads the row as it was before the edit with time travel. What would catch a forger who also rewrites the manifest? Chapter 11's hash-chained audit trail, or a copy of each manifest in storage with a retention lock.

Run `./cleanup.sh` when you are done to delete the tables (the local file, or the BigQuery dataset).

### Deliverable

A tables-and-controls evidence pack for one production run (`evidence/`): the controls table with results; the one-page reconstruction of one stay; the replay report with its release decision; the recall and changed-charts lists; and the tamper-test output. Add a one-paragraph answer to: *every control passed in step 6, so how did three overpaid claims get through, and which table made them findable?*

## Troubleshooting

| What you see | Likely cause | Fix |
|---|---|---|
| `NotImplementedError: Lab step 2` | The skeletons in `larkspur/checks.py` are not written yet. | Write them, or run `python use_solution.py`. |
| Many more blocked lines than 49 | `check_line` tests the evidence before the code, or marks a line `NON_PROVIDER_SOURCE` when it has no grounded passage at all. | Run `python -m pytest -q tests/test_checks.py`. |
| `Batch B-2026-46 already exists` | Snapshots are never overwritten. | Use `--batch` with a new ID, or start again with `python setup_warehouse.py --replace`. |
| C1 lists `NO_OUTPUT` stays | The run used `--limit`, or stopped part-way. | Run the whole batch; a run without a manifest row is not reviewed. |
| `403 ... bigquery.jobs.create` or `Access Denied` | Application default credentials are missing or for another project. | Run `gcloud auth application-default login` and check `GOOGLE_CLOUD_PROJECT`. |
| `DML ... not supported` in step 10 | The project is in the BigQuery sandbox. | Use a project with billing enabled, such as your trial project. |
| With Gemini, many `UNPARSEABLE` exceptions | The model wrapped its JSON in prose. | Read `out_exceptions.detail`; tighten the prompt's last paragraph, not the parser. |

## A note on the stand-in

The stand-in reads the snapshot as a fairly good junior coder would and takes the first `search_codes` match. Both prompt versions make three kinds of mistake: they code N18.3 for "CKD stage 3", code malnutrition from a dietitian's note alone, and in about one stay in fifty cite a neighboring stay's passage. Prompt v1 also codes sepsis that was ruled out in 6 of the 15 stays where it was suspected on admission. Prompt v2 fixes that, but codes respiratory failure from "respiratory distress", and hyponatremia from a flagged lab value. The mistakes are chosen by a hash of the encounter ID, so the numbers above are the same on every machine. With Gemini, the numbers will be the model's own.

## A note on the data

The hospital, patients, physicians and charts are synthetic. The codes and their descriptions are real ICD-10-CM codes, but the lab's code set is a 27-code extract, and its severity levels, families, weights and $6,500 base rate are invented. They are not CMS's CC/MCC lists, MS-DRGs or payment rates, and nothing here is coding or compliance advice. The coders are simulated from the answer key, so the lab shows whether the tables and controls hold, not how well people code.
