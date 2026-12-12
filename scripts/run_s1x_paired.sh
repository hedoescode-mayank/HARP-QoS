#!/usr/bin/env bash
# Paired randomized S1x experiment runner across A0, A1, A1s, A2, A2s, A3 on 25/10 Mbps link.
# Usage: scripts/run_s1x_paired.sh [SEEDS...]   (default: 101 102 103 104 105 106)
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="/usr/sbin:/sbin:$PATH"
[ -d .venv ] && . .venv/bin/activate
PY=$(command -v python || command -v python3)

if [ "$#" -eq 0 ]; then
  SEEDS=(101 102 103 104 105 106)
else
  SEEDS=("$@")
fi

if ! git rev-parse prereg-v1 >/dev/null 2>&1; then
  echo "ERROR: prereg-v1 tag missing; run scripts/preregister.sh --tag before test seeds" >&2
  exit 4
fi

for seed in "${SEEDS[@]}"; do
  ARMS=$("$PY" - "$seed" <<'PY'
import random, sys
arms = ["A0", "A1", "A1s", "A2", "A2s", "A3"]
random.Random(f"S1x:{sys.argv[1]}").shuffle(arms)
print(" ".join(arms))
PY
)
  echo "=== Seed $seed randomized arm order: $ARMS ==="
  for arm in $ARMS; do
    unshare -r -m -n bash scripts/run_s1x_cell.sh "$arm" "$seed" 8
  done
done
