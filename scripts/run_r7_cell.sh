#!/usr/bin/env bash
# Runs one R7 test inside unshare -r -m -n:
#   S3lite <A0|A1|A1s|A3b> [SEED] [DUR]
#   ABL    <full|no_verifier|no_lease> [SEED] [DUR]
#   S6     <A0|A1|A3b> [SEED] [DUR]
set -euo pipefail
export PATH="/usr/sbin:/sbin:$PATH"
mount --make-rprivate /
export HARP_NETNS_DIR=$(mktemp -d /tmp/harp_r7.XXXXXX)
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

KIND=${1:?S3lite|ABL|S6}
VARIANT=${2:?variant}
SEED=${3:-1}
DUR=${4:-15}

OUT="$(pwd)/results/raw/r7_${KIND,,}_${VARIANT}_seed${SEED}_$(date +%Y%m%dT%H%M%S)"
mkdir -p "$OUT"
scripts/emulation_card.sh > "$OUT/emulation_card.txt"

if [ "$KIND" = "S3lite" ]; then
  # Add 4th LAN host harp_h4 (192.168.10.14/24) so all 3 ABR clients + updater have separate IPs
  unshare -n sleep 3600 &
  H4_PID=$!
  echo "$H4_PID" > "$HARP_NETNS_DIR/harp_h4.pid"
  sleep 0.1
  add_h4() {
    ns "$NS_RTR" ip link add veth-h4 type veth peer name h4-eth0
    ns "$NS_RTR" ip link set veth-h4 master br-lan up
    ns "$NS_RTR" ip link set h4-eth0 netns "$H4_PID"
    nsenter -n -t "$H4_PID" ip link set lo up
    nsenter -n -t "$H4_PID" ip link set h4-eth0 up
    nsenter -n -t "$H4_PID" ip addr add 192.168.10.14/24 dev h4-eth0
    nsenter -n -t "$H4_PID" ip route add default via 192.168.10.1
  }
  add_h4

  case "$VARIANT" in
    A0) scripts/arm_apply.sh A0 >/dev/null ;;
    A1) scripts/arm_apply.sh A1 >/dev/null ;;
    A1s) scripts/arm_apply.sh A1s >/dev/null ;;
    A3b)
      scripts/arm_apply.sh A1 >/dev/null
      ns "$NS_RTR" nft add table inet harp_marks
      ns "$NS_RTR" nft 'add chain inet harp_marks forward { type filter hook forward priority -10; }'
      ns "$NS_RTR" nft add rule inet harp_marks forward udp dport 5501 return
      ns "$NS_RTR" nft add rule inet harp_marks forward ip saddr 192.168.10.11 udp dport 5500 ct mark set 4 meta mark set 4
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
    time.sleep($((DUR + 10)))
PY
  SRV_PID=$!
  sleep 0.3

  ns harp_h1 env PYTHONPATH=src .venv/bin/python -m harp_qos.canary client --host 10.0.2.2 --port 5500 --mode gamer --duration 2 --out "$OUT/gamer_idle.jsonl" > "$OUT/gamer_idle_summary.json"
  IDLE_P50=$(.venv/bin/python -c 'import json,sys; print(json.load(open(sys.argv[1]))["rtt_p50_ms"] or 20.0)' "$OUT/gamer_idle_summary.json")

  AUX_PID="" SHADOW_PID="" CAN_EXTRA=""
  if [ "$VARIANT" = "A3b" ]; then
    : > "$OUT/in_class.live.jsonl"
    : > "$OUT/be_shadow.live.jsonl"
    ns harp_h1 env PYTHONPATH=src .venv/bin/python -m harp_qos.canary client --host 10.0.2.3 --port 5501 --mode shadow --duration "$DUR" --live-jsonl "$OUT/be_shadow.live.jsonl" --out "$OUT/be_shadow.jsonl" > "$OUT/be_shadow_summary.json" &
    SHADOW_PID=$!
    ns "$NS_RTR" env HARP_NETNS_DIR="$HARP_NETNS_DIR" PYTHONPATH=src .venv/bin/python -m harp_qos.controller \
      --duration "$DUR" --out "$OUT/controller_trace.jsonl" --state-dir "$OUT/wd" \
      --dl-init 23.75 --ul-init 9.5 --reflectors 10.0.2.2:5601,10.0.2.3:5602,10.0.2.4:5603 \
      --do-no-harm --in-class-live "$OUT/in_class.live.jsonl" --be-shadow-live "$OUT/be_shadow.live.jsonl" --idle-p50 "$IDLE_P50" &
    AUX_PID=$!
    CAN_EXTRA="--live-jsonl $OUT/in_class.live.jsonl"
  fi

  ns harp_h1 env PYTHONPATH=src .venv/bin/python -m harp_qos.canary client --host 10.0.2.2 --port 5500 --mode gamer --duration "$DUR" $CAN_EXTRA --out "$OUT/gamer_h1.jsonl" > "$OUT/gamer_summary.json" &
  P_GM=$!
  ns harp_h1 env PYTHONPATH=src .venv/bin/python -m harp_qos.loadgen client --host 10.0.2.2 --port 5201 --streams 1 --duration "$DUR" --reverse --max-mbps 3.0 > "$OUT/abr1_3m.json" &
  P_A1=$!
  ns harp_h2 env PYTHONPATH=src .venv/bin/python -m harp_qos.loadgen client --host 10.0.2.2 --port 5201 --streams 1 --duration "$DUR" --reverse --max-mbps 6.0 > "$OUT/abr2_6m.json" &
  P_A2=$!
  nsenter -n -t "$H4_PID" env PYTHONPATH=src .venv/bin/python -m harp_qos.loadgen client --host 10.0.2.2 --port 5201 --streams 2 --duration "$DUR" --reverse --max-mbps 12.0 > "$OUT/abr3_12m.json" &
  P_A3=$!
  ns harp_h3 env PYTHONPATH=src .venv/bin/python -m harp_qos.loadgen client --host 10.0.2.2 --port 5201 --streams 4 --duration "$DUR" --reverse > "$OUT/updater_25m.json" &
  P_UP=$!

  wait "$P_GM" "$P_A1" "$P_A2" "$P_A3" "$P_UP" || true
  [ -n "$SHADOW_PID" ] && wait "$SHADOW_PID" || true
  [ -n "$AUX_PID" ] && { kill "$AUX_PID" 2>/dev/null || true; wait "$AUX_PID" 2>/dev/null || true; }
  ns "$NS_RTR" tc -s -j qdisc show > "$OUT/tc_stats_end.json"
  kill "$SRV_PID" 2>/dev/null || true

  PYTHONPATH=src .venv/bin/python - "$OUT" "$VARIANT" "$SEED" <<'PY'
import json, sys
from pathlib import Path
from harp_qos.analysis import max_min_fair, satisfaction, satisfaction_jain

d, var, seed = Path(sys.argv[1]), sys.argv[2], int(sys.argv[3])
idle = json.loads((d / "gamer_idle_summary.json").read_text())
gm = json.loads((d / "gamer_summary.json").read_text())
a1 = json.loads((d / "abr1_3m.json").read_text())["mbps"]
a2 = json.loads((d / "abr2_6m.json").read_text())["mbps"]
a3 = json.loads((d / "abr3_12m.json").read_text())["mbps"]
up = json.loads((d / "updater_25m.json").read_text())["mbps"]
demands = [3.0, 6.0, 12.0, 25.0]
goodputs = [a1, a2, a3, up]
cap = 23.75 if var != "A0" else 25.0
sats = satisfaction(goodputs, demands, cap)
sj = satisfaction_jain(goodputs, demands, cap)
base = idle.get("rtt_p50_ms") or 20.0
summary = {
    "label": "EMULATED", "scenario": "S3-lite", "variant": var, "seed": seed,
    "demands_mbps": demands, "goodputs_mbps": goodputs, "max_min_fair_mbps": max_min_fair(demands, cap),
    "satisfactions": [round(x, 4) for x in sats], "satisfaction_jain": round(sj, 4),
    "min_satisfaction": round(min(sats), 4),
    "gamer": {"added_p95_ms": round(gm["rtt_p95_ms"] - base, 2), "added_p99_ms": round(gm["rtt_p99_ms"] - base, 2), "loss_pct": round(gm["loss_fraction"] * 100, 3)},
}
(d / "summary.json").write_text(json.dumps(summary, indent=2))
print(f"DONE S3-lite {var}: gps={[round(x,2) for x in goodputs]} sat_jain={sj:.4f} min_sat={min(sats):.3f} gamer_ap99={summary['gamer']['added_p99_ms']:.1f}ms loss={summary['gamer']['loss_pct']:.2f}%")
PY

elif [ "$KIND" = "ABL" ]; then
  # S1x ablations: full (A3b) vs no_verifier (A3 without DoNoHarmGuard) vs no_lease (Capacity v2 unmarked)
  scripts/arm_apply.sh A1 >/dev/null
  if [ "$VARIANT" = "full" ] || [ "$VARIANT" = "no_verifier" ]; then
    ns "$NS_RTR" nft add table inet harp_marks
    ns "$NS_RTR" nft 'add chain inet harp_marks forward { type filter hook forward priority -10; }'
    [ "$VARIANT" = "full" ] && ns "$NS_RTR" nft add rule inet harp_marks forward udp dport 5501 return
    ns "$NS_RTR" nft add rule inet harp_marks forward ip saddr 192.168.10.11 ct mark set 4 meta mark set 4
    ns "$NS_RTR" nft add rule inet harp_marks forward ip saddr 192.168.10.13 ct mark set 1 meta mark set 1
  fi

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
    time.sleep($((DUR + 10)))
PY
  SRV_PID=$!
  sleep 0.3
  ns harp_h1 env PYTHONPATH=src .venv/bin/python -m harp_qos.canary client --host 10.0.2.2 --port 5500 --duration 2 --out "$OUT/canary_idle.jsonl" > "$OUT/canary_idle_summary.json"
  IDLE_P50=$(.venv/bin/python -c 'import json,sys; print(json.load(open(sys.argv[1]))["rtt_p50_ms"] or 20.0)' "$OUT/canary_idle_summary.json")

  SHADOW_PID="" CAN_EXTRA=""
  if [ "$VARIANT" = "full" ]; then
    : > "$OUT/in_class.live.jsonl"; : > "$OUT/be_shadow.live.jsonl"
    ns harp_h1 env PYTHONPATH=src .venv/bin/python -m harp_qos.canary client --host 10.0.2.3 --port 5501 --mode shadow --duration "$DUR" --live-jsonl "$OUT/be_shadow.live.jsonl" --out "$OUT/be_shadow.jsonl" > "$OUT/be_shadow_summary.json" &
    SHADOW_PID=$!
    ns "$NS_RTR" env HARP_NETNS_DIR="$HARP_NETNS_DIR" PYTHONPATH=src .venv/bin/python -m harp_qos.controller \
      --duration "$DUR" --out "$OUT/controller_trace.jsonl" --state-dir "$OUT/wd" \
      --dl-init 23.75 --ul-init 9.5 --reflectors 10.0.2.2:5601,10.0.2.3:5602,10.0.2.4:5603 \
      --do-no-harm --in-class-live "$OUT/in_class.live.jsonl" --be-shadow-live "$OUT/be_shadow.live.jsonl" --idle-p50 "$IDLE_P50" &
    AUX_PID=$!
    CAN_EXTRA="--live-jsonl $OUT/in_class.live.jsonl"
  else
    ns "$NS_RTR" env HARP_NETNS_DIR="$HARP_NETNS_DIR" PYTHONPATH=src .venv/bin/python -m harp_qos.controller \
      --duration "$DUR" --out "$OUT/controller_trace.jsonl" --state-dir "$OUT/wd" \
      --dl-init 23.75 --ul-init 9.5 --reflectors 10.0.2.2:5601,10.0.2.3:5602,10.0.2.4:5603 &
    AUX_PID=$!
  fi

  ns harp_h1 env PYTHONPATH=src .venv/bin/python -m harp_qos.canary client --host 10.0.2.2 --port 5500 --duration "$DUR" $CAN_EXTRA --out "$OUT/canary_h1.jsonl" > "$OUT/canary_summary.json" &
  P_C=$!
  ns harp_h3 env PYTHONPATH=src .venv/bin/python -m harp_qos.loadgen client --host 10.0.2.2 --port 5201 --streams 8 --duration "$DUR" --reverse > "$OUT/load_h3.json" &
  P_L=$!
  wait "$P_C" "$P_L" || true
  [ -n "$SHADOW_PID" ] && wait "$SHADOW_PID" || true
  wait "$AUX_PID" 2>/dev/null || true
  ns "$NS_RTR" tc -s -j qdisc show > "$OUT/tc_stats_end.json"
  kill "$SRV_PID" 2>/dev/null || true

  PYTHONPATH=src .venv/bin/python - "$OUT" "$VARIANT" "$SEED" <<'PY'
import json, sys
from pathlib import Path
d, var, seed = Path(sys.argv[1]), sys.argv[2], int(sys.argv[3])
idle = json.loads((d / "canary_idle_summary.json").read_text())["rtt_p50_ms"] or 20.0
can = json.loads((d / "canary_summary.json").read_text())
ld = json.loads((d / "load_h3.json").read_text())["mbps"]
ticks = [json.loads(l) for l in (d / "controller_trace.jsonl").read_text().splitlines() if l.strip()]
revs = [t["t"] for t in ticks if t.get("marks_revoked")]
res = {
    "label": "EMULATED", "scenario": "S1x-ablation", "variant": var, "seed": seed,
    "added_p50_ms": round(can["rtt_p50_ms"] - idle, 2),
    "added_p95_ms": round(can["rtt_p95_ms"] - idle, 2),
    "added_p99_ms": round(can["rtt_p99_ms"] - idle, 2),
    "bulk_dl_mbps": round(ld, 2), "loss_pct": round(can["loss_fraction"] * 100, 3),
    "marks_revoked": bool(revs), "revert_time_s": revs[0] if revs else None,
}
(d / "summary.json").write_text(json.dumps(res, indent=2))
print(f"DONE ABL {var}: ap50={res['added_p50_ms']} ap95={res['added_p95_ms']} ap99={res['added_p99_ms']}ms bulk={ld:.2f}M revoked={res['marks_revoked']} rev_t={res['revert_time_s']}")
PY

elif [ "$KIND" = "S6" ]; then
  SRV_IP6=${SRV_IP6:-fd00:2::2}
  # IPv6 NDP/RA recovery check under bidirectional saturation (DL + UL)
  case "$VARIANT" in
    A0) scripts/arm_apply.sh A0 >/dev/null ;;
    A1|A3b) scripts/arm_apply.sh A1 >/dev/null ;;
  esac
  ns "$NS_SRV" .venv/bin/python - <<PY >/dev/null 2>&1 &
import time
from harp_qos.loadgen import TcpLoadServer
with TcpLoadServer("::", 5201):
    time.sleep($((DUR + 8)))
PY
  SRV_PID=$!
  sleep 0.3
  ns harp_h3 env PYTHONPATH=src .venv/bin/python -m harp_qos.loadgen client --host "$SRV_IP6" --port 5201 --streams 4 --duration "$DUR" --reverse > "$OUT/v6_dl.json" &
  P1=$!
  ns harp_h3 env PYTHONPATH=src .venv/bin/python -m harp_qos.loadgen client --host "$SRV_IP6" --port 5201 --streams 2 --duration "$DUR" > "$OUT/v6_ul.json" &
  P2=$!
  sleep 1.5
  ns harp_h1 ip -6 neigh flush dev eth0
  ns harp_h1 ping -6 -D -c 25 -i 0.2 "$SRV_IP6" > "$OUT/ping6_h1.txt" || true
  ns harp_h1 ip -6 neigh show dev eth0 > "$OUT/neigh6_h1.txt"
  wait "$P1" "$P2" || true
  ns "$NS_RTR" tc -s -j qdisc show > "$OUT/tc_stats_end.json"
  kill "$SRV_PID" 2>/dev/null || true

  PYTHONPATH=src .venv/bin/python - "$OUT" "$VARIANT" "$SEED" <<'PY'
import json, sys
from pathlib import Path
from harp_qos.analysis import parse_ping, percentile

d, var, seed = Path(sys.argv[1]), sys.argv[2], int(sys.argv[3])
txt = (d / "ping6_h1.txt").read_text()
rows = parse_ping(txt)
seqs = [s for _, s, _ in rows]
rtts = [r for _, _, r in rows]
dl = json.loads((d / "v6_dl.json").read_text())["mbps"]
ul = json.loads((d / "v6_ul.json").read_text())["mbps"]
# Max recovery gap in seconds between consecutive received icmp6 replies after flush
max_gap_s = max((rows[i][0] - rows[i - 1][0] for i in range(1, len(rows))), default=99.0)
neigh = (d / "neigh6_h1.txt").read_text().strip()
res = {
    "label": "EMULATED", "scenario": "S6-NDP", "variant": var, "seed": seed,
    "rx_count": len(rows), "tx_count": 25,
    "p50_ms": round(percentile(rtts, 0.5), 2) if rtts else None,
    "p95_ms": round(percentile(rtts, 0.95), 2) if rtts else None,
    "max_ndp_gap_s": round(max_gap_s, 3),
    "v6_dl_mbps": dl, "v6_ul_mbps": ul,
    "neigh_reachable": ("REACHABLE" in neigh or "STALE" in neigh or "DELAY" in neigh),
}
(d / "summary.json").write_text(json.dumps(res, indent=2))
print(f"DONE S6 {var}: rx={len(rows)}/25 p50={res['p50_ms']}ms p95={res['p95_ms']}ms max_gap={res['max_ndp_gap_s']}s v6_dl={dl:.1f}M v6_ul={ul:.1f}M neigh_ok={res['neigh_reachable']}")
PY
fi
