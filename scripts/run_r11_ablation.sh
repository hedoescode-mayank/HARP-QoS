#!/usr/bin/env bash
# R11 (SHOULD): CAKE rtt / overhead / mpu / ack-filter / besteffort parameter ablation on S1x seed 1.
set -euo pipefail
export PATH="/usr/sbin:/sbin:$PATH"
cd "$(dirname "$0")/.."

run_one() {
  local NAME=$1 UL_OPT=$2 DL_OPT=$3
  unshare -r -m -n bash -s "$NAME" "$UL_OPT" "$DL_OPT" <<'EOF'
set -euo pipefail
export PATH="/usr/sbin:/sbin:$PATH"
mount --make-rprivate /
export HARP_NETNS_DIR=$(mktemp -d /tmp/harp_r11.XXXXXX)
export DL_MBIT=25 UL_MBIT=10 RTT_MS=20 BUF_MS=250
mkdir -p "$HARP_NETNS_DIR/run" "$HARP_NETNS_DIR/log"
mount --bind "$HARP_NETNS_DIR/run" /run
mount --bind "$HARP_NETNS_DIR/log" /var/log
trap 'for f in "$HARP_NETNS_DIR"/*.pid; do [ -f "$f" ] && kill "$(cat "$f")" 2>/dev/null || true; done; rm -rf "$HARP_NETNS_DIR"' EXIT

for n in harp_h1 harp_h2 harp_h3 harp_isp harp_srv; do
  unshare -n sleep 3600 &
  echo $! > "$HARP_NETNS_DIR/$n.pid"
done
unshare -n -m bash -c "mount --make-rprivate / && mount -t sysfs sysfs /sys && exec sleep 3600" &
echo $! > "$HARP_NETNS_DIR/harp_rtr.pid"
sleep 0.25

. scripts/env.sh
scripts/testbed_up.sh >/dev/null
scripts/arm_apply.sh A1 >/dev/null

NAME=$1; UL_OPT=$2; DL_OPT=$3
ns "$NS_RTR" tc qdisc replace dev r-wan root cake bandwidth 9.5mbit $UL_OPT
ns "$NS_RTR" tc qdisc replace dev ifb-wan root cake bandwidth 23.75mbit $DL_OPT

OUT="$(pwd)/results/raw/r11_${NAME}_seed1_$(date +%Y%m%dT%H%M%S)"
mkdir -p "$OUT"
scripts/emulation_card.sh > "$OUT/emulation_card.txt"

ns "$NS_SRV" env PYTHONPATH=src "$HARP_PY" - <<'PY' >/dev/null 2>&1 &
import time
from harp_qos.canary import CanaryEchoServer
from harp_qos.loadgen import TcpLoadServer
with CanaryEchoServer(("10.0.2.2", 5500)), TcpLoadServer("0.0.0.0", 5201):
    time.sleep(16)
PY
SRV_PID=$!
sleep 0.3

ns harp_h1 env PYTHONPATH=src "$HARP_PY" -m harp_qos.canary client --host 10.0.2.2 --port 5500 --duration 2 --out "$OUT/idle.jsonl" > "$OUT/idle.json"
ns harp_h1 env PYTHONPATH=src "$HARP_PY" -m harp_qos.canary client --host 10.0.2.2 --port 5500 --duration 8 --out "$OUT/canary.jsonl" > "$OUT/canary.json" &
C_PID=$!
ns harp_h3 env PYTHONPATH=src "$HARP_PY" -m harp_qos.loadgen client --host 10.0.2.2 --port 5201 --streams 8 --duration 8 --reverse > "$OUT/load.json" &
L_PID=$!
wait "$L_PID" "$C_PID" || true
ns "$NS_RTR" tc -s -j qdisc show > "$OUT/tc_stats_end.json"
kill "$SRV_PID" 2>/dev/null || true

PYTHONPATH=src "$HARP_PY" - "$OUT" "$NAME" "$UL_OPT" "$DL_OPT" <<'PY'
import json, sys
from pathlib import Path
from harp_qos.telemetry import parse_cake_json

out_dir, name, ul_opt, dl_opt = Path(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4]
idle = json.loads((out_dir / "idle.json").read_text())
can = json.loads((out_dir / "canary.json").read_text())
ld = json.loads((out_dir / "load.json").read_text())
tins = parse_cake_json((out_dir / "tc_stats_end.json").read_text(), dev="ifb-wan")
base = idle.get("rtt_p50_ms") or 20.0
summary = {
    "label": "EMULATED", "scenario": "R11-CAKE-Ablation", "variant": name, "seed": 1,
    "ul_opt": ul_opt, "dl_opt": dl_opt,
    "latency": {
        "base_p50_ms": round(base, 3),
        "added_p50_ms": round(can["rtt_p50_ms"] - base, 3),
        "added_p95_ms": round(can["rtt_p95_ms"] - base, 3),
        "added_p99_ms": round(can["rtt_p99_ms"] - base, 3),
    },
    "throughput": {"dl_mbps": ld["mbps"]},
    "loss": {"loss_pct": round(can["loss_fraction"] * 100, 4), "tin_drops": sum(t.drops for t in tins)},
}
(out_dir / "summary.json").write_text(json.dumps(summary, indent=2))
print(f"DONE R11 {name}: ap50={summary['latency']['added_p50_ms']:.1f} ap95={summary['latency']['added_p95_ms']:.1f} ap99={summary['latency']['added_p99_ms']:.1f}ms bulk={ld['mbps']:.2f}M drops={summary['loss']['tin_drops']}")
PY
EOF
}

run_one "baseline_internet_rtt100" "diffserv4 dual-srchost nat fwmark 0xff wash" "diffserv4 dual-dsthost nat ingress fwmark 0xff wash"
run_one "rtt20_metro" "diffserv4 dual-srchost nat fwmark 0xff wash rtt 20ms" "diffserv4 dual-dsthost nat ingress fwmark 0xff wash rtt 20ms"
run_one "rtt300_oceanic" "diffserv4 dual-srchost nat fwmark 0xff wash oceanic" "diffserv4 dual-dsthost nat ingress fwmark 0xff wash oceanic"
run_one "overhead44_mpu84" "diffserv4 dual-srchost nat fwmark 0xff wash overhead 44 mpu 84" "diffserv4 dual-dsthost nat ingress fwmark 0xff wash overhead 44 mpu 84"
run_one "ack_filter" "diffserv4 dual-srchost nat fwmark 0xff wash ack-filter" "diffserv4 dual-dsthost nat ingress fwmark 0xff wash"
run_one "besteffort_rtt20" "besteffort dual-srchost nat fwmark 0xff wash rtt 20ms" "besteffort dual-dsthost nat ingress fwmark 0xff wash rtt 20ms"
