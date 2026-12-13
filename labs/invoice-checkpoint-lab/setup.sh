#!/bin/sh
# Lab setup: generate the synthetic data, train the risk score and copy the pinned sample.
# Usage: sh setup.sh
set -e
python make_data.py
python train_risk.py
if [ ! -d vendor/ambient-expense-agent ]; then
  tmp=$(mktemp -d)
  git clone -q --filter=blob:none --no-checkout https://github.com/google/adk-samples "$tmp"
  git -C "$tmp" checkout -q 1b20a7a -- core/python/ambient-expense-agent
  mkdir -p vendor && cp -r "$tmp/core/python/ambient-expense-agent" vendor/
  rm -rf "$tmp"
  echo "copied the pinned sample to vendor/ambient-expense-agent"
fi
