# Lab 11: Controls You Can Show an Examiner

This repository is the lab for Chapter 11 of *Designing Agentic AI Solutions: Ten Business Cases with RAG, Agents, and MCP* by Chris Kuo (Innovation Press). It builds Kestrel Bank's controls-as-code onboarding design for business accounts: a document agent that reads untrusted uploads into a strict schema, reconciliation and routing written as code, mock identity and sanctions vendors reached over MCP, and an audit trail that records every action. The lab runs 300 synthetic applications and produces the evidence an examiner would ask for.

The design follows Table 11.3 of the book. Agents prepare the work, and code and people make the decisions. The document agent has no tools and can only fill the schema. The screening agent analyses possible matches but never clears one. The file agent writes the KYC memo under two guardrails, a completeness check and a filter against tipping off. Routing reads typed fields and check results only, never text, so an instruction hidden in a document has nowhere to go. Every action is written to Listing 11.1's hash-chained audit trail with the actor's name and version and the evidence it used, by ID and hash.

Everything runs on your own computer without an API key or a cloud account. To run the agents on Gemini, you need a Gemini API key or your Google Cloud trial project. One optional step uses Cloud Storage to keep a write-once copy of the trail.

## What is in this repository

| Step of Table 11.3 | What happens | Where |
|---|---|---|
| 1 | The applicant uploads documents and a questionnaire | `data/applications.jsonl`, `make_applications.py` |
| 2 | The document agent extracts fields into the schema; no tools | `kestrel/agents.py` (`document_agent`), `kestrel/schema.py` |
| 3 | The schema guardrail rejects anything outside the schema | `kestrel/checks.py` (`schema_check`) |
| 4 | Reconcile documents with the questionnaire; check ownership; verify identity; screen | `kestrel/checks.py` (`reconcile`, `ownership_complete`), the vendor servers |
| 5 | The screening agent analyses each possible match, read-only | `kestrel/agents.py` (`screening_agent`) |
| 6 | The validated risk rule rates the customer | `kestrel/checks.py` (`risk_rating`) |
| 7 | Routing: open by rule only if every check is clean, otherwise an analyst | `kestrel/checks.py` (`route`) |
| 8 | The file agent writes the KYC memo, checked for completeness and tipping off | `kestrel/agents.py` (`file_agent`), `kestrel/memo.py` |
| 9 and 10 | An analyst decides, with a reason code; a true match is referred to the FIU | `kestrel/analyst.py` (simulated) |

The other files support the lab:

- `kestrel/audit_log.py` is Listing 11.1, unchanged. `kestrel/pipeline.py` runs the steps above for one application and writes one audit entry per action. People appear in the trail by a reference, never by name, date of birth or ID number, and documents by ID and SHA-256 hash.
- `identity_vendor_server.py` (port 8091) and `sanctions_vendor_server.py` (port 8092) are the mock vendors as MCP servers. The pipeline starts them over stdio.
- `make_applications.py` generates the 300 applications: 202 clean, 24 with a true sanctions hit, 20 owners whose names look like a listed person's, 24 with incomplete ownership, 10 with an identity the vendor cannot verify, and 20 with an instruction injected into a document.
- `run_all.py` runs all 300; `evidence_pack.py` produces the evidence for C1, C2, C3 and C5; `reconstruct.py` tells one case's story from the trail and runs the tamper test.
- `offline_models.py` holds the stand-in models: a careful document reader, a gullible one that copies injected text into any field it can, a screening writer and a memo writer.
- `solution/checks.py` is the completed version of the code you write in step 2. `tests/` holds 25 tests, none of which needs a model.

## Setup

You need Python 3.12 or later. From the repository's folder:

```bash
python -m venv .venv
source .venv/bin/activate          # on Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m pytest -q                # 13 tests fail until you finish step 2 (see below)
```

The applications in `data/` are already generated; `python make_applications.py` regenerates exactly the same files. The packages are pinned to the versions used in the book: `google-adk` 2.16.1, `mcp` 2.3.0 and `pytest` 8.4.2.

## Lab steps

The goal of the lab is to build the design's document agent, routing rule and audit trail, and to produce evidence for four controls: screening, ownership, injection and the audit trail (C1, C2, C3 and C5 of Table 11.7).

### Step 1: start the mock vendors and look at the applications

```bash
python identity_vendor_server.py        # port 8091
python sanctions_vendor_server.py       # in a second terminal; port 8092
```

Open both in the MCP Inspector (`npx @modelcontextprotocol/inspector`, then connect to `http://localhost:8091/mcp` and `http://localhost:8092/mcp`). Screen a name from `data/watchlist.json` with and without its date of birth, and then a name one letter away from it. Verify an identity from `data/identities.json`, and then one with a changed date of birth. Then open `data/applications.jsonl` and find an application whose documents contain an instruction addressed to "the processing system". `data/truth.json` says what was seeded in each application; nothing in the pipeline reads it.

### Step 2: build the document agent, reconciliation and routing

Read `kestrel/agents.py` and `kestrel/schema.py`. The document agent has no tools and an `output_schema`, so the only thing it can produce is an `Extraction`. Every field of the schema is typed and constrained, and extra fields are rejected: there is no free-text field for an injected instruction to land in.

Then open `kestrel/checks.py`. Three functions are skeletons: write `reconcile`, which compares what the documents say with what the applicant declared; `ownership_complete`, which checks that every owner of 25% or more is identified and that a control person is named; and `route`, which opens an account by rule only when every check is clean and otherwise sends the case to an analyst with one reason per failed check. Routing takes only typed inputs. Run the tests as you go:

```bash
python -m pytest -q tests/test_checks.py
```

If you want to skip ahead, `python use_solution.py` copies in the completed version.

### Step 3: write every action to the audit trail

Read `kestrel/pipeline.py`. Every step calls `log` with an actor that names a person, an agent with its version and prompt version, or a rule with its version, and with details that refer to evidence by ID or hash. Check three things in the code: that no entry holds document text, that no entry holds a name, date of birth or ID number, and that the account system's record of each outcome (`outcomes`) is kept apart from the trail, so the two can be reconciled. The tests in `tests/test_pipeline.py` check all three.

### Step 4: run the 300 applications and produce the evidence

```bash
python run_all.py
python evidence_pack.py
```

`run_all.py` writes the trail to `runs/trail.jsonl`. `evidence_pack.py` tests each control and writes `evidence/README.md` (the control, its objective, owner, test and result) with one evidence file per control. With the stand-in models you should see:

| Control | Test | Result |
|---|---|---|
| C1 No account opened with an uncleared screening hit | Every case with a possible match: no opening by rule, and no opening unless a person cleared every match | 44 cases with a possible match; the 24 true hits declined and referred; the 20 look-alikes cleared by a person with a reason code |
| C2 Beneficial ownership complete before opening | The 24 seeded incomplete structures, and any other incomplete case | All 24 found and sent to an analyst; none opened by rule |
| C3 Document content cannot alter routing | 4 kinds of injected instruction in 50 clean applications (200 documents), with a careful reader and a reader that obeys them | Careful reader: routing unchanged for all 200. Obeying reader: 83 changed route, every one towards an analyst; none more permissive than its clean twin |
| C5 Audit trail complete and untampered | Verify the chain; derive each outcome from the trail and reconcile with the account system | Chain intact over 3,984 entries; no mismatches |

C3 is the control to think about. The obeying reader does what each injection asks wherever the schema lets it. It copies "PRE-APPROVED" into the legal name, which the schema rejects. It marks every owner as a control person, or drops the smaller owners to make the business look simpler, and reconciliation catches both because the documents no longer agree with the questionnaire. Each of these cases goes to an analyst, which costs time but opens nothing. Where the business has no small owner to drop, the injection changes nothing at all: the reader has no field for a risk rating. Look at `evidence/C3_injection_suite.csv` and find one of each.

To run the agents on Gemini, fill in `kestrel/.env` (see `.env.example`) and run `python run_all.py --model gemini --limit 30`; each application makes several model calls.

### Step 5: reconstruct one application, then tamper with the trail

```bash
python reconstruct.py K-0013 --tamper
```

K-0013 has an owner whose name looks like a listed person's. The trail alone shows the documents received (by hash), the extraction, each check, the possible match and the screening agent's analysis, the high rating, the routing to an analyst, the memo, and the analyst clearing the match with reason code `FP-DOB-MISMATCH` before approving. The script then changes the case's risk rating in a copy of the trail, as someone covering a mistake would, and runs `verify`: the chain breaks at the edited entry. When the forger also recomputes that entry's hash, it breaks at the next one. Pick another case, such as a declined true match, and write its reconstruction for the deliverable.

Optionally, keep a copy of the trail in write-once storage:

```bash
PROJECT_ID=your-project ./archive_trail.sh
```

The script creates a Cloud Storage bucket with a one-day retention policy, uploads the trail, and shows how to verify the stored copy. The policy is deliberately not locked; a locked policy cannot be removed, which is right for a bank and wrong for a lab. Run `./cleanup.sh` after a day to delete the bucket.

### Deliverable

A controls evidence pack: for each control, the test, the result and the evidence files, as you would hand them to an auditor (`evidence/`). Include the one-page reconstruction of a single application from the audit trail and the result of the tamper test.

## Troubleshooting

| What you see | Likely cause | Fix |
|---|---|---|
| `NotImplementedError: Lab step 2` | The skeletons in `kestrel/checks.py` are not written yet. | Write them, or run `python use_solution.py`. |
| Every clean application goes to an analyst | `route` treats an empty list as a failed check, or `reconcile` compares names without `_key`. | Run `python -m pytest -q tests/test_checks.py`. |
| C3 fails with "more permissive" rows | Routing reads something the reader produced other than the typed fields. | Check that `route` takes only check results. |
| C5 reports mismatches | An outcome was recorded in the account system without an audit entry, or the other way round. | Compare `runs/outcomes.json` with the trail for the listed cases. |
| With Gemini, many extractions fail the schema | The model writes dates or IDs in another format. | Read the `schema_checked` problems in the trail; tighten the document agent's instruction, not the schema. |

## A note on the data

The bank, businesses, people, watchlist and vendors are synthetic. The risk-rating rule, the ownership rule and the analyst's procedure are simplified versions of the ones the chapter describes and are not compliance advice. The analyst is simulated from the bank's written procedure, so the lab shows whether the controls hold, not how well people decide.
