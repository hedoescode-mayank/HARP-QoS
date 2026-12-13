#!/usr/bin/env bash
# Paired randomized runner for prereg-v3 (R4 S2: 300s, R5 S2b: 180s) over unseen seeds 203..210 (n=8).
# Usage: scripts/run_prereg_v2.sh S2|S2b [SEEDS...]
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="/usr/sbin:/sbin:$PATH"
[ -d .venv ] && . .venv/bin/activate
PY=$(command -v python || command -v python3)

SCEN=${1:?S2|S2b}
shift || true
if [ "$#" -eq 0 ]; then
  SEEDS=(203 204 205 206 207 208 209 210)
else
  SEEDS=("$@")
fi

if ! git rev-parse prereg-v3 >/dev/null 2>&1; then
  echo "ERROR: prereg-v3 tag missing; freeze params and tag prereg-v3 before running seeds 203..210" >&2
  exit 4
fi

if [ ! -x /tmp/cake-autorate/cake-autorate.sh ]; then
  echo "ERROR: /tmp/cake-autorate missing; clone v3.2.1 (7157e2fe) first" >&2
  exit 5
fi

for seed in "${SEEDS[@]}"; do
  ARMS=$("$PY" - "$SCEN" "$seed" <<'PY'
import random, sys
scen, seed = sys.argv[1], sys.argv[2]
arms = ["A1", "A2", "A3", "A3b"] if scen == "S2" else ["A1", "A2", "A3b"]
random.Random(f"{scen}:{seed}").shuffle(arms)
print(" ".join(arms))
PY
)
  echo "=== $SCEN Seed $seed randomized arm order ($(date -Iseconds)): $ARMS ==="
  for arm in $ARMS; do
    unshare -r -m -n bash scripts/run_s2_cell.sh "$SCEN" "$arm" "$seed"
  done
done
