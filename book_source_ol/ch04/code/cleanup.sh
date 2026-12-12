#!/bin/sh
# Remove everything the Chapter 4 lab deployed, so nothing keeps costing money.
# Usage: PROJECT=my-project REGION=us-central1 sh cleanup.sh
set -e
gcloud run services delete cymbal-returns --region="$REGION" --project="$PROJECT" --quiet
gcloud run services delete cymbal-orders  --region="$REGION" --project="$PROJECT" --quiet
gcloud run services delete cymbal-crm     --region="$REGION" --project="$PROJECT" --quiet
# Agent Runtime: delete the deployed agent by its display name.
python - <<'PY'
import os, vertexai
from vertexai import agent_engines
vertexai.init(project=os.environ["PROJECT"], location=os.environ["REGION"])
for engine in agent_engines.list(filter='display_name="cymbal-returns-desk"'):
    engine.delete(force=True)
    print("deleted", engine.resource_name)
PY
