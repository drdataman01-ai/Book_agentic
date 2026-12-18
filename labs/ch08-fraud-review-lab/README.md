# Lab 8: Evaluating What Matters

This repository is the lab for Chapter 8 of *Designing Agentic AI Solutions: Ten Business Cases with RAG, Agents, and MCP* by Chris Kuo (Innovation Press). It builds Northgate Bank's assistant design on 18 months of synthetic card-not-present transactions. You train the gradient-boosted scoring model and expose it through a read-only MCP server. A case agent writes summaries for analysts under a faithfulness guardrail. Finally you produce an evaluation a model risk manager would accept: time-based splits, cost-based thresholds, faithfulness measured on 300 cases, and the effect of delayed labels.

The design follows Table 8.2 of the book. The scoring model stays in the 100-millisecond authorization path, with no language model in it. The case agent works on the review queue afterwards, has no write tools, and states no conclusion.

You can run every step on your own computer without an API key or a cloud account. Deploying the MCP servers and running the agent with Gemini need your Google Cloud trial project; if a cloud step fails, finish it locally.

## What is in this repository

| Step of Table 8.2 | What happens | Where |
|---|---|---|
| 1 | Score within 100 ms and apply the thresholds (no language model) | `train_model.py`, `fraud_policy.py` (Listing 8.1), `policy_with_model.py` |
| 2 | Order the review queue by expected loss | `run_cases.py` (`review_cases`) |
| 3 | Gather context and write a case summary, at most eight calls, no write tools | `case_agent/agent.py`, `scoring_server.py`, `card_history_server.py` |
| 4 | Check every cited reason; regenerate once; then warn | `northgate/faithfulness.py` (Listing 8.2), `run_cases.py` |
| 5 | The analyst decides | outside the system |

The other files support the lab:

- `make_transactions.py` generates about 1.6 million transactions from June 2025 to November 2026, with fraud labels that arrive days to months late, and a fraud pattern that shifts after month 12.
- `label_delay.py` shows what ignoring the label delay does to an evaluation, and the monthly score distribution that monitoring watches.
- `validation_report.py` drafts the deliverable with every number filled in from your run.
- `offline_model.py` holds a stand-in for the case agent's model. In about one case in ten its first draft cites a factor the model did not use, so that the guardrail has real work to do.
- `solution/scoring_server.py` is the completed version of the file you write in step 2.
- `tests/` holds 11 tests, none of which needs a model.

## Setup

You need Python 3.12 or later. From the repository's folder:

```bash
python -m venv .venv
source .venv/bin/activate          # on Windows: .venv\Scripts\activate
pip install -r requirements.txt
python make_transactions.py        # about 5 seconds; about 35 MB in data/
```

The packages are pinned to the versions used in the book: `google-adk` 2.16.1, `mcp` 2.3.0, `lightgbm` 4.7.0, `scikit-learn` 1.9.1 and `pytest` 8.4.2.

## Lab steps

The goal of the lab is to build the scoring server and the case agent on a synthetic labeled dataset, and to produce an evaluation that a model risk manager would accept.

### Step 1: train the scoring model and test it on a later period

```bash
python train_model.py              # about 15 seconds
```

The script trains the provided LightGBM model on months 1–12 and tests it on months 13–15. It prints accuracy only to show that it is useless here: a model that never flags anything scores 99.8%. It then reports PR-AUC, the share of fraud value in the top 0.4% of scores, and the number of good customers flagged per fraud caught. It also trains the same model on a random split of the same months, which leaks the future, and the comparison shows how much that flatters the model. Finally it records, as the authorization platform would have, each transaction's score and the attributions behind it (LightGBM's Shapley values) for months 13–18.

### Step 2: wrap the model in an MCP server

Complete `explain_score` and `similar_cases` in `scoring_server.py`. `explain_score` must return what was recorded at authorization and never rescore. There is deliberately no tool that scores hypothetical transactions. Then run the tests:

```bash
python -m pytest -q
```

All 11 should pass. If you are stuck, `python use_solution.py` copies the completed version into place. Read `card_history_server.py` too: card numbers are masked, no names are returned, and history stops at 90 days.

To try the servers by hand: `npx @modelcontextprotocol/inspector python scoring_server.py --stdio`.

**On Google Cloud** (optional), deploy both servers, closed to unauthenticated callers:

```bash
export PROJECT=your-project-id REGION=us-central1
for name in scoring card-history; do
  gcloud run deploy northgate-$name --source . --region=$REGION --project=$PROJECT \
      --set-env-vars=SERVER=$(echo $name | tr - _)_server.py --no-allow-unauthenticated \
      --memory=1Gi --max-instances=2
  gcloud run services add-iam-policy-binding northgate-$name --region=$REGION --project=$PROJECT \
      --role=roles/run.invoker --member=user:$(gcloud config get-value account)
done
```

Then set `SCORING_URL` and `CARD_HISTORY_URL` in `case_agent/.env` to the two services' addresses followed by `/mcp`.

### Step 3: build the case agent and measure faithfulness on 300 cases

Read `case_agent/agent.py`: the four-section summary, the `{factor:name}` citations, the eight-call budget, and the instruction not to state a conclusion. Then generate the summaries:

```bash
python run_cases.py --limit 5 -v   # read a few
python run_cases.py                # all 300, about 15 seconds offline
```

For each case, the faithfulness guardrail checks every cited factor against the attributions recorded at authorization. A summary that fails goes back to the agent once, with the specific gaps (bounded reflection, Section 8.4). If it still fails, it is shown with a warning. The script reports the pass rate on the first draft and after one regeneration (target 99%), and checks that no summary contains a card number or a name.

To measure a real model, fill in `case_agent/.env` (see `.env.example`) and run `python run_cases.py --model gemini`. Compare its first-draft pass rate with the stand-in's.

### Step 4: recompute the thresholds with your model's scores

```bash
python fraud_policy.py             # Listing 8.1, with its simulated score
python policy_with_model.py        # the same search, with your model's scores for months 13-15
```

Both search for the block and review thresholds that minimize daily cost (missed fraud, wrongly blocked customers and analyst time), for reviews of 6 minutes and of 3.5 minutes. Compare the two runs. Does faster review still raise the block threshold, and what happens to the number of good customers blocked each day?

### Step 5: ignore the label delay, and see what happens

```bash
python label_delay.py
```

The script evaluates months 16–18 twice: with the fraud labels known on 30 November 2026, and with the eventual labels. Fraud that has not yet been reported counts as "good" in the first evaluation. Explain which numbers move and why, and how many unreported frauds sit in the review band.

### Deliverable: the validation report

```bash
python validation_report.py
```

This writes `reports/validation_report.md`, with the six sections the deliverable asks for (purpose, data and splits, cost-based results, faithfulness results, limitations, and a monitoring plan) and every number filled in from your run. Write the prose for each section; the prompts in italics say what each must answer. Aim for four pages.

### Cleanup

If you deployed the servers: `PROJECT=$PROJECT REGION=$REGION sh cleanup.sh`.

## Troubleshooting

| What you see | Likely cause | Fix |
|---|---|---|
| `NotImplementedError: Lab step 2` | `scoring_server.py` is not finished. | Complete step 2, or run `python use_solution.py`. |
| `FileNotFoundError: .../decisions.npz` | The model has not been trained yet. | Run `python train_model.py`. |
| Every summary fails with "cites no model factor" | `explain_score` returned an error, so the agent had no factors. | Run `python -m pytest tests/test_servers.py -q`. |
| `run_cases.py --model gemini` is slow | Each summary makes six to ten model calls. | Try `--limit 50` first. |
| A deployed server runs out of memory | The transaction file is loaded into memory. | Deploy with `--memory=1Gi` or more. |

## A note on the data

The bank, cardholders, merchants and transactions are synthetic, and so are their fraud labels and reporting dates. The stand-in model's faithfulness errors are set by parameters in `offline_model.py`, so they show that the guardrail and the reflection step work, not how faithful a real model is; measure that with `--model gemini`.
