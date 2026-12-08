#!/usr/bin/env bash
# One-command judge demo (docs/10_DASHBOARD_REPORT.md, P8-2): reset, inject compact S1/S2/S5, collect, report.
set -euo pipefail
cd "$(dirname "$0")/.."
. "$(dirname "$0")/env.sh"; need_root
[ -d .venv ] && . .venv/bin/activate
PY=$(command -v python || command -v python3)

scripts/tb.sh scripts/testbed_up.sh
scripts/tb.sh scripts/run_s1.sh A0 1
scripts/tb.sh scripts/run_s1.sh A1 1
scripts/tb.sh scripts/run_s2.sh A1 1
scripts/tb.sh scripts/run_s5.sh A1 1
PYTHONPATH=src "$PY" -m harp_qos.report --results-dir results --out results/summary/dashboard.html
echo "Judge demo complete (SMOKE). Dashboard: results/summary/dashboard.html"
