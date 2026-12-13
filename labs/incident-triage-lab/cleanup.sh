#!/bin/sh
# Remove everything the Chapter 7 lab deployed, so nothing keeps costing money.
# Usage: AGENT_PROJECT=my-agent-project REGION=us-west1 sh cleanup.sh
: "${AGENT_PROJECT:?set AGENT_PROJECT}" "${REGION:?set REGION}"
gcloud run services delete parcelpoint-telemetry --region="$REGION" --project="$AGENT_PROJECT" --quiet
gcloud iam service-accounts delete "triage-agent@$AGENT_PROJECT.iam.gserviceaccount.com" \
    --project="$AGENT_PROJECT" --quiet
echo "Traces in Cloud Trace expire on their own after 30 days."
