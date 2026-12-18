#!/bin/sh
# Remove everything the Chapter 5 lab created, so nothing keeps costing money.
# Usage: PROJECT=my-project REGION=europe-west1 sh cleanup.sh
: "${PROJECT:?set PROJECT}" "${REGION:?set REGION}"
LOCATION="${LOCATION:-eu}"
gcloud eventarc triggers delete af-policy-publish --location="$REGION" --project="$PROJECT" --quiet
for service in policy-assistant af-hr-directory af-policy-importer; do
  gcloud run services delete "$service" --region="$REGION" --project="$PROJECT" --quiet
done
for design in grounded sample; do
  (cd "infra/$design" && terraform destroy -auto-approve -input=false \
      -var "project_id=$PROJECT" -var "project_name=af-$design" -var "region=$REGION" \
      -var "data_store_region=$LOCATION")
done
gcloud storage rm --recursive "gs://$PROJECT-af-policy-library" --quiet
for sa in policy-assistant hr-directory policy-importer policy-events; do
  gcloud iam service-accounts delete "$sa@$PROJECT.iam.gserviceaccount.com" --project="$PROJECT" --quiet
done
echo "Check the console: Agent Search data stores, Cloud Storage, Cloud Run and Eventarc should be empty."
