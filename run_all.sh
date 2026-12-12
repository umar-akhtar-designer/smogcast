#!/usr/bin/env bash
# Rebuild everything from scratch. Takes ~5 minutes, needs no API key.
set -euo pipefail
cd "$(dirname "$0")"

PY="${PY:-.venv/bin/python}"

echo "[1/6] fetching open data"
$PY src/fetch_data.py

echo "[2/6] building the daily panel"
$PY src/build_dataset.py

echo "[3/6] training and evaluating"
$PY src/train.py

echo "[4/6] typing episodes"
$PY src/attribution.py

echo "[5/6] drawing figures"
$PY src/make_figures.py

if [ -n "${OPENAQ_KEY:-}" ]; then
  echo "[5b/6] validating against ground monitors"
  $PY src/validate_stations.py
  $PY src/make_figures.py
fi

echo "[6/6] summary"
$PY src/summarize.py
