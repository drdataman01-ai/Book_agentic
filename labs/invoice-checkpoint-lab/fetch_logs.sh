#!/bin/sh
# Download the deployed workflow's audit records from Cloud Logging into
# logs/cloud-audit.jsonl, the same format shadow_report.py reads locally.
# Usage: PROJECT=my-project sh fetch_logs.sh
: "${PROJECT:?set PROJECT}"
mkdir -p logs
gcloud logging read \
    'resource.type="cloud_run_revision" AND resource.labels.service_name="invoice-agent" AND jsonPayload.kind:*' \
    --project="$PROJECT" --freshness=2d --limit=200000 --format=json \
  | python -c "import json,sys; [print(json.dumps(e['jsonPayload'])) for e in reversed(json.load(sys.stdin))]" \
  > logs/cloud-audit.jsonl
echo "$(wc -l < logs/cloud-audit.jsonl) records -> logs/cloud-audit.jsonl"
echo "next: python shadow_report.py logs/cloud-audit.jsonl"
