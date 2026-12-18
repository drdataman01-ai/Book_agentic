#!/bin/sh
# Remove everything the Chapter 6 lab deployed, so nothing keeps costing money.
# Usage: PROJECT=my-project REGION=us-east1 sh cleanup.sh
: "${PROJECT:?set PROJECT}" "${REGION:?set REGION}"
gcloud pubsub subscriptions delete invoices-push --project="$PROJECT" --quiet
gcloud pubsub topics delete invoices --project="$PROJECT" --quiet
gcloud run services delete invoice-agent --region="$REGION" --project="$PROJECT" --quiet
for sa in invoice-agent invoice-push; do
  gcloud iam service-accounts delete "$sa@$PROJECT.iam.gserviceaccount.com" --project="$PROJECT" --quiet
done
# The sample's own resources (Lab step 1), with the sample's own teardown.
if [ -d vendor/ambient-expense-agent/terraform/.terraform ]; then
  (cd vendor/ambient-expense-agent && make clean PROJECT_ID="$PROJECT" REGION="$REGION")
fi
echo "Check the console: Cloud Run, Pub/Sub and the expense-agent Artifact Registry repository should be empty."
