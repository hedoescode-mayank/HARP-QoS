#!/usr/bin/env bash
# Executes one S2 (step) or S2b (LTE/5G random walk) cell inside unshare -r -m -n.
# Usage: unshare -r -m -n bash scripts/run_s2_cell.sh SCENARIO ARM SEED [DUR] [DOWN_T] [UP_T]
#   SCENARIO: S2 | S2b
#   ARM:      A1 | A2 | A3 | A3b
set -euo pipefail
export PATH="/usr/sbin:/sbin:$PATH"
mount --make-rprivate /
export HARP_NETNS_DIR=$(mktemp -d /tmp/harp_s2.XXXXXX)
export HARP_EXEC_MODE="unshare-userns"
export DL_MBIT=100 UL_MBIT=20 RTT_MS=20 BUF_MS=250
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

SCEN=${1:?S2|S2b}
ARM=${2:?arm}
SEED=${3:?seed}
if [ "$SCEN" = "S2" ]; then
  DUR=${4:-300}; DOWN_T=${5:-60}; UP_T=${6:-180}
else
  DUR=${4:-180}; DOWN_T=0; UP_T=0
fi

OUT="$(pwd)/results/raw/${SCEN,,}_${ARM}_seed${SEED}_$(date +%Y%m%dT%H%M%S)"
mkdir -p "$OUT"
scripts/emulation_card.sh > "$OUT/emulation_card.txt"

case "$ARM" in
  A1|A2) scripts/arm_apply.sh A1 >/dev/null ;;
  A3)
    scripts/arm_apply.sh A1 >/dev/null
    # Voice mark only on h1 call + Bulk on h3? Keep pre-R2 A3 vs post-R2 A3b distinction clear:
    # A3 uses class-scoped marks (h1=4, h3=1); A3b adds DoNoHarmGuard dual-canary protection.
    ns "$NS_RTR" nft add table inet harp_marks
    ns "$NS_RTR" nft 'add chain inet harp_marks forward { type filter hook forward priority -10; }'
    ns "$NS_RTR" nft add rule inet harp_marks forward ip saddr 192.168.10.11 ct mark set 4 meta mark set 4
    ns "$NS_RTR" nft add rule inet harp_marks forward ip saddr 192.168.10.13 ct mark set 1 meta mark set 1
    ;;
  A3b)
    scripts/arm_apply.sh A1 >/dev/null
    ns "$NS_RTR" nft add table inet harp_marks
    ns "$NS_RTR" nft 'add chain inet harp_marks forward { type filter hook forward priority -10; }'
    ns "$NS_RTR" nft add rule inet harp_marks forward udp dport 5501 return
    ns "$NS_RTR" nft add rule inet harp_marks forward ip saddr 192.168.10.11 ct mark set 4 meta mark set 4
    ns "$NS_RTR" nft add rule inet harp_marks forward ip saddr 192.168.10.13 ct mark set 1 meta mark set 1
    ;;
  *) echo "Unsupported ARM=$ARM (expected A1|A2|A3|A3b)" >&2; exit 2 ;;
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
    time.sleep($((DUR + 12)))
PY
SRV_PID=$!
sleep 0.3

ns harp_h1 env PYTHONPATH=src .venv/bin/python -m harp_qos.canary client --host 10.0.2.2 --port 5500 --duration 2 --out "$OUT/canary_idle.jsonl" > "$OUT/canary_idle_summary.json"
IDLE_P50=$(.venv/bin/python -c 'import json, sys; print(json.load(open(sys.argv[1]))["rtt_p50_ms"] or 20.0)' "$OUT/canary_idle_summary.json")

AUX_PID=""
SHADOW_PID=""
CAN_EXTRA=""
if [ "$ARM" = "A2" ]; then
  cat > "$OUT/config.harp.sh" <<CONF
dl_if=ifb-wan
ul_if=r-wan
pinger_binary=ping
reflectors=("10.0.2.2" "10.0.2.3" "10.0.2.4")
no_pingers=3
reflector_ping_interval_s=0.1
min_dl_shaper_rate_kbps=2000
base_dl_shaper_rate_kbps=95000
max_dl_shaper_rate_kbps=150000
min_ul_shaper_rate_kbps=2000
base_ul_shaper_rate_kbps=19000
max_ul_shaper_rate_kbps=50000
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
  ns "$NS_RTR" env HARP_NETNS_DIR="$HARP_NETNS_DIR" PYTHONPATH=src .venv/bin/python -m harp_qos.controller \
    --duration "$DUR" --out "$OUT/controller_trace.jsonl" --state-dir "$OUT/wd" \
    --dl-init 95.0 --ul-init 19.0 --reflectors 10.0.2.2:5601,10.0.2.3:5602,10.0.2.4:5603 &
  AUX_PID=$!
elif [ "$ARM" = "A3b" ]; then
  : > "$OUT/in_class.live.jsonl"
  : > "$OUT/be_shadow.live.jsonl"
  ns harp_h1 env PYTHONPATH=src .venv/bin/python -m harp_qos.canary client --host 10.0.2.3 --port 5501 --mode shadow --duration "$DUR" --live-jsonl "$OUT/be_shadow.live.jsonl" --out "$OUT/canary_be_shadow.jsonl" > "$OUT/canary_be_shadow_summary.json" &
  SHADOW_PID=$!
  ns "$NS_RTR" env HARP_NETNS_DIR="$HARP_NETNS_DIR" PYTHONPATH=src .venv/bin/python -m harp_qos.controller \
    --duration "$DUR" --out "$OUT/controller_trace.jsonl" --state-dir "$OUT/wd" \
    --dl-init 95.0 --ul-init 19.0 --reflectors 10.0.2.2:5601,10.0.2.3:5602,10.0.2.4:5603 \
    --do-no-harm --in-class-live "$OUT/in_class.live.jsonl" --be-shadow-live "$OUT/be_shadow.live.jsonl" --idle-p50 "$IDLE_P50" &
  AUX_PID=$!
  CAN_EXTRA="--live-jsonl $OUT/in_class.live.jsonl"
fi

# Start capacity schedule actor inside harp_isp
.venv/bin/python - "$SCEN" "$SEED" "$DUR" "$DOWN_T" "$UP_T" "$OUT/trace_schedule.jsonl" <<'PY' &
import json, random, subprocess, sys, time, os
from pathlib import Path

scen, seed, dur, down_t, up_t = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
sched_out = Path(sys.argv[6])
isp_pid = (Path(os.environ["HARP_NETNS_DIR"]) / "harp_isp.pid").read_text().strip()

def set_cap(dl_mbit: float, ul_mbit: float) -> None:
    dl_lim = max(16000, int(dl_mbit * 1_000_000 / 8 * 0.25))
    dl_bst = max(4000, int(dl_mbit * 1_000_000 / 8 / 125))
    ul_lim = max(16000, int(ul_mbit * 1_000_000 / 8 * 0.25))
    ul_bst = max(4000, int(ul_mbit * 1_000_000 / 8 / 125))
    subprocess.run(["nsenter", "-n", "-t", isp_pid, "tc", "qdisc", "change", "dev", "i-rtr", "parent", "1:", "handle", "2:", "tbf", "rate", f"{dl_mbit:.2f}mbit", "burst", str(dl_bst), "limit", str(dl_lim)], check=True)
    subprocess.run(["nsenter", "-n", "-t", isp_pid, "tc", "qdisc", "change", "dev", "i-srv", "parent", "1:", "handle", "2:", "tbf", "rate", f"{ul_mbit:.2f}mbit", "burst", str(ul_bst), "limit", str(ul_lim)], check=True)

t0 = time.monotonic()
records = [{"t": 0.0, "dl_mbit": 100.0 if scen == "S2" else 60.0, "ul_mbit": 20.0}]
if scen == "S2":
    set_cap(100.0, 20.0)
    while (time.monotonic() - t0) < down_t:
        time.sleep(0.1)
    set_cap(20.0, 10.0)
    records.append({"t": round(time.monotonic() - t0, 3), "dl_mbit": 20.0, "ul_mbit": 10.0})
    while (time.monotonic() - t0) < up_t:
        time.sleep(0.1)
    set_cap(100.0, 20.0)
    records.append({"t": round(time.monotonic() - t0, 3), "dl_mbit": 100.0, "ul_mbit": 20.0})
else:
    rng = random.Random(f"S2b:{seed}")
    dl = 60.0
    set_cap(dl, 20.0)
    next_step = 5.0
    while next_step < dur:
        while (time.monotonic() - t0) < next_step:
            time.sleep(0.1)
        dl = max(20.0, min(100.0, round(dl + rng.choice([-25.0, -15.0, -10.0, 10.0, 15.0, 25.0]), 1)))
        ul = round(max(8.0, min(25.0, dl * 0.25)), 1)
        set_cap(dl, ul)
        records.append({"t": round(time.monotonic() - t0, 3), "dl_mbit": dl, "ul_mbit": ul})
        next_step += 5.0

sched_out.write_text("\n".join(json.dumps(r) for r in records) + "\n")
PY
SCHED_PID=$!

ns harp_h1 env PYTHONPATH=src .venv/bin/python -m harp_qos.canary client --host 10.0.2.2 --port 5500 --duration "$DUR" $CAN_EXTRA --out "$OUT/canary_h1.jsonl" > "$OUT/canary_summary.json" &
CAN_PID=$!
ns harp_h3 env PYTHONPATH=src .venv/bin/python -m harp_qos.loadgen client --host 10.0.2.2 --port 5201 --streams 2 --duration "$DUR" --reverse > "$OUT/load_h3.json" &
LD_PID=$!

wait "$LD_PID" || true
wait "$CAN_PID" || true
wait "$SCHED_PID" || true
[ -n "$SHADOW_PID" ] && wait "$SHADOW_PID" || true
[ -n "$AUX_PID" ] && { kill "$AUX_PID" 2>/dev/null || true; wait "$AUX_PID" 2>/dev/null || true; }
sleep 0.4
ns "$NS_RTR" tc -s -j qdisc show > "$OUT/tc_stats_end.json"
kill "$SRV_PID" 2>/dev/null || true
cp "$HARP_NETNS_DIR/log"/cake-autorate* "$OUT/" 2>/dev/null || true

PYTHONPATH=src .venv/bin/python - "$OUT" "$SCEN" "$ARM" "$SEED" "$DUR" "$DOWN_T" "$UP_T" <<'PY'
import json, re, sys
from pathlib import Path
from datetime import datetime
from harp_qos.analysis import percentile

out_dir = Path(sys.argv[1])
scen, arm, seed = sys.argv[2], sys.argv[3], int(sys.argv[4])
dur, down_t, up_t = int(sys.argv[5]), int(sys.argv[6]), int(sys.argv[7])

idle = json.loads((out_dir / "canary_idle_summary.json").read_text())
can = json.loads((out_dir / "canary_summary.json").read_text())
tcp = json.loads((out_dir / "load_h3.json").read_text())
sched = [json.loads(l) for l in (out_dir / "trace_schedule.jsonl").read_text().splitlines() if l.strip()]
base = idle.get("rtt_p50_ms") or 20.0

# Extract (t_rel, dl_rate_mbps) trajectory uniformly for A1, A2, A3, A3b
rates: list[tuple[float, float]] = []
marks_revoked = False
revert_t = None
if arm == "A1":
    rates = [(float(sec), 95.0) for sec in range(dur + 1)]
elif arm == "A2":
    log_p = out_dir / "cake-autorate.harp.log"
    if log_p.is_file():
        t_ref = None
        for line in log_p.read_text(errors="ignore").splitlines():
            if line.startswith("SHAPER;"):
                m = re.search(r"ifb-wan.*?bandwidth\s+(\d+)Kbit", line)
                if m:
                    parts = line.split(";")
                    try:
                        t_ep = float(parts[2].strip())
                        if t_ref is None:
                            t_ref = t_ep
                        rates.append((t_ep - t_ref, int(m.group(1)) / 1000.0))
                    except (ValueError, IndexError):
                        pass
            elif line.startswith("DATA;"):
                parts = line.split(";")
                if len(parts) >= 30:
                    try:
                        t_ep = float(parts[2].strip())
                        if t_ref is None:
                            t_ref = t_ep
                        dl_k = float(parts[-2].strip())
                        rates.append((t_ep - t_ref, dl_k / 1000.0))
                    except ValueError:
                        pass
        rates.sort(key=lambda item: item[0])
elif (out_dir / "controller_trace.jsonl").is_file():
    ticks = [json.loads(l) for l in (out_dir / "controller_trace.jsonl").read_text().splitlines() if l.strip()]
    rates = [(t["t"], t["dl_rate_mbps"]) for t in ticks]
    revs = [t for t in ticks if t.get("marks_revoked")]
    if revs:
        marks_revoked = True
        revert_t = revs[0]["t"]

# Compute theoretical capacity integral & S2 transition metrics
def cap_at(t: float) -> float:
    cur = sched[0]["dl_mbit"]
    for s in sched:
        if s["t"] <= t:
            cur = s["dl_mbit"]
    return cur

mean_cap = 0.0
for sec in range(dur):
    mean_cap += cap_at(sec + 0.5)
mean_cap /= dur

down_enter_s = down_stay2s_s = up_90_s = None
overshoot_s = 0.0
undershoot_mbit_s = 0.0
if rates:
    for idx in range(len(rates) - 1):
        t_i, r_i = rates[idx]
        t_next = min(float(dur), rates[idx + 1][0])
        dt = max(0.0, t_next - t_i)
        c = cap_at(t_i)
        if r_i > c * 1.01:
            overshoot_s += dt
        if r_i < 0.90 * (0.95 * c):
            undershoot_mbit_s += (0.90 * (0.95 * c) - r_i) * dt

    if scen == "S2":
        r_lo_star = 0.95 * 20.0  # 19.0
        r_hi_star = 0.95 * 100.0  # 95.0
        for i, (t, r) in enumerate(rates):
            if down_t <= t < up_t and abs(r - r_lo_star) / r_lo_star <= 0.10:
                if down_enter_s is None:
                    down_enter_s = round(t - down_t, 2)
                win = [rr for tt, rr in rates[i:] if t <= tt <= t + 2.0]
                if win and all(abs(rr - r_lo_star) / r_lo_star <= 0.10 for rr in win) and (rates[-1][0] >= t + 1.9 or win[-1] == rates[-1][1]):
                    if down_stay2s_s is None:
                        down_stay2s_s = round(t - down_t, 2)
            if t >= up_t and r >= 0.90 * r_hi_star and up_90_s is None and arm != "A1":
                up_90_s = round(t - up_t, 2)

# Integrated excess delay (mean excess ms * dur -> ms*s)
can_rows = [json.loads(l) for l in (out_dir / "canary_h1.jsonl").read_text().splitlines() if l.strip()]
rtts = [r["rtt_ms"] for r in can_rows if r.get("rtt_ms") is not None]
mean_excess_ms = (sum(max(0.0, x - base) for x in rtts) / len(rtts)) if rtts else 0.0
integrated_excess_ms_s = mean_excess_ms * dur

summary = {
    "label": "EMULATED",
    "scenario": scen,
    "arm": arm,
    "seed": seed,
    "duration_s": dur,
    "latency": {
        "base_p50_ms": round(base, 3),
        "canary_p50_ms": round(can["rtt_p50_ms"], 3),
        "canary_p95_ms": round(can["rtt_p95_ms"], 3),
        "canary_p99_ms": round(can["rtt_p99_ms"], 3),
        "added_p50_ms": round(can["rtt_p50_ms"] - base, 3),
        "added_p95_ms": round(can["rtt_p95_ms"] - base, 3),
        "added_p99_ms": round(can["rtt_p99_ms"] - base, 3),
        "mean_excess_delay_ms": round(mean_excess_ms, 3),
        "integrated_excess_delay_ms_s": round(integrated_excess_ms_s, 1),
    },
    "loss": {"loss_pct": round(can["loss_fraction"] * 100.0, 4), "max_burst": can["max_loss_burst"]},
    "throughput": {
        "dl_mbps": round(tcp["mbps"], 3),
        "mean_cap_mbps": round(mean_cap, 3),
        "utilisation": round(tcp["mbps"] / mean_cap, 4),
    },
    "control": {
        "down_enter_s": down_enter_s,
        "down_stay2s_s": down_stay2s_s,
        "up_to_90pct_r_star_s": up_90_s,
        "overshoot_s": round(overshoot_s, 2),
        "undershoot_lost_goodput_mbit_s": round(undershoot_mbit_s, 2),
    },
    "safety": {"marks_revoked": marks_revoked, "revert_time_s": revert_t},
}
(out_dir / "summary.json").write_text(json.dumps(summary, indent=2))
print(
    f"DONE {scen} {arm} seed={seed}: goodput={tcp['mbps']:.2f}M util={summary['throughput']['utilisation']:.2f} "
    f"down2s={down_stay2s_s}s up90={up_90_s}s ovs={overshoot_s:.1f}s us={undershoot_mbit_s:.1f}M*s "
    f"ap99={summary['latency']['added_p99_ms']:.1f}ms ex_int={integrated_excess_ms_s:.0f}ms*s loss={summary['loss']['loss_pct']:.2f}% rev={marks_revoked}"
)
PY
