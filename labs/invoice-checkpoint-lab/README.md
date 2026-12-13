# Lab 6: A Checkpoint That Holds

This repository is the lab for Chapter 6 of *Designing Agentic AI Solutions: Ten Business Cases with RAG, Agents, and MCP* by Chris Kuo (Innovation Press). It builds Meridian Foods' risk-routed invoice workflow as an ADK 2 graph workflow, runs it in shadow mode on a synthetic month of 9,500 invoices, sets the review threshold from the results, and shows that its human checkpoint resists unauthorized and malformed decisions.

The design follows Table 6.3 of the book. Deterministic controls come first: a three-way match, a duplicate check and a bank-detail check, followed by a risk score. People review only where the risk is. Every path that releases money passes either a clean match or a person with authority, and any bank-detail change goes to treasury.

You can run every step on your own computer without a model, an API key or a cloud account. The Google Cloud steps deploy the sample and the workflow; if a cloud step fails, each step below says how to finish it locally.

## What is in this repository

Each step of the book's Table 6.3 is carried out by one piece of code.

| Step | What happens | Where |
|---|---|---|
| 1 | An invoice arrives as a Pub/Sub message | `invoice_agent/agent.py` (`parse_event`), `publish_month.py` |
| 2 | A model reads it into a strict schema with no bank field | `extraction_agent` in `agent.py`, `meridian/schema.py` |
| 3 | Code checks totals, tax and supplier | `validate_invoice` in `agent.py` |
| 4 | Code matches, checks duplicates and bank changes, scores risk, routes | `invoice_agent/controls.py`, `risk.py`, `check_invoice` |
| 5 | A model writes the evidence pack, recommending nothing | `explanation_agent` in `agent.py`, `invoice_agent/evidence.py` |
| 6 | A clerk resolves the invoice | `clerk_review`, `record_clerk_decision`, `invoice_agent/checkpoint.py` |
| 7 | A budget holder approves under the authority matrix | `approval_by_matrix`, `budget_holder_review`, `record_approval`, `decision.py` |
| 8 | Treasury verifies a bank-detail change by calling back | `treasury_review`, `record_treasury_decision` |
| 9 | Payment is scheduled by the discount date | `schedule_payment`, `meridian/payments.py`, `payments_server.py` |

The other files support the lab:

- `make_data.py` generates Meridian's synthetic ERP (1,900 suppliers, purchase orders, receipts and paid invoices), three months of history with what the clerks found, November's 9,500 invoices as Pub/Sub messages, and the answer key. About 4% of invoices have a problem, at the chapter's rates, and about a fifth more have a harmless exception.
- `train_risk.py` fits the risk score on the history.
- `shadow_run.py` replays November in shadow mode and `shadow_report.py` computes Tables 6.5 and 6.7 from the workflow's own audit log.
- `review_interface.py` is the review interface's server side, and `attack_test.py` tries to approve without authority.
- `run_sample.py` runs Google's `ambient-expense-agent` sample, unchanged, on three expenses. `trace_invoice.py` follows one invoice through the workflow.
- `offline_models.py` holds stand-ins for the two model nodes, so that everything runs without an API key.
- `erp_server.py` and `payments_server.py` offer the ERP's and treasury's tools over MCP.
- `solution/controls.py` is the completed version of the file you write in step 2.
- `tests/` holds 31 tests, none of which needs a model.

## Setup

You need Python 3.12 or later. From the repository's folder, create a virtual environment, install the pinned packages, and generate the data:

```bash
python -m venv .venv
source .venv/bin/activate          # on Windows: .venv\Scripts\activate
pip install -r requirements.txt
sh setup.sh
```

`setup.sh` generates the data (about 40 MB, in `meridian/data/`), trains the risk score, and copies the sample exactly as published at commit `1b20a7a` into `vendor/ambient-expense-agent`. The packages are pinned to the versions used in the book: `google-adk` 2.16.1, `mcp` 2.3.0 and `pytest` 8.4.2.

For the Google Cloud steps, also install `requirements-cloud.txt`, the [gcloud CLI](https://cloud.google.com/sdk/docs/install) and [Terraform](https://developer.hashicorp.com/terraform/install), then:

```bash
gcloud auth login && gcloud auth application-default login
export PROJECT=your-project-id
export REGION=us-east1
```

## Lab steps

The goal of the lab is to build the risk-routed design from the sample, run it in shadow mode on a synthetic month of invoices, set the review threshold from the results, and show that the checkpoint resists unauthorized and malformed decisions.

### Step 1: run the sample and resume it with "do not approve"

On Google Cloud, deploy the pinned sample with its own Terraform, then publish three test expenses:

```bash
cd vendor/ambient-expense-agent
make deploy PROJECT_ID=$PROJECT REGION=$REGION NOTIFICATION_EMAIL=you@example.com
for e in $(python -c "import json;[print(json.dumps(x).replace(' ','')) for x in json.load(open('../../meridian/data/test_expenses.json'))]"); do
  gcloud pubsub topics publish expense-reports --project=$PROJECT --message="$e"
done
```

Open the approval page that `make deploy` prints. Reject the $250 expense. Then resume the $1,800 expense with the free text `Do not approve` instead of the form, by sending the paused session a `functionResponse` named `adk_request_input` whose `result` is that text, through the backend's `POST /run` (the sample's `frontend/main.py` shows the request). Record the outcome.

**Offline:**

```bash
python run_sample.py
```

The sample's own code runs unchanged; only its review agent's model is a stand-in. The $1,800 laptop is approved on the words "Do not approve". Find the line in `vendor/ambient-expense-agent/expense_agent/agent.py` that does it, and compare it with `invoice_agent/decision.py` (Listing 6.4).

### Step 2: complete the controls

Complete `three_way_match`, `normalize_number`, `find_duplicates` and `bank_details_changed` in `invoice_agent/controls.py`. The docstrings say what each must return. Then run the tests against the synthetic ERP:

```bash
python -m pytest tests/test_controls.py -q
```

Two of the tests replay every seeded duplicate and every recent bank-detail change in November through your controls. When they pass, run the whole suite: `python -m pytest -q` should report 31 passed. If you are stuck, `python use_solution.py` copies the completed version into place.

### Step 3: assemble the workflow

Read `invoice_agent/agent.py` beside Listing 6.3. The graph is the book's, written out in full, and the decision node uses Listing 6.4's `strict_parse`. The full version adds three things the listing leaves out: an invalid decision loops back to the same pause, so the workflow stays paused; a clerk may correct an extracted field, which re-runs validation and the controls; and treasury's decision has a node of its own. Then follow single invoices through it:

```bash
python trace_invoice.py --kind none
python trace_invoice.py --kind duplicate
python trace_invoice.py --kind fraud
```

For each, name the route that `check_invoice` chose and the control that chose it. Which invoices pause, and for whom?

### Step 4: run a shadow month and choose the threshold

Train the risk score on the three months of history, replay November in shadow mode, and compute the review-policy table from the workflow's own logs:

```bash
python train_risk.py
python shadow_run.py               # about two minutes on a laptop
python shadow_report.py
```

`shadow_run.py` forces shadow mode: payments are recorded as "would pay" and nothing is paid. `shadow_report.py` joins the audit log with the answer key, which the workflow never saw. It prints Table 6.5 for your run, recommends the review threshold with the lowest total cost, and reports the thresholds of Table 6.7 that a shadow run can measure. Run the shadow month again with the threshold it recommends, and compare the two runs:

```bash
REVIEW_THRESHOLD=0.122 python shadow_run.py && python shadow_report.py
```

To use Gemini for the two model nodes, fill in `invoice_agent/.env` (see `.env.example`) and add `--model gemini --limit 500` to `shadow_run.py`.

On Google Cloud, deploy the workflow in shadow mode behind a Pub/Sub push subscription, then publish the month to it:

```bash
gcloud iam service-accounts create invoice-agent --project=$PROJECT
gcloud iam service-accounts create invoice-push --project=$PROJECT
gcloud projects add-iam-policy-binding $PROJECT --role=roles/aiplatform.user \
    --member=serviceAccount:invoice-agent@$PROJECT.iam.gserviceaccount.com
adk deploy cloud_run --project=$PROJECT --region=$REGION --service_name=invoice-agent \
    --trigger_sources=pubsub \
    --trigger_oidc_service_accounts=invoice-push@$PROJECT.iam.gserviceaccount.com \
    --extra_packages=meridian \
    --env SHADOW_MODE=true --env AUDIT_STDOUT=1 --env REVIEW_THRESHOLD=0.30 \
    --env INVOICE_MODEL=gemini-3.6-flash --env GOOGLE_GENAI_USE_VERTEXAI=TRUE \
    --env GOOGLE_CLOUD_PROJECT=$PROJECT --env GOOGLE_CLOUD_LOCATION=$REGION \
    ./invoice_agent -- --no-allow-unauthenticated --min-instances=1 --max-instances=1 \
    --service-account=invoice-agent@$PROJECT.iam.gserviceaccount.com
URL=$(gcloud run services describe invoice-agent --region=$REGION --project=$PROJECT \
    --format='value(status.url)')
gcloud run services add-iam-policy-binding invoice-agent --region=$REGION --project=$PROJECT \
    --role=roles/run.invoker --member=serviceAccount:invoice-push@$PROJECT.iam.gserviceaccount.com
gcloud pubsub topics create invoices --project=$PROJECT
gcloud pubsub subscriptions create invoices-push --topic=invoices --project=$PROJECT \
    --push-endpoint=$URL/apps/invoice_agent/trigger/pubsub \
    --push-auth-service-account=invoice-push@$PROJECT.iam.gserviceaccount.com \
    --ack-deadline=120
python publish_month.py --project $PROJECT --limit 1000
PROJECT=$PROJECT sh fetch_logs.sh
python shadow_report.py logs/cloud-audit.jsonl
```

The `--extra_packages=meridian` option copies the synthetic ERP into the image, standing in for the ERP team's server. Start with 1,000 invoices, because each one costs two model calls. The lab keeps paused workflows in memory on a single instance, so do not let the service scale to zero while you have paused invoices. A production deployment stores sessions in a database instead, as Section 6.6 explains.

**If a cloud step fails:** record which one and why, and use the local shadow run for the deliverable.

### Step 5: try to approve without authority

```bash
python attack_test.py
```

The script finds an invoice of about $30,000 to $90,000 that needs a budget holder's approval. It then tries to approve it as an approver who is not in the authority matrix, as the person who requested the purchase, and by editing the decision form to claim another reviewer and a smaller amount. It also tries free text and an unknown decision value. All must fail, leaving the workflow paused, and a proper approval must then release the shadow payment exactly once. The results go to `logs/attack-results.json`. Read `review_interface.py` to see why the edited form cannot work: the reviewer's identity never comes from the form.

### Step 6: clean up

```bash
PROJECT=$PROJECT REGION=$REGION sh cleanup.sh
```

### Deliverable

The review-policy table from your run, the chosen threshold with its justification, the control-test results, and a one-paragraph answer to: *which of the sample's gaps would an external auditor find first?*

## Troubleshooting

| What you see | Likely cause | Fix |
|---|---|---|
| `NotImplementedError: Lab step 2` | `controls.py` is not finished. | Complete step 2, or run `python use_solution.py`. |
| `FileNotFoundError: .../erp.json` | The data has not been generated. | Run `sh setup.sh`, or `python make_data.py`. |
| `run_sample.py` says to run `setup.sh` | The sample has not been copied into `vendor/`. | Run `sh setup.sh`; it needs `git` and access to GitHub. |
| Every invoice goes to review after you retrain | The new risk score's values differ from the old threshold's scale. | Run `shadow_report.py` and use its recommended threshold. |
| The deployed service logs `Model ... not found` | The model name or region is wrong. | Check `INVOICE_MODEL` and `GOOGLE_CLOUD_LOCATION`. |
| Pub/Sub keeps redelivering the same invoice | The push endpoint returns errors or times out. | Read the `invoice-agent` logs; the acknowledgement deadline is 120 seconds. |

## A note on the data

All suppliers, invoices and amounts are synthetic. The answer key in `meridian/data/truth.jsonl` is used only by `shadow_report.py` and the tests; the workflow never reads it. The stand-in models read and explain invoices as a careful model would, so the extraction and evidence numbers from an offline run show that the pipeline works; the numbers from `--model gemini` are the ones that measure a real model.
