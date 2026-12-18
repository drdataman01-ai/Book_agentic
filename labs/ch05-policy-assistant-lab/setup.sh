#!/bin/sh
# Lab step 1: copy the pinned sample, create the policy-library bucket and load
# the synthetic Alder & Finch library into it.
# Usage: PROJECT=my-project REGION=europe-west1 sh setup.sh
set -e
: "${PROJECT:?set PROJECT}" "${REGION:?set REGION}"

python make_data.py

# The pinned sample, exactly as published at commit ede41c7 (2 October 2026).
if [ ! -d vendor/rag-agent-search ]; then
  tmp=$(mktemp -d)
  git clone -q --filter=blob:none --no-checkout https://github.com/google/adk-samples "$tmp"
  git -C "$tmp" checkout -q ede41c7 -- core/python/rag-agent-search
  mkdir -p vendor && cp -r "$tmp/core/python/rag-agent-search" vendor/
  rm -rf "$tmp"
  echo "copied the pinned sample to vendor/rag-agent-search"
fi

# The library bucket, in a European region (Section 5.6, step 1).
LIBRARY_BUCKET="$PROJECT-af-policy-library"
gcloud storage buckets create "gs://$LIBRARY_BUCKET" --project="$PROJECT" \
    --location="$REGION" --uniform-bucket-level-access 2>/dev/null || true
gcloud storage rsync --recursive data/library "gs://$LIBRARY_BUCKET"

# The grounded design's manifest points at the files in the library bucket.
sed "s#gs://BUCKET/#gs://$LIBRARY_BUCKET/#" data/manifests/policies.jsonl \
    > data/manifests/policies.cloud.jsonl
echo "library: gs://$LIBRARY_BUCKET  ($(wc -l < data/manifests/sample_files.txt) files)"
echo "next: PROJECT=$PROJECT REGION=$REGION sh provision.sh"
