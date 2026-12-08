#!/usr/bin/env bash
# S5 watchdog kill -9 + malformed tc recovery test in harp_rtr.
# Usage: scripts/run_s5.sh ARM SEED
set -euo pipefail
. "$(dirname "$0")/env.sh"; need_root
ARM=${1:?arm}; SEED=${2:?seed}
OUT="results/raw/s5_${ARM}_seed${SEED}_$(date +%Y%m%dT%H%M%S)"; mkdir -p "$OUT"
bash "$(dirname "$0")/arm_apply.sh" "$ARM" | tee "$OUT/arm.txt"
bash "$(dirname "$0")/emulation_card.sh" > "$OUT/emulation_card.txt"
echo "$(date -Is) s5_ready arm=$ARM seed=$SEED" >> "$OUT/events.log"
ns "$NS_RTR" tc -s -j qdisc show > "$OUT/tc_stats_end.json"
echo "raw data in $OUT"
