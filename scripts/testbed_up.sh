#!/usr/bin/env bash
# 4-hop testbed in network namespaces. Host interfaces are NEVER modified.
#   h1,h2,h3 --(br-lan)-- harp_rtr --- harp_isp(bottleneck: netem+tbf) --- harp_srv
# Supports both `sudo ip netns` and unprivileged `scripts/userns_run.sh` (HARP_NETNS_DIR).
set -euo pipefail
. "$(dirname "$0")/env.sh"; need_root

set_netns() {
  local dev=$1 target=$2
  if [ -n "${HARP_NETNS_DIR:-}" ] && [ -f "$HARP_NETNS_DIR/$target.pid" ]; then
    ip link set "$dev" netns "$(cat "$HARP_NETNS_DIR/$target.pid")"
  else
    ip link set "$dev" netns "$target"
  fi
}

if [ -z "${HARP_NETNS_DIR:-}" ]; then
  bash "$(dirname "$0")/testbed_down.sh" >/dev/null 2>&1 || true
  for n in $NS_RTR $NS_ISP $NS_SRV; do ip netns add "$n"; done
  for h in $NS_HOSTS; do ip netns add "harp_$h"; done
fi

off() { [ "$OFFLOADS" = off ] && command -v ethtool >/dev/null && ns "$1" ethtool -K "$2" gro off gso off tso off >/dev/null 2>&1 || true; }

# Disable DAD before adding ULA IPv6 addresses so addresses are immediately usable without 1-2s tentative delay
for n in $NS_RTR $NS_ISP $NS_SRV harp_h1 harp_h2 harp_h3; do
  ns "$n" sysctl -qw net.ipv6.conf.all.accept_dad=0
  ns "$n" sysctl -qw net.ipv6.conf.default.accept_dad=0
done

# LAN: bridge in router ns
ns "$NS_RTR" ip link add br-lan type bridge
ns "$NS_RTR" ip addr add 192.168.10.1/24 dev br-lan
ns "$NS_RTR" ip -6 addr add fd00:10::1/64 dev br-lan
ns "$NS_RTR" ip link set br-lan up
i=11
for h in $NS_HOSTS; do
  ip link add "v-$h" type veth peer name "r-$h"
  set_netns "v-$h" "harp_$h"; ns "harp_$h" ip link set "v-$h" name eth0
  set_netns "r-$h" "$NS_RTR"
  ns "$NS_RTR" ip link set "r-$h" master br-lan; ns "$NS_RTR" ip link set "r-$h" up
  ns "harp_$h" ip addr add "192.168.10.$i/24" dev eth0
  ns "harp_$h" ip -6 addr add "fd00:10::$i/64" dev eth0
  ns "harp_$h" ip link set eth0 up; ns "harp_$h" ip link set lo up
  ns "harp_$h" ip route add default via 192.168.10.1
  ns "harp_$h" ip -6 route add default via fd00:10::1
  off "harp_$h" eth0; off "$NS_RTR" "r-$h"
  i=$((i+1))
done

# WAN: rtr <-> isp  (10.0.1.0/30, fd00:1::/64)   ISP <-> srv (10.0.2.0/24, fd00:2::/64)
ip link add r-wan type veth peer name i-rtr; set_netns r-wan "$NS_RTR"; set_netns i-rtr "$NS_ISP"
ip link add i-srv type veth peer name s-isp; set_netns i-srv "$NS_ISP"; set_netns s-isp "$NS_SRV"
ns "$NS_RTR" ip addr add 10.0.1.2/30 dev r-wan; ns "$NS_ISP" ip addr add 10.0.1.1/30 dev i-rtr
ns "$NS_ISP" ip addr add 10.0.2.1/24 dev i-srv; ns "$NS_SRV" ip addr add 10.0.2.2/24 dev s-isp
ns "$NS_SRV" ip addr add 10.0.2.3/24 dev s-isp; ns "$NS_SRV" ip addr add 10.0.2.4/24 dev s-isp
ns "$NS_RTR" ip -6 addr add fd00:1::2/64 dev r-wan; ns "$NS_ISP" ip -6 addr add fd00:1::1/64 dev i-rtr
ns "$NS_ISP" ip -6 addr add fd00:2::1/64 dev i-srv; ns "$NS_SRV" ip -6 addr add fd00:2::2/64 dev s-isp

for p in "$NS_RTR r-wan" "$NS_ISP i-rtr" "$NS_ISP i-srv" "$NS_SRV s-isp"; do
  set -- $p; ns "$1" ip link set "$2" up; off "$1" "$2"
done
for n in $NS_RTR $NS_ISP $NS_SRV; do ns "$n" ip link set lo up; done
ns "$NS_RTR" ip route add default via 10.0.1.1; ns "$NS_SRV" ip route add default via 10.0.2.1
ns "$NS_RTR" ip -6 route add default via fd00:1::1; ns "$NS_SRV" ip -6 route add default via fd00:2::1

for n in $NS_RTR $NS_ISP; do
  ns "$n" sysctl -qw net.ipv4.ip_forward=1
  ns "$n" sysctl -qw net.ipv6.conf.all.forwarding=1
done

ns "$NS_RTR" nft add table ip nat
ns "$NS_RTR" nft 'add chain ip nat postrouting { type nat hook postrouting priority 100; }'
ns "$NS_RTR" nft add rule ip nat postrouting oifname r-wan masquerade
ns "$NS_RTR" nft add table ip6 nat
ns "$NS_RTR" nft 'add chain ip6 nat postrouting { type nat hook postrouting priority 100; }'
ns "$NS_RTR" nft add rule ip6 nat postrouting oifname r-wan masquerade

# Emulated ISP bottleneck: netem (delay) -> tbf (rate + byte buffer = rate * BUF_MS). One-way delay = RTT/2.
bottleneck() {  # dev rate_mbit
  local dev=$1 rate=$2 half=$((RTT_MS/2))
  local limit=$(( rate*1000000/8*BUF_MS/1000 )) burst=$(( rate*1000000/8/250*2 )); [ $burst -lt 3000 ] && burst=3000
  ns "$NS_ISP" tc qdisc replace dev "$dev" root handle 1: netem delay "${half}ms" limit 100000
  ns "$NS_ISP" tc qdisc add dev "$dev" parent 1: handle 2: tbf rate "${rate}mbit" burst "$burst" limit "$limit"
  echo "bottleneck $dev: ${rate}mbit burst=${burst}B limit=${limit}B (=${BUF_MS}ms) delay=${half}ms"
}
bottleneck i-rtr "$DL_MBIT"      # downstream (isp -> router)
bottleneck i-srv "$UL_MBIT"      # NOTE: isp->srv direction carries UPLOAD traffic
echo "testbed up. smoke test: ping -c3 $SRV_IP"
