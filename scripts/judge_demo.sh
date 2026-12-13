#!/usr/bin/env bash
# One-command judge demo (docs/10_DASHBOARD_REPORT.md, R9/R10): reset, inject S1x A0/A1/A3b, collect, report.
set -euo pipefail
cd "$(dirname "$0")/.."
. scripts/env.sh

echo "=== HARP-QoS Judge Demo (SMOKE MODE, EMULATED unshare-userns) ==="
unshare -r -m -n bash scripts/run_s1x_cell.sh A0 1 6
unshare -r -m -n bash scripts/run_s1x_cell.sh A1 1 6
unshare -r -m -n bash scripts/run_s1x_cell.sh A3b 1 10
PYTHONPATH=src "$HARP_PY" -m harp_qos.report --results-dir results --out results/summary/dashboard.html
echo "Judge demo complete (SMOKE). Dashboard: results/summary/dashboard.html"
