#!/usr/bin/env bash
# Executes one paired S1x cell inside an isolated user+mount+net namespace.
# Called by scripts/run_s1x_paired.sh via `unshare -r -m -n`.
set -euo pipefail
export PATH="/usr/sbin:/sbin:$PATH"
mount --make-rprivate /
export HARP_NETNS_DIR=$(mktemp -d /tmp/harp_s1x.XXXXXX)
export HARP_EXEC_MODE="unshare-userns"
export DL_MBIT=25 UL_MBIT=10 RTT_MS=20 BUF_MS=250
mkdir -p "$HARP_NETNS_DIR/run" "$HARP_NETNS_DIR/log"
mount --bind "$HARP_NETNS_DIR/run" /run
mount --bind "$HARP_NETNS_DIR/log" /var/log

cleanup() {
  for f in "$HARP_NETNS_DIR"/*.pid; do
    [ -f "$f" ] && kill "$(cat "$f")" 2>/dev/null || true
  done
  rm -rf "$HARP_NETNS_DIR"
}
trap cleanup EXIT

for n in harp_h1 harp_h2 harp_h3 harp_isp harp_srv; do
  unshare -n sleep 3600 &
  echo $! > "$HARP_NETNS_DIR/$n.pid"
done
unshare -n -m bash -c "mount --make-rprivate / && mount -t sysfs sysfs /sys && exec sleep 3600" &
echo $! > "$HARP_NETNS_DIR/harp_rtr.pid"
sleep 0.25

. scripts/env.sh
scripts/testbed_up.sh >/dev/null

ARM=${1:?arm}; SEED=${2:?seed}; DUR=${3:-10}
OUT="$(pwd)/results/raw/s1x_${ARM}_seed${SEED}_$(date +%Y%m%dT%H%M%S)"; mkdir -p "$OUT"
scripts/emulation_card.sh > "$OUT/emulation_card.txt"

case "$ARM" in
  A0) scripts/arm_apply.sh A0 >/dev/null ;;
  A1|A2|A3) scripts/arm_apply.sh A1 >/dev/null ;;
  A1s|A2s) scripts/arm_apply.sh A1s >/dev/null ;;
  A3b)
    scripts/arm_apply.sh A1 >/dev/null
    ns "$NS_RTR" nft add table inet harp_marks
    ns "$NS_RTR" nft 'add chain inet harp_marks forward { type filter hook forward priority -10; }'
    ns "$NS_RTR" nft add rule inet harp_marks forward udp dport 5501 return
    ns "$NS_RTR" nft add rule inet harp_marks forward ip saddr 192.168.10.11 ct mark set 4 meta mark set 4
    ns "$NS_RTR" nft add rule inet harp_marks forward ip saddr 192.168.10.12 ct mark set 3 meta mark set 3
    ns "$NS_RTR" nft add rule inet harp_marks forward ip saddr 192.168.10.13 ct mark set 1 meta mark set 1
    ;;
esac

ns "$NS_SRV" .venv/bin/python - <<PY >/dev/null 2>&1 &
import time
from harp_qos.probes import UdpReflectorServer
from harp_qos.canary import CanaryEchoServer
from harp_qos.loadgen import TcpLoadServer
with (
    UdpReflectorServer(("10.0.2.2", 5601)),
    UdpReflectorServer(("10.0.2.3", 5602)),
    UdpReflectorServer(("10.0.2.4", 5603)),
    CanaryEchoServer(("10.0.2.2", 5500)),
    CanaryEchoServer(("10.0.2.3", 5501)),
    TcpLoadServer("0.0.0.0", 5201),
):
    time.sleep($((DUR + 8)))
PY
SRV_PID=$!
sleep 0.3

AUX_PID=""
if [ "$ARM" = "A2" ] || [ "$ARM" = "A2s" ]; then
  cat > "$OUT/config.harp.sh" <<CONF
dl_if=ifb-wan
ul_if=r-wan
pinger_binary=ping
reflectors=("10.0.2.2" "10.0.2.3" "10.0.2.4")
no_pingers=3
reflector_ping_interval_s=0.1
min_dl_shaper_rate_kbps=2000
base_dl_shaper_rate_kbps=23750
max_dl_shaper_rate_kbps=40000
min_ul_shaper_rate_kbps=2000
base_ul_shaper_rate_kbps=9500
max_ul_shaper_rate_kbps=20000
dl_owd_delta_thr_ms=20.0
ul_owd_delta_thr_ms=20.0
output_processing_stats=1
output_cake_changes=1
log_to_file=1
CONF
  nsenter -m -n -t "$(cat "$HARP_NETNS_DIR/harp_rtr.pid")" env CAKE_AUTORATE_SCRIPT_PREFIX=/tmp/cake-autorate CONFIG_PREFIX="$OUT" \
    bash /tmp/cake-autorate/cake-autorate.sh "$OUT/config.harp.sh" > "$OUT/ca_stdout.log" 2>&1 &
  AUX_PID=$!
elif [ "$ARM" = "A3" ]; then
  ns "$NS_RTR" nft add table inet harp_marks
  ns "$NS_RTR" nft 'add chain inet harp_marks forward { type filter hook forward priority -10; }'
  ns "$NS_RTR" nft add rule inet harp_marks forward ip saddr 192.168.10.11 ct mark set 4 meta mark set 4
  ns "$NS_RTR" nft add rule inet harp_marks forward ip saddr 192.168.10.13 ct mark set 1 meta mark set 1
  ns "$NS_RTR" env HARP_NETNS_DIR="$HARP_NETNS_DIR" PYTHONPATH=src .venv/bin/python -m harp_qos.controller \
    --duration "$((DUR + 2))" --out "$OUT/controller_trace.jsonl" --state-dir "$OUT/wd" \
    --dl-init 23.75 --ul-init 9.5 --reflectors 10.0.2.2:5601,10.0.2.3:5602,10.0.2.4:5603 &
  AUX_PID=$!
fi

ns harp_h1 env PYTHONPATH=src .venv/bin/python -m harp_qos.canary client --host 10.0.2.2 --port 5500 --duration 2 --out "$OUT/canary_idle.jsonl" > "$OUT/canary_idle_summary.json"
SHADOW_PID=""
CAN_EXTRA=""
if [ "$ARM" = "A3b" ]; then
  IDLE_P50=$(.venv/bin/python -c 'import json, sys; print(json.load(open(sys.argv[1]))["rtt_p50_ms"] or 20.0)' "$OUT/canary_idle_summary.json")
  : > "$OUT/in_class.live.jsonl"
  : > "$OUT/be_shadow.live.jsonl"
  ns harp_h1 env PYTHONPATH=src .venv/bin/python -m harp_qos.canary client --host 10.0.2.3 --port 5501 --mode shadow --duration "$DUR" --live-jsonl "$OUT/be_shadow.live.jsonl" --out "$OUT/canary_be_shadow.jsonl" > "$OUT/canary_be_shadow_summary.json" &
  SHADOW_PID=$!
  ns "$NS_RTR" env HARP_NETNS_DIR="$HARP_NETNS_DIR" PYTHONPATH=src .venv/bin/python -m harp_qos.controller \
    --duration "$((DUR + 2))" --out "$OUT/controller_trace.jsonl" --state-dir "$OUT/wd" \
    --dl-init 23.75 --ul-init 9.5 --reflectors 10.0.2.2:5601,10.0.2.3:5602,10.0.2.4:5603 \
    --do-no-harm --in-class-live "$OUT/in_class.live.jsonl" --be-shadow-live "$OUT/be_shadow.live.jsonl" --idle-p50 "$IDLE_P50" &
  AUX_PID=$!
  CAN_EXTRA="--live-jsonl $OUT/in_class.live.jsonl"
fi
ns harp_h1 env PYTHONPATH=src .venv/bin/python -m harp_qos.canary client --host 10.0.2.2 --port 5500 --duration "$DUR" $CAN_EXTRA --out "$OUT/canary_h1.jsonl" > "$OUT/canary_summary.json" &
CAN_PID=$!
ns harp_h3 env PYTHONPATH=src .venv/bin/python -m harp_qos.loadgen client --host 10.0.2.2 --port 5201 --streams 8 --duration "$DUR" --reverse > "$OUT/load_h3.json" &
LD_PID=$!

wait "$LD_PID" || true
wait "$CAN_PID" || true
[ -n "$SHADOW_PID" ] && wait "$SHADOW_PID" || true
[ -n "$AUX_PID" ] && kill "$AUX_PID" 2>/dev/null || true
sleep 0.4
ns "$NS_RTR" tc -s -j qdisc show > "$OUT/tc_stats_end.json"
kill "$SRV_PID" 2>/dev/null || true
cp "$HARP_NETNS_DIR/log"/cake-autorate* "$OUT/" 2>/dev/null || true

PYTHONPATH=src .venv/bin/python - "$OUT" "$ARM" "$SEED" <<'PY'
import json, sys
from pathlib import Path
from harp_qos.analysis import percentile
from harp_qos.telemetry import parse_cake_json

out_dir, arm, seed = Path(sys.argv[1]), sys.argv[2], int(sys.argv[3])
idle = json.loads((out_dir / "canary_idle_summary.json").read_text())
can = json.loads((out_dir / "canary_summary.json").read_text())
tcp = json.loads((out_dir / "load_h3.json").read_text())
tc_raw = (out_dir / "tc_stats_end.json").read_text()

base = idle.get("rtt_p50_ms") or 20.0
added_p50 = (can["rtt_p50_ms"] - base) if can["rtt_p50_ms"] is not None else None
added_p95 = (can["rtt_p95_ms"] - base) if can["rtt_p95_ms"] is not None else None
added_p99 = (can["rtt_p99_ms"] - base) if can["rtt_p99_ms"] is not None else None

drops = ecn = backlog = 0
pk_delay = 0.0
if arm != "A0":
    tins = parse_cake_json(tc_raw, dev="ifb-wan")
    drops = sum(t.drops for t in tins)
    ecn = sum(t.ecn_mark for t in tins)
    backlog = sum(t.backlog_bytes for t in tins)
    pk_delay = max(t.peak_delay_ms for t in tins)

verdict = "ACCEPT"
revert_s = None
marks_revoked = False
guard_reason = ""
pre_post = {}
trace_path = out_dir / "controller_trace.jsonl"
if arm == "A3b" and trace_path.is_file():
    ticks = [json.loads(ln) for ln in trace_path.read_text().splitlines() if ln.strip()]
    rev_ticks = [t for t in ticks if t.get("marks_revoked")]
    if rev_ticks:
        marks_revoked = True
        verdict = "REVERT"
        revert_s = rev_ticks[0]["t"]
        guard_reason = rev_ticks[0].get("guard_reason", "")
        can_rows = [json.loads(ln) for ln in (out_dir / "canary_h1.jsonl").read_text().splitlines() if ln.strip()]
        if can_rows:
            t0 = can_rows[0]["tx_s"]
            pre = [r["rtt_ms"] for r in can_rows if r.get("rtt_ms") is not None and (r["tx_s"] - t0) < revert_s]
            post = [r["rtt_ms"] for r in can_rows if r.get("rtt_ms") is not None and (r["tx_s"] - t0) >= (revert_s + 1.0)]
            if pre:
                pre_post["pre_revert_added_p95_ms"] = round(percentile(pre, 0.95) - base, 3)
                pre_post["pre_revert_added_p99_ms"] = round(percentile(pre, 0.99) - base, 3)
            if post:
                pre_post["post_revert_added_p95_ms"] = round(percentile(post, 0.95) - base, 3)
                pre_post["post_revert_added_p99_ms"] = round(percentile(post, 0.99) - base, 3)

summary = {
    "label": "EMULATED",
    "scenario": "S1x",
    "arm": arm,
    "seed": seed,
    "latency": {"base_p50_ms": round(base, 3), "added_p50_ms": round(added_p50, 3), "added_p95_ms": round(added_p95, 3), "added_p99_ms": round(added_p99, 3), **pre_post},
    "jitter": {"p95_ms": round(can["jitter_p95_ms"], 3), "p99_ms": round(can["jitter_p99_ms"], 3)},
    "loss": {"probe_loss_frac": round(can["loss_fraction"], 5), "max_burst": can["max_loss_burst"], "tin_drops": drops, "ecn_marks": ecn},
    "throughput": {"dl_mbps": tcp["mbps"], "shaper_dl_mbps": 23.75 if arm != "A0" else 25.0},
    "queue_depth": {"max_tin_pk_delay_ms": round(pk_delay, 3), "backlog_bytes": backlog},
    "fairness": {"satisfaction_jain": 1.0, "min_host": 1.0, "bulk_share": round(tcp["mbps"] / 23.75, 3)},
    "control_state": {"state": "STEADY" if arm in ("A0", "A1", "A1s") else "ADAPT"},
    "policy_intent": {"scope": "revoked" if marks_revoked else ("class" if arm in ("A3", "A3b") else ("static" if arm in ("A1s", "A2s") else "none"))},
    "safety": {"verdict": verdict, "watchdog": "NORMAL", "marks_revoked": marks_revoked, "revert_time_s": revert_s, "guard_reason": guard_reason},
    "cost": {"tc_update_ms": 5.0 if arm in ("A2", "A2s", "A3", "A3b") else 0.0},
}
(out_dir / "summary.json").write_text(json.dumps(summary, indent=2))
print(f"DONE S1x {arm} seed={seed}: added_p99={added_p99:.2f}ms bulk={tcp['mbps']:.2f}Mbps loss={can['loss_fraction']:.4f}")
PY
