#!/usr/bin/env bash
# Delete the archive bucket made by archive_trail.sh (after its one-day retention has passed).
#
#   PROJECT_ID=your-project ./cleanup.sh
set -euo pipefail
: "${PROJECT_ID:?set PROJECT_ID}"
BUCKET="${BUCKET:-${PROJECT_ID}-kyc-trail}"
if gcloud storage rm --recursive "gs://${BUCKET}" --project "${PROJECT_ID}"; then
  echo "Deleted gs://${BUCKET}"
else
  echo "Not deleted: objects are probably still inside their one-day retention. Run this again tomorrow."
fi
