#!/usr/bin/env bash
# Delete the lab's tables: the BigQuery dataset, or the local DuckDB file.
#
#   ./cleanup.sh                                            # local file
#   LARKSPUR_WAREHOUSE=bigquery GOOGLE_CLOUD_PROJECT=your-project ./cleanup.sh
set -euo pipefail
cd "$(dirname "$0")"
if [[ "${LARKSPUR_WAREHOUSE:-local}" == "bigquery" ]]; then
  : "${GOOGLE_CLOUD_PROJECT:?set GOOGLE_CLOUD_PROJECT}"
  bq rm -r -f --dataset "${GOOGLE_CLOUD_PROJECT}:${BQ_DATASET:-larkspur_coding}"
  echo "Deleted dataset ${GOOGLE_CLOUD_PROJECT}:${BQ_DATASET:-larkspur_coding}"
else
  rm -f runs/warehouse.duckdb runs/warehouse.duckdb.wal runs/last_*_run.txt
  echo "Deleted runs/warehouse.duckdb"
fi
