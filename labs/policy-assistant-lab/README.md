# Lab 5: Deploy and Measure the Policy Assistant

This repository is the lab for Chapter 5 of *Designing Agentic AI Solutions: Ten Business Cases with RAG, Agents, and MCP* by Chris Kuo (Innovation Press). It puts Google's `rag-agent-search` sample (the sample design) and the chapter's grounded design side by side, against the same synthetic Alder & Finch policy library, and measures both with the same 240 questions.

The grounded design follows Table 5.3 of the book. A code step looks up who is asking, the agent's only search tool adds a filter built from that profile, a guardrail checks every citation, and the assistant offers an HR ticket instead of guessing.

You can run every test and the whole evaluation on your own computer without a model, an API key or a cloud account. The Google Cloud steps, the live model and the deployment need your Google Cloud trial project. If a cloud step fails, each step below says how to finish it locally.

## What is in this repository

Each row of the book's Table 5.3 is carried out by one piece of code.

| Row | Step | Where |
|---|---|---|
| 1 | The employee signs in and asks | `ask.py` plays the intranet front end; `check_deployed.py` checks the deployed service |
| 2 | Look up country, grade and manager status | `app/tools.py` (`load_profile`), `app/directory.py`, `hr_directory_server.py` |
| 3 | Search the policies and draft a cited answer, at most three searches | `app/agent.py`, `app/tools.py` (`build_filter`, `search_policies`), `app/search_backend.py` |
| 4 | Check every citation | `app/guards.py` (`citation_check`) |
| 5–6 | Offer a ticket; create it only after the employee confirms | `ask.py`, `hr_ticket_server.py` (`create_ticket`) |
| 7 | An HR generalist answers the ticket | outside the system |
| 8 | Import a policy as soon as it is published | `publish.py`, `validate_manifest.py`, `importer/` |

The other files support the lab:

- `make_data.py` generates the synthetic library (60 current policies for the UK, the US and Germany, plus old versions of the ten policies changed in the last month), the HR directory and the 240-question evaluation set described in Section 5.7.
- `sample_design/agent.py` is the sample's agent with the sample's instruction, word for word. Its search is unfiltered, as in the sample, and is wrapped only so that the evaluation can see what it retrieved.
- `app/local_index.py` is a local stand-in for Agent Search that accepts the same filter expressions, so that everything runs without a cloud account.
- `offline_model.py` is a simple stand-in for the language model, so that the evaluation runs without an API key. Its numbers are a dry run; the real numbers come from step 6 with Gemini.
- `run_eval.py`, `rag_metrics.py` (Listing 5.6) and `report.py` replay the questions and compute the metrics of Table 5.6. `agreement.py` checks the automatic judge against HR reviewers.
- `freshness_probe.py` measures the time from publication to answerable.
- `setup.sh`, `provision.sh`, `set_schema.py`, `wait_queryable.py`, `Dockerfile`, `importer/` and `cleanup.sh` are used in the Google Cloud steps.
- `solution/` holds the completed `tools.py` and `guards.py`, for when you are stuck.
- `tests/` holds 41 tests, none of which needs a model.

## Setup

You need Python 3.12 or later. From the repository's folder, create a virtual environment and install the pinned packages:

```bash
python -m venv .venv
source .venv/bin/activate          # on Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

The packages are pinned to the versions used in the book: `google-adk` 2.16.1, `mcp` 2.3.0 and `pytest` 8.4.2. For the Google Cloud steps, also install `requirements-cloud.txt`, and install the [gcloud CLI](https://cloud.google.com/sdk/docs/install), [Terraform](https://developer.hashicorp.com/terraform/install) and [uv](https://docs.astral.sh/uv/), which the sample's Terraform uses. Then sign in and choose a European region, so that employees' questions stay in Europe (Section 5.6, step 1):

```bash
gcloud auth login && gcloud auth application-default login
export PROJECT=your-project-id
export REGION=europe-west1
```

## Lab steps

The goal of the lab is to deploy the sample design and the grounded design against the same synthetic policy library, run the evaluation set against both, and explain the difference in terms of design decisions. It takes about three hours, including about 30 minutes waiting for infrastructure.

### Step 1: set up the library

```bash
PROJECT=$PROJECT REGION=$REGION sh setup.sh
```

The script generates the library and the evaluation set, copies the sample exactly as published at commit `ede41c7` into `vendor/rag-agent-search`, creates the bucket `$PROJECT-af-policy-library` and loads 70 files into it: the 60 current policies and the old versions of the ten that changed last month. It also writes the manifests for both schemas: `data/manifests/sample_files.txt` lists every file for the sample's unstructured schema, and `data/manifests/policies.cloud.jsonl` lists the current policies with their metadata for the grounded design's structured schema (Listing 5.2).

**Offline:** run `python make_data.py`. Open a policy in `data/library/` and its entry in `data/manifests/policies.jsonl`, and compare them with Listing 5.2.

### Step 2: provision the two data stores

```bash
PROJECT=$PROJECT REGION=$REGION sh provision.sh
```

This runs the sample's own Terraform twice: once with `data_connector_data_schema=content` for the sample design, and once with `document` for the grounded design. It loads each store, marks `country`, `audience` and `grade_band` as filterable, and reports how many minutes each store took to become queryable. Write those times down. It adds both stores' serving configurations to `app/.env`.

**Offline:** the local index in `app/local_index.py` plays both stores. Its `sample` index holds all 70 files with no metadata, and its `grounded` index holds the 60 current policies with their metadata.

### Step 3: run the sample design

```bash
cd vendor/rag-agent-search
cp .env.example .env    # set GOOGLE_CLOUD_PROJECT, DATA_STORE_REGION=eu, and the sample
                        # store's DATA_STORE_ID and DATA_STORE_COLLECTION from
                        # (cd ../../infra/sample && terraform output)
uv sync && uv run adk web . --port 8501
```

Ask three questions from `eval/questions.jsonl`, such as "How many days of paid annual leave do I get each year?", once as if you were a UK, a US and a German employee. Record what changes and what does not. Note that the sample's `.env` names its model `gemini-flash-latest`, a moving alias.

**Offline:** the same experiment with the sample's instruction and unfiltered search:

```bash
python ask.py --design sample "How many days of paid annual leave do I get each year?"
python ask.py --design sample --as uk.grade8@alderfinch.example "How are performance ratings calibrated?"
```

The answer is the same whoever asks, and the second question returns a manager-only document to an employee who is not a manager.

### Step 4: build the grounded design from the skeleton

Complete `build_filter` and `search_policies` in `app/tools.py`, and `citation_check` in `app/guards.py`. The TODO comments say what each must do, and Listings 5.3 and 5.4 show the finished code. Then run the unit tests:

```bash
python -m pytest -q
```

All 41 tests should pass in about ten seconds. Until you finish, the tests in `test_tools.py`, `test_guards.py` and `test_evaluation.py` fail with `NotImplementedError`. If you are stuck, `python use_solution.py` copies the completed versions into `app/`.

Then try the grounded design as different employees:

```bash
python ask.py "How many days of paid annual leave do I get each year?"
python ask.py --as de.grade4@alderfinch.example "How many days of paid annual leave do I get each year?"
python ask.py --as uk.grade8@alderfinch.example "How are performance ratings calibrated?"
python ask.py "Can I bring my dog to the office?"
```

The synthetic employees are `uk.`, `us.` and `de.` followed by `grade4@`, `grade8@` or `manager@`, and then `alderfinch.example`. To use `adk web`, set `AF_DEV_EMAIL` in `app/.env` to the employee you want to be (see `app/.env.example`) and run `adk web` from this folder, choosing `app`.

### Step 5: deploy the grounded design to Cloud Run

Create a service account for each service, as Section 5.6 asks, and give each only what it needs:

```bash
for sa in policy-assistant hr-directory; do
  gcloud iam service-accounts create $sa --project=$PROJECT
done
gcloud projects add-iam-policy-binding $PROJECT --role=roles/discoveryengine.viewer \
    --member=serviceAccount:policy-assistant@$PROJECT.iam.gserviceaccount.com
gcloud projects add-iam-policy-binding $PROJECT --role=roles/aiplatform.user \
    --member=serviceAccount:policy-assistant@$PROJECT.iam.gserviceaccount.com
```

Deploy the HR directory server, which refuses unauthenticated callers, and let only the assistant call it:

```bash
gcloud run deploy af-hr-directory --source . --region=$REGION --project=$PROJECT \
    --set-env-vars=SERVER=hr_directory_server.py \
    --service-account=hr-directory@$PROJECT.iam.gserviceaccount.com \
    --no-allow-unauthenticated --max-instances=3
gcloud run services add-iam-policy-binding af-hr-directory --region=$REGION --project=$PROJECT \
    --role=roles/run.invoker \
    --member=serviceAccount:policy-assistant@$PROJECT.iam.gserviceaccount.com
```

Then deploy the assistant with the command from Section 5.6, adding its settings, a pinned model and the flags that close public access and cap its cost:

```bash
DIRECTORY_URL=$(gcloud run services describe af-hr-directory --region=$REGION \
    --project=$PROJECT --format='value(status.url)')/mcp
adk deploy cloud_run --project=$PROJECT --region=$REGION \
    --service_name=policy-assistant \
    --env POLICY_SEARCH=agent_search --env POLICY_MODEL=gemini-3.6-flash \
    --env GOOGLE_GENAI_USE_VERTEXAI=TRUE --env GOOGLE_CLOUD_PROJECT=$PROJECT \
    --env GOOGLE_CLOUD_LOCATION=$REGION --env DIRECTORY_URL=$DIRECTORY_URL \
    --env $(grep '^GROUNDED_SERVING_CONFIG' app/.env | tail -1) \
    ./app -- --no-allow-unauthenticated --max-instances=3 \
    --service-account=policy-assistant@$PROJECT.iam.gserviceaccount.com
```

Confirm that a request without credentials is refused, then ask one question with your own identity token:

```bash
URL=$(gcloud run services describe policy-assistant --region=$REGION --project=$PROJECT \
    --format='value(status.url)')
python check_deployed.py $URL
python check_deployed.py $URL --as uk.grade4@alderfinch.example
```

The lab stops short of Identity-Aware Proxy, because it needs a company identity provider. In production, only the front end behind IAP may set `user:verified_email`; read the note at the top of `check_deployed.py` to see why.

**If a cloud step fails:** record which one and why, and continue with the local design from step 4.

### Step 6: run the evaluation on both designs

With the offline stand-in model and the local index, which needs no cloud account:

```bash
python run_eval.py --design sample
python run_eval.py --design grounded
python report.py eval/records-sample-offline.jsonl eval/records-grounded-offline.jsonl
```

With Gemini, after you fill in `app/.env`, and with your Agent Search stores if you completed step 2:

```bash
export POLICY_SEARCH=agent_search      # leave this out to use the local index
python run_eval.py --design sample --model gemini
python run_eval.py --design grounded --model gemini
python report.py eval/records-sample-gemini.jsonl eval/records-grounded-gemini.jsonl --review 60
```

Each run replays the 240 questions as the synthetic employees, in fresh sessions, and writes one evaluation record per question. `report.py` prints the metrics of Table 5.6 for both designs, with pass or fail against each threshold, and the correct answers by category. Look at the categories as well as the thresholds: they show which step is responsible for each failure. Use `-v` with `run_eval.py` to see every answer.

The `--review 60` option writes 60 answered questions, without employee identities, to a CSV file. Play the HR reviewer: fill in `human_verdict` with `correct` or `wrong`, and run `python agreement.py eval/review-grounded-gemini.csv` to see whether the automatic judge agrees with you on at least 90% of them.

### Step 7: publish a changed policy and measure freshness

People Operations has raised the UK carry-over limit from 5 to 8 days, in version 8 of the annual leave policy. The publishing workflow validates the metadata first; try `python validate_manifest.py data/updates/annual-leave-v8.json`, then change its `country` to `GLOBAL` and run it again.

On Google Cloud, deploy the importer and an Eventarc trigger on the manifest bucket, so that writing the manifest starts an import at once:

```bash
DATA_STORE=$(cd infra/grounded && terraform output -raw data_store_path)
gcloud iam service-accounts create policy-importer --project=$PROJECT
gcloud iam service-accounts create policy-events --project=$PROJECT
gcloud projects add-iam-policy-binding $PROJECT --role=roles/discoveryengine.editor \
    --member=serviceAccount:policy-importer@$PROJECT.iam.gserviceaccount.com
gcloud run deploy af-policy-importer --source importer --region=$REGION --project=$PROJECT \
    --set-env-vars=DATA_STORE=$DATA_STORE --no-allow-unauthenticated --max-instances=1 \
    --service-account=policy-importer@$PROJECT.iam.gserviceaccount.com
gcloud run services add-iam-policy-binding af-policy-importer --region=$REGION --project=$PROJECT \
    --role=roles/run.invoker --member=serviceAccount:policy-events@$PROJECT.iam.gserviceaccount.com
gcloud projects add-iam-policy-binding $PROJECT --role=roles/eventarc.eventReceiver \
    --member=serviceAccount:policy-events@$PROJECT.iam.gserviceaccount.com
gcloud projects add-iam-policy-binding $PROJECT --role=roles/pubsub.publisher \
    --member=serviceAccount:$(gcloud storage service-agent --project=$PROJECT)
gcloud eventarc triggers create af-policy-publish --location=$REGION --project=$PROJECT \
    --destination-run-service=af-policy-importer --destination-run-region=$REGION \
    --event-filters=type=google.cloud.storage.object.v1.finalized \
    --event-filters=bucket=$PROJECT-af-grounded-docs \
    --service-account=policy-events@$PROJECT.iam.gserviceaccount.com
```

Then publish the new version and start the probe straight away:

```bash
LIBRARY_BUCKET=$PROJECT-af-policy-library MANIFEST_BUCKET=$PROJECT-af-grounded-docs \
    python publish.py data/updates/annual-leave-v8.json --cloud
POLICY_SEARCH=agent_search python freshness_probe.py --every 60
```

The probe searches as a UK employee every minute and reports how long the new version took to become retrievable, against the one-hour target. Then ask the deployed assistant about carry-over and check that it cites `UK-LEAVE-v8`. The sample's store, meanwhile, will not see the new version until its next daily sync, and keeps the old one even after that.

**Offline:** `python publish.py data/updates/annual-leave-v8.json`, then `python freshness_probe.py` and `python ask.py "How many days of unused annual leave can I carry over into the next leave year?"`. The local index reads the manifest again as soon as it changes. Run `python make_data.py` afterwards to undo the publication.

### Step 8: clean up

```bash
PROJECT=$PROJECT REGION=$REGION sh cleanup.sh
```

Then check in the console that the Agent Search data stores, the buckets, the Cloud Run services and the Eventarc trigger are gone.

### Deliverable

A results table for the sample design and the grounded design against every threshold; for each failed threshold, the step responsible and the change you would make; and a one-paragraph answer to: *should the curated layer of the curated design be built?*

## Troubleshooting

| What you see | Likely cause | Fix |
|---|---|---|
| `NotImplementedError: Lab step 4` | The skeleton in `app/` is not finished. | Complete step 4, or run `python use_solution.py`. |
| Every answer is the HR-ticket offer. | No profile: the session has no `user:verified_email`, or the e-mail is not in `data/directory.json`. | Pass `--as` with one of the nine synthetic employees, or set `AF_DEV_EMAIL` for `adk web`. |
| Agent Search returns `INVALID_ARGUMENT` for the filter. | The metadata fields are not yet filterable. | Run `python set_schema.py <data store path>`, wait for re-indexing, and import again. |
| `wait_queryable.py` keeps saying "not yet". | The import is still running, or failed. | Open the data store's Activity tab in the console. |
| The freshness probe never finds `UK-LEAVE-v8`. | The Eventarc trigger did not fire, or the importer lacks permission. | Read the `af-policy-importer` logs; the trigger can take a few minutes to start working after it is created. |
| `terraform apply` fails at the data connector. | `uv` is not installed, or the Discovery Engine API is still being enabled. | Install `uv`, wait a minute and run `provision.sh` again; it is safe to rerun. |

## A note on the data

All policies, employees and numbers are synthetic, and so are the 240 questions. The offline reader in `offline_model.py` is far simpler than Gemini: it answers by matching words, so treat its results as a check that the pipeline works, and draw your conclusions from the Gemini run.
