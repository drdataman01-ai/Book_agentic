#!/usr/bin/env bash
# Delete what deploy.sh created.
#
#   PROJECT_ID=your-project ./cleanup.sh
set -euo pipefail
: "${PROJECT_ID:?set PROJECT_ID}"
REGION="${REGION:-us-central1}"
REPO="${REPO:-harbor}"
for svc in harbor-allocation harbor-finance harbor-logistics; do
  gcloud run services delete "${svc}" --region "${REGION}" --project "${PROJECT_ID}" --quiet || true
done
gcloud artifacts repositories delete "${REPO}" --location "${REGION}" --project "${PROJECT_ID}" --quiet || true
echo "Deleted the three services and the image repository."
