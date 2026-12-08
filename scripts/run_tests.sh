#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."; [ -d .venv ] && . .venv/bin/activate
PY=$(command -v python || command -v python3)
PYTHONPATH=src "$PY" -m pytest -q "$@"
