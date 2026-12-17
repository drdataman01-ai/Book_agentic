#!/usr/bin/env bash
# Optional: run operations' allocation agent and the two MCP servers on Cloud Run (Section 13.4).
#
#   PROJECT_ID=your-project ./deploy.sh
#
# Deploys three private services from one image: harbor-allocation (A2A, on Gemini through
# Vertex AI), harbor-finance and harbor-logistics (MCP). Each requires an ID token, so only
# identities you grant can call them. Then point the order desk at them, as the script prints.
# Each service keeps its SQLite files on its own instance: enough for the lab, not for production.
set -euo pipefail
: "${PROJECT_ID:?set PROJECT_ID}"
REGION="${REGION:-us-central1}"
REPO="${REPO:-harbor}"
IMAGE="${REGION}-docker.pkg.dev/${PROJECT_ID}/${REPO}/harbor:lab12"

gcloud services enable run.googleapis.com artifactregistry.googleapis.com cloudbuild.googleapis.com \
  aiplatform.googleapis.com --project "${PROJECT_ID}"
gcloud artifacts repositories describe "${REPO}" --location "${REGION}" --project "${PROJECT_ID}" >/dev/null 2>&1 ||
  gcloud artifacts repositories create "${REPO}" --repository-format docker --location "${REGION}" --project "${PROJECT_ID}"
gcloud builds submit --tag "${IMAGE}" --project "${PROJECT_ID}" .

for svc in finance logistics; do
  gcloud run deploy "harbor-${svc}" --image "${IMAGE}" --region "${REGION}" --project "${PROJECT_ID}" \
    --set-env-vars "SERVICE=${svc}" --no-allow-unauthenticated --max-instances 1
done
gcloud run deploy harbor-allocation --image "${IMAGE}" --region "${REGION}" --project "${PROJECT_ID}" \
  --set-env-vars "SERVICE=allocation,GOOGLE_GENAI_USE_VERTEXAI=TRUE,GOOGLE_CLOUD_PROJECT=${PROJECT_ID},GOOGLE_CLOUD_LOCATION=${REGION}" \
  --no-allow-unauthenticated --max-instances 1
ALLOC_URL=$(gcloud run services describe harbor-allocation --region "${REGION}" --project "${PROJECT_ID}" --format 'value(status.url)')
gcloud run services update harbor-allocation --region "${REGION}" --project "${PROJECT_ID}" \
  --update-env-vars "A2A_URL=${ALLOC_URL}/"
FIN_URL=$(gcloud run services describe harbor-finance --region "${REGION}" --project "${PROJECT_ID}" --format 'value(status.url)')
LOG_URL=$(gcloud run services describe harbor-logistics --region "${REGION}" --project "${PROJECT_ID}" --format 'value(status.url)')
cat <<MSG

Deployed. To run the order desk against these services (your gcloud identity must be allowed to invoke them):
  export ALLOCATION_URL=${ALLOC_URL} ALLOCATION_AUDIENCE=${ALLOC_URL}
  export FINANCE_URL=${FIN_URL}/mcp LOGISTICS_URL=${LOG_URL}/mcp
  gcloud auth application-default login
  adk web .
MSG
