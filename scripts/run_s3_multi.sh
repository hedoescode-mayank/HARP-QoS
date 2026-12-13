#!/usr/bin/env bash
# Paired randomized runner for prereg-v4 (H3 S3-lite multi-seed n=8: seeds 301..308).
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="/usr/sbin:/sbin:$PATH"
[ -d .venv ] && . .venv/bin/activate
PY=$(command -v python || command -v python3)

if [ "$#" -eq 0 ]; then
  SEEDS=(301 302 303 304 305 306 307 308)
else
  SEEDS=("$@")
fi

if ! git rev-parse prereg-v4 >/dev/null 2>&1; then
  echo "ERROR: prereg-v4 tag missing; freeze analysis_plan_v4 and tag prereg-v4 first" >&2
  exit 4
fi

for seed in "${SEEDS[@]}"; do
  ARMS=$("$PY" - "$seed" <<'PY'
import random, sys
arms = ["A0", "A1", "A1s", "A3b"]
random.Random(f"S3lite:{sys.argv[1]}").shuffle(arms)
print(" ".join(arms))
PY
)
  echo "=== S3lite Seed $seed randomized arm order ($(date -Iseconds)): $ARMS ==="
  for arm in $ARMS; do
    unshare -r -m -n bash scripts/run_r7_cell.sh S3lite "$arm" "$seed" 15
  done
done
