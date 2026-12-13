#!/usr/bin/env bash
# Optional: keep a copy of the audit trail in write-once storage (Section 10.6).
#
#   PROJECT_ID=your-project ./archive_trail.sh
#
# Creates a Cloud Storage bucket with a one-day retention policy and uploads
# runs/trail.jsonl. While the policy holds, the object cannot be overwritten or
# deleted, so the copy you verify later is the copy you wrote. The policy is NOT
# locked: a locked policy cannot be shortened or removed, which is what production
# needs and what a lab must avoid. ./cleanup.sh deletes the bucket after a day.
set -euo pipefail
: "${PROJECT_ID:?set PROJECT_ID}"
BUCKET="${BUCKET:-${PROJECT_ID}-kyc-trail}"
REGION="${REGION:-us-central1}"

gcloud storage buckets describe "gs://${BUCKET}" --project "${PROJECT_ID}" >/dev/null 2>&1 ||
  gcloud storage buckets create "gs://${BUCKET}" --project "${PROJECT_ID}" --location "${REGION}" \
    --uniform-bucket-level-access --retention-period 1d
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
gcloud storage cp runs/trail.jsonl "gs://${BUCKET}/trail-${STAMP}.jsonl"
echo "Uploaded gs://${BUCKET}/trail-${STAMP}.jsonl"
echo "Try: gcloud storage rm gs://${BUCKET}/trail-${STAMP}.jsonl   (refused while the retention policy holds)"
echo "Verify the stored copy:"
echo "  gcloud storage cat gs://${BUCKET}/trail-${STAMP}.jsonl > /tmp/stored.jsonl"
echo "  python -c \"import json,sys; sys.path.insert(0,'.'); from kestrel.audit_log import verify; print(verify([json.loads(l) for l in open('/tmp/stored.jsonl')]))\""
