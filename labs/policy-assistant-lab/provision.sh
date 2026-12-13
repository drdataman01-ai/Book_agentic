#!/bin/sh
# Lab step 2: provision two search data stores with the sample's own Terraform,
# one per schema, load them, and time how long each takes to become queryable.
#   af-sample    data_schema=content   every file in the bucket, no metadata
#   af-grounded  data_schema=document  the JSONL manifest, with metadata
# Needs terraform, uv and gcloud. Usage:
#   PROJECT=my-project REGION=europe-west1 sh provision.sh
set -e
: "${PROJECT:?set PROJECT}" "${REGION:?set REGION}"
LOCATION="${LOCATION:-eu}"          # the data stores' multi-region: keep data in Europe
SCRIPTS=vendor/rag-agent-search/infra/terraform/scripts

for design in sample grounded; do
  dir="infra/$design"
  if [ ! -d "$dir" ]; then mkdir -p infra && cp -r vendor/rag-agent-search/infra/terraform "$dir"; fi
  schema=content; [ "$design" = grounded ] && schema=document
  start=$(date +%s)
  (cd "$dir" && terraform init -input=false >/dev/null && terraform apply -auto-approve -input=false \
      -var "project_id=$PROJECT" -var "project_name=af-$design" -var "region=$REGION" \
      -var "data_store_region=$LOCATION" -var "data_connector_data_schema=$schema")
  echo "af-$design infrastructure: $(( ($(date +%s) - start) / 60 )) minutes"
done

# Load the documents. The sample imports every file in its bucket, old versions too.
gcloud storage rsync --recursive data/library "gs://$PROJECT-af-sample-docs"
# The grounded store gets the manifest only; its entries point at the library bucket.
python set_schema.py "$(cd infra/grounded && terraform output -raw data_store_path)"
gcloud storage cp data/manifests/policies.cloud.jsonl "gs://$PROJECT-af-grounded-docs/policies.jsonl"

for design in sample grounded; do
  start=$(date +%s)
  uv run "$SCRIPTS/start_connector_run.py" --project "$PROJECT" --region "$LOCATION" \
      --collection-id "af-$design-collection" --wait
  collection=$(cd "infra/$design" && terraform output -raw data_store_collection)
  config="projects/$PROJECT/locations/$LOCATION/collections/$collection/engines/af-$design-search/servingConfigs/default_search"
  upper=$(echo "$design" | tr a-z A-Z)
  env POLICY_SEARCH=agent_search "${upper}_SERVING_CONFIG=$config" \
      python wait_queryable.py --index "$design"
  echo "af-$design: queryable $(( ($(date +%s) - start) / 60 )) minutes after the import started"
  echo "${upper}_SERVING_CONFIG=$config" >> app/.env
done
echo "added GROUNDED_SERVING_CONFIG and SAMPLE_SERVING_CONFIG to app/.env"
