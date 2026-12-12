#!/usr/bin/env bash
# Randomized paired experiment matrix runner (docs/09_EXPERIMENTS.md, SWARM_PLAN T-E).
# Usage: scripts/run_matrix.sh [--mode smoke|tuning|validation|test] [--tier must|should|all] [--dry-run]
set -euo pipefail
cd "$(dirname "$0")/.."
[ -d .venv ] && . .venv/bin/activate
PY=$(command -v python || command -v python3)

MODE="smoke"
TIER="must"
DRY_RUN=0
PREREG_TAG="prereg-v1"

while [ "$#" -gt 0 ]; do
  case "$1" in
    --mode) MODE="${2:?}"; shift 2 ;;
    --tier) TIER="${2:?}"; shift 2 ;;
    --prereg-tag) PREREG_TAG="${2:?}"; shift 2 ;;
    --dry-run) DRY_RUN=1; shift ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done

if [ "$MODE" = "test" ]; then
  if ! git rev-parse "$PREREG_TAG" >/dev/null 2>&1; then
    echo "ERROR: --mode test requires pre-registration tag '$PREREG_TAG' (run scripts/preregister.sh --tag after freezing params)" >&2
    exit 4
  fi
fi

PLAN=$("$PY" - "$MODE" "$TIER" <<'PY'
import random, sys, yaml

mode, tier = sys.argv[1], sys.argv[2]
seeds_cfg = yaml.safe_load(open("configs/seeds.yaml", encoding="utf-8"))
scen_cfg = yaml.safe_load(open("configs/scenarios.yaml", encoding="utf-8"))

if mode == "smoke":
    seeds = seeds_cfg["tuning"][:3]
elif mode in seeds_cfg:
    seeds = seeds_cfg[mode]
else:
    raise SystemExit(f"unknown mode: {mode}")

allowed_tiers = {"must"} if tier == "must" else ({"must", "should"} if tier == "should" else {"must", "should", "could"})

for sc_name, sc in scen_cfg["scenarios"].items():
    if sc.get("tier", "must") not in allowed_tiers:
        continue
    for seed in seeds:
        arms = list(sc["arms"])
        rng = random.Random(f"{sc_name}:{seed}")
        rng.shuffle(arms)
        for arm in arms:
            print(f"{sc_name}\t{arm}\t{seed}\t{sc['script']}")
PY
)

echo "# mode=$MODE tier=$TIER dry_run=$DRY_RUN"
echo "$PLAN" | while IFS=$'\t' read -r sc arm seed script; do
  if [ "$DRY_RUN" -eq 1 ]; then
    echo "DRY-RUN: scripts/tb.sh $script $arm $seed  # scenario=$sc"
  else
    scripts/tb.sh "$script" "$arm" "$seed"
  fi
done
