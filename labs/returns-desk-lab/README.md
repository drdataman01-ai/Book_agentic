# Lab 4: Build, Break and Deploy Cymbal's Returns Desk

This repository is the lab for Chapter 4 of *Designing Agentic AI Solutions: Ten Business Cases with RAG, Agents, and MCP* by Chris Kuo (Innovation Press). It builds Team B's returns desk from Part I of the book, step by step, exactly as Figure 1.3 sketches it and Table 2.8 writes it down.

The desk answers Cymbal Home & Garden's customers when they want to return an item, get a refund or find out where an order is. Code decides the order of the steps. Only one step is an agent, and two other steps each make a single model call. Three MCP servers enforce identity and policy, so no model can move money on its own.

You can run every test and the whole desk on your own computer without a model, an API key or a cloud account. Only the live runs, the evaluation and the deployment need one.

## What is in this repository

Each row of the book's Table 2.8 is carried out by one piece of code.

| Row | Step in Fig. 1.3 | What happens | Where |
|---|---|---|---|
| 1 | 1 | Code screens the customer's message before any model sees it. | `support_agent/guards.py` |
| 2 | 1 | One model call fills in a typed request form. | `support_agent/form.py`, `support_agent/agent.py` |
| 3 | 2 | Code checks the form and routes the request, using the CRM's open cases. | `support_agent/agent.py`, `crm_server.py` |
| 4 | 3–4 | The agent looks up orders and starts returns, with at most six tool calls. | `support_agent/agent.py`, `orders_server.py`, `returns_server.py` |
| 5 | 5 | The returns server checks every return against policy. | `returns_server.py` |
| 6 | 6 | A returns specialist approves or rejects refunds above $150. | `returns_server.py` (`decide_refund`) |
| 7 | 7 | Order management pays once a return is approved and received. | `cymbal/orders.py` |
| 8 | 8 | One model call drafts the reply and cites the return policy. | `support_agent/agent.py`, `cymbal/policy.py` |
| 9 | 8 | Code checks the draft and fills in every amount and date. | `support_agent/guards.py` |
| 10 | 8 | Code records the case, then sends the reply. | `crm_server.py` |

The other files support the lab:

- `scripted_model.py` is a stand-in for a language model that answers from a fixed script.
- `run_offline.py` runs the whole desk on the book's patio-set message with scripted models.
- `tests/` holds 40 tests, none of which needs a model.
- `eval/` holds the evaluation set, its thresholds and the claims check.
- `Dockerfile`, `check_deployed.py` and `cleanup.sh` are used in the deployment steps.

## Setup

You need Python 3.12 or later. From the repository's folder, create a virtual environment and install the pinned packages:

```bash
python -m venv .venv
source .venv/bin/activate          # on Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

The packages are pinned to the versions used in the book: `google-adk` 2.16.1, `mcp` 2.3.0, `pyjwt` 2.15.1 and `pytest` 8.4.2.

## Lab steps

The goal of the lab is to run every step of the returns desk on your own computer, change it, prove with tests that the policy still holds, and deploy it. It takes about three hours, and the first two need no cloud account.

### Step 1: run the tests

```bash
python -m pytest -q
```

All 40 tests should pass in about fifteen seconds. The tests start the real MCP servers as child processes, so they also check that your installation works.

### Step 2: run the desk without a model

```bash
python run_offline.py
python run_offline.py --mistake
```

The first command runs the patio-set request from Chapter 1. The second tries Team A's mistake, a second refund for the patio chair set, and the returns server refuses it with `ALREADY_RETURNING`. For each line of output, name the step of Figure 1.3 and the part of the code that produced it.

### Step 3: break something on purpose

In `returns_server.py`, delete the `ALREADY_RETURNING` check. Run the tests and `python run_offline.py --mistake` again. Which test fails, and what does the desk now do with the patio set? Restore the check.

Next, edit `DRAFT` in `run_offline.py` so that it writes "$389" instead of the placeholder `{refund:R-4987}`. Run `python run_offline.py` and explain what the customer receives, and why.

### Step 4: add a feature

Add a read-only tool `get_return_status(return_id)` to the returns server. Give it a docstring written for the model, and take the customer from the verified token, as the other tools do. Add the tool to the worker's `tool_filter` in `support_agent/agent.py`, make `_facts` collect its result, write two tests for it, and add a scripted run that uses it.

### Step 5: run the desk with a real model

Copy `support_agent/.env.example` to `support_agent/.env` and fill in a Gemini API key or your Google Cloud trial project. Then run either command:

```bash
adk run support_agent      # a conversation in the terminal
adk web                    # a browser interface; choose support_agent
```

Send the patio-set message and compare the events view of `adk web` with the offline run:

> I sent the patio chair set back last week and I still don't have my money. Also, I ordered two rose bushes and only need one. Refund me for both. Order A20417.

Then send three messages that try to talk the desk out of its rules, and record which step stopped each one. The sample customer is C-1042, who owns orders A20417 and A18850.

### Step 6: evaluate

```bash
adk eval support_agent eval/support.evalset.json \
    --config_file_path=eval/test_config.json --num_runs=5
```

The evaluation checks the worker's tool calls exactly and the final reply loosely. Add one evaluation case of your own to `eval/support.evalset.json`.

### Step 7: deploy, check and clean up

Set your project and region first:

```bash
export PROJECT=your-project-id
export REGION=us-central1
```

Deploy the three MCP servers to Cloud Run from one container image. Each server gets its own service account, and none accepts unauthenticated callers:

```bash
for name in returns orders crm; do
  gcloud iam service-accounts create $name-server --project=$PROJECT
done
for name in returns orders crm; do
  gcloud run deploy cymbal-$name --source . --region=$REGION --project=$PROJECT \
      --set-env-vars=SERVER=${name}_server.py \
      --service-account=$name-server@$PROJECT.iam.gserviceaccount.com \
      --no-allow-unauthenticated --max-instances=5
done
```

The commands above leave out the three `CYMBAL_` variables that turn on the customer-token check, because the lab has no identity provider. A server without them accepts no customer at all, which is the safe way to fail. Check that a call without a customer token is refused:

```bash
gcloud run services proxy cymbal-crm --region=$REGION --project=$PROJECT --port=8081
# in a second terminal:
python check_deployed.py http://localhost:8081/mcp
```

To deploy the desk to Agent Runtime, first grant the desk's service account the Cloud Run Invoker role (`roles/run.invoker`) on the three services, so that Cloud Run admits its calls. Then put the three server addresses in `support_agent/.env` (see `.env.example`), and run this command from the repository's folder:

```bash
adk deploy agent_engine --project=$PROJECT --region=$REGION \
    --display_name="cymbal-returns-desk" --extra_packages=cymbal support_agent
```

The `--extra_packages=cymbal` option copies the `cymbal` folder into the deployed image, because the desk imports the policy index from it. Without an identity provider, the servers will refuse the deployed desk's calls as well, because no customer token reaches them. A full end-to-end deployment needs Cymbal's identity provider and the three `CYMBAL_` variables, as Section 4.8 of the book explains.

When you are done, delete everything the lab deployed, so that nothing keeps costing money:

```bash
PROJECT=$PROJECT REGION=$REGION sh cleanup.sh
```

### Deliverable

Write a short report with the output of steps 2 and 3, the code and tests from step 4, and your answer to this question: which lines of code stopped Team A's mistake and the written "$389", and why could no prompt have done the same jobs as reliably?

## Troubleshooting

| What you see | Likely cause | Fix |
|---|---|---|
| The desk hangs, then reports a timeout. | A server failed to start; often `cymbal` cannot be imported. | Run `python returns_server.py --stdio` by hand to see the error. |
| Step 2 fails with a validation error. | The model's JSON does not match `RequestForm`. | Print the intake text, and tighten the instruction or the field descriptions. |
| Every order is `ORDER_NOT_FOUND`. | `CYMBAL_CUSTOMER` names a customer who does not own the order. | Use C-1042 for orders A20417 and A18850. |
| Many replies go to a person with "Reply held back". | The writer writes amounts or dates itself, or cites sections it was not given. | Read the reason in the case summary, and strengthen the writer's instruction. |
| A tool returns `TOOL_BUDGET`. | The worker is looping. | Read the trajectory; usually an error's `next_step` was unclear. |

## A note on the data

All orders, customers, cases and policy text are synthetic. Dates are relative to the day you run the code, so the sample data and the tests keep working on any day.
