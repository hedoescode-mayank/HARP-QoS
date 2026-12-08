#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."; [ -d .venv ] && . .venv/bin/activate
PYTHONPATH=src python -m pytest -q "$@"
