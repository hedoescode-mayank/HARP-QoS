#!/usr/bin/env bash
# One-command judge demo (docs/10_DASHBOARD_REPORT.md, P8-2): reset, inject S1x (smoke), collect, report.
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="/usr/sbin:/sbin:$PATH"
[ -d .venv ] && . .venv/bin/activate
PY=$(command -v python || command -v python3)

echo "=== HARP-QoS Judge Demo (SMOKE MODE, EMULATED unshare-userns) ==="
unshare -r -m -n bash scripts/run_s1x_cell.sh A0 1 6
unshare -r -m -n bash scripts/run_s1x_cell.sh A1 1 6
unshare -r -m -n bash scripts/run_s1x_cell.sh A3 1 6
PYTHONPATH=src "$PY" -m harp_qos.report --results-dir results --out results/summary/dashboard.html
echo "Judge demo complete (SMOKE). Dashboard: results/summary/dashboard.html"
