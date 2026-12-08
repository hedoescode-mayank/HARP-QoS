#!/usr/bin/env bash
# S1-DL: call-like ping from h1 + 4-stream iperf3 DOWNLOAD on h3. 30 s idle, 120 s load, 30 s recovery.
# Usage: run_s1.sh ARM SEED   -> results/raw/s1dl_<ARM>_seed<SEED>_<ts>/ (raw files, never edited)
# NOTE: ping is a first-cut probe. Replace by call-shaped UDP echo canary (docs/TASKS.md P4-3).
set -euo pipefail
. "$(dirname "$0")/env.sh"; need_root
ARM=${1:?arm}; SEED=${2:?seed}
OUT="results/raw/s1dl_${ARM}_seed${SEED}_$(date +%Y%m%dT%H%M%S)"; mkdir -p "$OUT"
bash "$(dirname "$0")/arm_apply.sh" "$ARM" | tee "$OUT/arm.txt"
bash "$(dirname "$0")/emulation_card.sh" > "$OUT/emulation_card.txt"
ns $NS_SRV iperf3 -s -D -p 5201 --pidfile "$OUT/iperf_srv.pid" >/dev/null
ns harp_h1 ping -D -i 0.05 -w 180 $SRV_IP > "$OUT/ping_h1.txt" &
PING=$!
sleep 30
ns harp_h3 iperf3 -c $SRV_IP -p 5201 -R -P 4 -t 120 -J > "$OUT/iperf_h3.json" || true
sleep 30; wait $PING || true
for n in $NS_RTR; do ns $n tc -s qdisc show > "$OUT/tc_stats_end.txt"; done
kill "$(cat "$OUT/iperf_srv.pid")" 2>/dev/null || true
echo "raw data in $OUT   (analyze: python -m harp_qos.cli analyze-ping $OUT/ping_h1.txt --baseline <idle p10 ms>)"
