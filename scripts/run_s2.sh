#!/usr/bin/env bash
# S2 capacity step scenario (100 -> 20 Mbps at t=60 s, 20 -> 100 Mbps at t=180 s, 300 s total).
# Usage: scripts/run_s2.sh ARM SEED
set -euo pipefail
. "$(dirname "$0")/env.sh"; need_root
ARM=${1:?arm}; SEED=${2:?seed}
OUT="results/raw/s2_${ARM}_seed${SEED}_$(date +%Y%m%dT%H%M%S)"; mkdir -p "$OUT"
bash "$(dirname "$0")/arm_apply.sh" "$ARM" | tee "$OUT/arm.txt"
bash "$(dirname "$0")/emulation_card.sh" > "$OUT/emulation_card.txt"

ns "$NS_SRV" iperf3 -s -D -p 5201 --pidfile "$OUT/iperf_srv.pid" >/dev/null
ns harp_h1 ping -D -i 0.05 -w 300 "$SRV_IP" > "$OUT/ping_h1.txt" &
PING=$!
ns harp_h3 iperf3 -c "$SRV_IP" -p 5201 -R -P 2 -t 300 -J > "$OUT/iperf_h3.json" &
IPF=$!

sleep 60
ns "$NS_ISP" tc qdisc change dev i-rtr parent 1: handle 2: tbf rate 20mbit burst 16000 limit 625000
echo "$(date -Is) step_down 20mbit" >> "$OUT/events.log"
sleep 120
ns "$NS_ISP" tc qdisc change dev i-rtr parent 1: handle 2: tbf rate 100mbit burst 80000 limit 3125000
echo "$(date -Is) step_up 100mbit" >> "$OUT/events.log"

wait "$IPF" || true
wait "$PING" || true
ns "$NS_RTR" tc -s -j qdisc show > "$OUT/tc_stats_end.json"
kill "$(cat "$OUT/iperf_srv.pid")" 2>/dev/null || true
echo "raw data in $OUT"
