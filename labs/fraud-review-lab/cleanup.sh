#!/bin/sh
# Remove everything the Chapter 8 lab deployed, so nothing keeps costing money.
# Usage: PROJECT=my-project REGION=us-central1 sh cleanup.sh
: "${PROJECT:?set PROJECT}" "${REGION:?set REGION}"
for service in northgate-scoring northgate-card-history; do
  gcloud run services delete "$service" --region="$REGION" --project="$PROJECT" --quiet
done
echo "Check the console: both Cloud Run services should be gone."
