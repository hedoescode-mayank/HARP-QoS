#!/usr/bin/env bash
# S1-DL: call-like ping from h1 + 4-stream TCP DOWNLOAD on h3. Supports DURATION_SCALE or compact timings.
# Usage: run_s1.sh ARM SEED [IDLE_S LOAD_S REC_S] -> results/raw/s1dl_<ARM>_seed<SEED>_<ts>/
set -euo pipefail
cd "$(dirname "$0")/.."
. "$(dirname "$0")/env.sh"; need_root
[ -d .venv ] && . .venv/bin/activate
PY=$(command -v python || command -v python3)

ARM=${1:?arm}; SEED=${2:?seed}
IDLE_S=${3:-30}; LOAD_S=${4:-120}; REC_S=${5:-30}
TOTAL_S=$((IDLE_S + LOAD_S + REC_S))

OUT="results/raw/s1dl_${ARM}_seed${SEED}_$(date +%Y%m%dT%H%M%S)"; mkdir -p "$OUT"
bash "$(dirname "$0")/arm_apply.sh" "$ARM" | tee "$OUT/arm.txt"
bash "$(dirname "$0")/emulation_card.sh" > "$OUT/emulation_card.txt"

if command -v iperf3 >/dev/null 2>&1; then
  ns "$NS_SRV" iperf3 -s -D -p 5201 --pidfile "$OUT/iperf_srv.pid" >/dev/null
  SRV_PID=$(cat "$OUT/iperf_srv.pid")
else
  ns "$NS_SRV" env PYTHONPATH=src "$PY" -m harp_qos.loadgen server --bind 0.0.0.0 --port 5201 >/dev/null 2>&1 &
  SRV_PID=$!
fi

ns harp_h1 ping -D -i 0.05 -w "$TOTAL_S" "$SRV_IP" > "$OUT/ping_h1.txt" &
PING=$!
sleep "$IDLE_S"
if command -v iperf3 >/dev/null 2>&1; then
  ns harp_h3 iperf3 -c "$SRV_IP" -p 5201 -R -P 4 -t "$LOAD_S" -J > "$OUT/load_h3.json" || true
else
  ns harp_h3 env PYTHONPATH=src "$PY" -m harp_qos.loadgen client --host "$SRV_IP" --port 5201 --streams 4 --duration "$LOAD_S" --reverse > "$OUT/load_h3.json" || true
fi
sleep "$REC_S"; wait "$PING" || true
ns "$NS_RTR" tc -s -j qdisc show > "$OUT/tc_stats_end.json"
ns "$NS_RTR" tc -s qdisc show > "$OUT/tc_stats_end.txt"
kill "$SRV_PID" 2>/dev/null || true
echo "raw data in $OUT"
