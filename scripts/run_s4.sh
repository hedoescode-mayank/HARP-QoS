#!/usr/bin/env bash
# S4 intent lease lifecycle during S1x (25/10 Mbps; lease injected at t=60 s, TTL=60 s).
# Usage: scripts/run_s4.sh ARM SEED
set -euo pipefail
. "$(dirname "$0")/env.sh"; need_root
export DL_MBIT=25 UL_MBIT=10
ARM=${1:?arm}; SEED=${2:?seed}
OUT="results/raw/s4_${ARM}_seed${SEED}_$(date +%Y%m%dT%H%M%S)"; mkdir -p "$OUT"
bash "$(dirname "$0")/arm_apply.sh" "$ARM" | tee "$OUT/arm.txt"
bash "$(dirname "$0")/emulation_card.sh" > "$OUT/emulation_card.txt"

ns "$NS_SRV" iperf3 -s -D -p 5201 --pidfile "$OUT/iperf_srv.pid" >/dev/null
ns harp_h1 ping -D -i 0.05 -w 180 "$SRV_IP" > "$OUT/ping_h1.txt" &
PING=$!
ns harp_h3 iperf3 -c "$SRV_IP" -p 5201 -R -P 8 -t 150 -J > "$OUT/iperf_h3.json" &
IPF=$!
sleep 60
echo "$(date -Is) lease_inject_point ttl=60s" >> "$OUT/events.log"
sleep 120
wait "$IPF" || true
wait "$PING" || true
ns "$NS_RTR" tc -s -j qdisc show > "$OUT/tc_stats_end.json"
kill "$(cat "$OUT/iperf_srv.pid")" 2>/dev/null || true
echo "raw data in $OUT"
