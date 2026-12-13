#!/bin/sh
# Lab setup: generate the recorded incidents and copy the pinned sample into vendor/.
# Usage: sh setup.sh
set -e
python make_incidents.py
if [ ! -d vendor/software-bug-assistant ]; then
  tmp=$(mktemp -d)
  git clone -q --filter=blob:none --no-checkout https://github.com/google/adk-samples "$tmp"
  git -C "$tmp" checkout -q 3ec2724 -- python/agents/software-bug-assistant
  mkdir -p vendor && cp -r "$tmp/python/agents/software-bug-assistant" vendor/
  rm -rf "$tmp"
  echo "copied the pinned sample to vendor/software-bug-assistant"
fi
