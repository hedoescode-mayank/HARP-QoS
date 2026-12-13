#!/usr/bin/env bash
# Exploratory EMULATED VM x86_64 CPU & memory overhead benchmark (A1 vs A3 vs A3b, seeds 1..5).
# Reads real Linux /proc/<pid>/stat (utime+stime+cutime+cstime) & VmHWM RSS across S1x 12s loaded runs.
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="/usr/sbin:/sbin:$PATH"
[ -d .venv ] && . .venv/bin/activate

SEEDS=(1 2 3 4 5)
DUR=12

run_one_cpu_cell() {
  local arm="$1" seed="$2"
  unshare -r -m -n bash -s -- "$arm" "$seed" "$DUR" <<'INNER'
set -euo pipefail
export PATH="/usr/sbin:/sbin:$PATH"
mount --make-rprivate /
export HARP_NETNS_DIR=$(mktemp -d /tmp/harp_cpu.XXXXXX)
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

ARM=$1; SEED=$2; DUR=$3
OUT="$(pwd)/results/raw/cpu_${ARM}_seed${SEED}_$(date +%Y%m%dT%H%M%S)"
mkdir -p "$OUT"
scripts/emulation_card.sh > "$OUT/emulation_card.txt"

case "$ARM" in
  A1) scripts/arm_apply.sh A1 >/dev/null ;;
  A3|A3b)
    scripts/arm_apply.sh A1 >/dev/null
    ns "$NS_RTR" nft add table inet harp_marks
    ns "$NS_RTR" nft 'add chain inet harp_marks forward { type filter hook forward priority -10; }'
    [ "$ARM" = "A3b" ] && ns "$NS_RTR" nft add rule inet harp_marks forward udp dport 5501 return
    ns "$NS_RTR" nft add rule inet harp_marks forward ip saddr 192.168.10.11 ct mark set 4 meta mark set 4
    ns "$NS_RTR" nft add rule inet harp_marks forward ip saddr 192.168.10.13 ct mark set 1 meta mark set 1
    ;;
esac

ns "$NS_SRV" env PYTHONPATH=src "$HARP_PY" - <<PY >/dev/null 2>&1 &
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

ns harp_h1 env PYTHONPATH=src "$HARP_PY" -m harp_qos.canary client --host 10.0.2.2 --port 5500 --duration 2 --out "$OUT/canary_idle.jsonl" > "$OUT/canary_idle_summary.json"
IDLE_P50=$("$HARP_PY" -c 'import json, sys; print(json.load(open(sys.argv[1]))["rtt_p50_ms"] or 20.0)' "$OUT/canary_idle_summary.json")

SHADOW_PID=""
CAN_EXTRA=""
if [ "$ARM" = "A3b" ]; then
  : > "$OUT/in_class.live.jsonl"
  : > "$OUT/be_shadow.live.jsonl"
  ns harp_h1 env PYTHONPATH=src "$HARP_PY" -m harp_qos.canary client --host 10.0.2.3 --port 5501 --mode shadow --duration "$DUR" --live-jsonl "$OUT/be_shadow.live.jsonl" --out "$OUT/be_shadow.jsonl" > "$OUT/be_shadow_summary.json" &
  SHADOW_PID=$!
  CAN_EXTRA="--live-jsonl $OUT/in_class.live.jsonl"
fi

# Run controller (or idle monitor for A1) under a tiny Python /proc resource wrapper using getrusage(RUSAGE_CHILDREN)
"$HARP_PY" - "$ARM" "$DUR" "$OUT" "$NS_RTR" "$HARP_NETNS_DIR" "$IDLE_P50" "$HARP_PY" <<'PY' &
import json, os, resource, subprocess, sys, time
from pathlib import Path

arm, dur_s, out_dir, ns_rtr, netns_dir, idle_p50, py_bin = sys.argv[1], int(sys.argv[2]), Path(sys.argv[3]), sys.argv[4], sys.argv[5], sys.argv[6], sys.argv[7]
env = os.environ.copy()
env["PYTHONPATH"] = "src"
env["HARP_NETNS_DIR"] = netns_dir

t0 = time.monotonic()
if arm == "A1":
    # Baseline: no adaptive controller running; just wait for loaded window
    time.sleep(dur_s)
    elapsed = time.monotonic() - t0
    metrics = {"controller_cpu_s": 0.0, "controller_cpu_pct": 0.0, "peak_rss_mib": 0.0, "elapsed_s": round(elapsed, 3)}
else:
    rtr_pid = Path(netns_dir, "harp_rtr.pid").read_text().strip()
    cmd = [
        "nsenter", "-n", "-t", rtr_pid,
        py_bin, "-m", "harp_qos.controller",
        "--duration", str(dur_s), "--out", str(out_dir / "controller_trace.jsonl"),
        "--state-dir", str(out_dir / "wd"), "--dl-init", "23.75", "--ul-init", "9.5",
        "--reflectors", "10.0.2.2:5601,10.0.2.3:5602,10.0.2.4:5603",
    ]
    if arm == "A3b":
        cmd += ["--do-no-harm", "--in-class-live", str(out_dir / "in_class.live.jsonl"), "--be-shadow-live", str(out_dir / "be_shadow.live.jsonl"), "--idle-p50", idle_p50]
    p = subprocess.Popen(cmd, env=env)
    p.wait()
    elapsed = time.monotonic() - t0
    ru = resource.getrusage(resource.RUSAGE_CHILDREN)
    cpu_s = float(ru.ru_utime + ru.ru_stime)
    rss_mib = float(ru.ru_maxrss) / 1024.0
    metrics = {
        "controller_cpu_s": round(cpu_s, 4),
        "controller_cpu_pct": round((cpu_s / max(elapsed, 0.1)) * 100.0, 2),
        "peak_rss_mib": round(rss_mib, 2),
        "elapsed_s": round(elapsed, 3),
    }
(out_dir / "proc_cost.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
PY
CTL_WRAPPER_PID=$!

ns harp_h1 env PYTHONPATH=src "$HARP_PY" -m harp_qos.canary client --host 10.0.2.2 --port 5500 --duration "$DUR" $CAN_EXTRA --out "$OUT/canary_h1.jsonl" > "$OUT/canary_summary.json" &
CAN_PID=$!
ns harp_h3 env PYTHONPATH=src "$HARP_PY" -m harp_qos.loadgen client --host 10.0.2.2 --port 5201 --streams 8 --duration "$DUR" --reverse > "$OUT/load_h3.json" &
LD_PID=$!

wait "$CAN_PID" "$LD_PID" || true
[ -n "$SHADOW_PID" ] && wait "$SHADOW_PID" || true
wait "$CTL_WRAPPER_PID" || true
kill "$SRV_PID" 2>/dev/null || true

PYTHONPATH=src "$HARP_PY" - "$OUT" "$ARM" "$SEED" <<'PY'
import json, sys
from pathlib import Path
d, arm, seed = Path(sys.argv[1]), sys.argv[2], int(sys.argv[3])
idle = json.loads((d / "canary_idle_summary.json").read_text())["rtt_p50_ms"] or 20.0
can = json.loads((d / "canary_summary.json").read_text())
ld = json.loads((d / "load_h3.json").read_text())["mbps"]
cost = json.loads((d / "proc_cost.json").read_text())
revs = []
if (d / "controller_trace.jsonl").is_file():
    revs = [json.loads(l)["t"] for l in (d / "controller_trace.jsonl").read_text().splitlines() if l.strip() and json.loads(l).get("marks_revoked")]
summary = {
    "label": "EMULATED",
    "scenario": "CPU-cost",
    "arm": arm,
    "seed": seed,
    "latency": {"added_p50_ms": round(can["rtt_p50_ms"] - idle, 2), "added_p95_ms": round(can["rtt_p95_ms"] - idle, 2), "added_p99_ms": round(can["rtt_p99_ms"] - idle, 2)},
    "throughput": {"dl_mbps": round(ld, 2)},
    "loss": {"probe_loss_frac": can["loss_fraction"]},
    "safety": {"marks_revoked": bool(revs), "verdict": "REVERT" if revs else "ACCEPT"},
    "cost": {"cpu_pct": cost["controller_cpu_pct"], "cpu_s": cost["controller_cpu_s"], "peak_rss_mib": cost["peak_rss_mib"], "elapsed_s": cost["elapsed_s"]},
}
(d / "summary.json").write_text(json.dumps(summary, indent=2))
print(f"DONE CPU {arm} seed={seed}: cpu={cost['controller_cpu_pct']}% rss={cost['peak_rss_mib']}MiB ap99={summary['latency']['added_p99_ms']}ms bulk={ld:.2f}M")
PY
INNER
}

for seed in "${SEEDS[@]}"; do
  ARMS=$(.venv/bin/python - "$seed" <<'PY'
import random, sys
arms = ["A1", "A3", "A3b"]
random.Random(f"CPU:{sys.argv[1]}").shuffle(arms)
print(" ".join(arms))
PY
)
  echo "=== CPU Benchmark Seed $seed: $ARMS ==="
  for arm in $ARMS; do
    run_one_cpu_cell "$arm" "$seed"
  done
done
