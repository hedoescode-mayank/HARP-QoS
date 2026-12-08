#!/usr/bin/env bash
# 4-hop testbed in network namespaces. Host interfaces are NEVER modified.
#   h1,h2,h3 --(br-lan)-- harp_rtr --- harp_isp(bottleneck: netem+tbf) --- harp_srv
# STATUS: UNTESTED ON TARGET until PROGRESS.md says otherwise (written without kernel access).
set -euo pipefail
. "$(dirname "$0")/env.sh"; need_root
bash "$(dirname "$0")/testbed_down.sh" >/dev/null 2>&1 || true
for n in $NS_RTR $NS_ISP $NS_SRV; do ip netns add $n; done
for h in $NS_HOSTS; do ip netns add harp_$h; done
off() { [ "$OFFLOADS" = off ] && command -v ethtool >/dev/null && ns "$1" ethtool -K "$2" gro off gso off tso off >/dev/null 2>&1 || true; }
# LAN: bridge in router ns
ns $NS_RTR ip link add br-lan type bridge; ns $NS_RTR ip addr add 192.168.10.1/24 dev br-lan; ns $NS_RTR ip link set br-lan up
i=11
for h in $NS_HOSTS; do
  ip link add v-$h type veth peer name r-$h
  ip link set v-$h netns harp_$h name eth0; ip link set r-$h netns $NS_RTR
  ns $NS_RTR ip link set r-$h master br-lan; ns $NS_RTR ip link set r-$h up
  ns harp_$h ip addr add 192.168.10.$i/24 dev eth0; ns harp_$h ip link set eth0 up; ns harp_$h ip link set lo up
  ns harp_$h ip route add default via 192.168.10.1; off harp_$h eth0; off $NS_RTR r-$h; i=$((i+1))
done
# WAN: rtr <-> isp  (10.0.1.0/30)   ISP <-> srv (10.0.2.0/24)
ip link add r-wan type veth peer name i-rtr; ip link set r-wan netns $NS_RTR; ip link set i-rtr netns $NS_ISP
ip link add i-srv type veth peer name s-isp; ip link set i-srv netns $NS_ISP; ip link set s-isp netns $NS_SRV
ns $NS_RTR ip addr add 10.0.1.2/30 dev r-wan; ns $NS_ISP ip addr add 10.0.1.1/30 dev i-rtr
ns $NS_ISP ip addr add 10.0.2.1/24 dev i-srv; ns $NS_SRV ip addr add 10.0.2.2/24 dev s-isp
for p in "$NS_RTR r-wan" "$NS_ISP i-rtr" "$NS_ISP i-srv" "$NS_SRV s-isp"; do set -- $p; ns $1 ip link set $2 up; off $1 $2; done
for n in $NS_RTR $NS_ISP $NS_SRV; do ns $n ip link set lo up; done
ns $NS_RTR ip route add default via 10.0.1.1; ns $NS_SRV ip route add default via 10.0.2.1
for n in $NS_RTR $NS_ISP; do ns $n sysctl -qw net.ipv4.ip_forward=1; done
ns $NS_RTR nft add table ip nat
ns $NS_RTR nft 'add chain ip nat postrouting { type nat hook postrouting priority 100; }'
ns $NS_RTR nft add rule ip nat postrouting oifname r-wan masquerade
# Emulated ISP bottleneck: netem (delay) -> tbf (rate + byte buffer = rate * BUF_MS). One-way delay = RTT/2.
bottleneck() {  # dev rate_mbit
  local dev=$1 rate=$2 half=$((RTT_MS/2))
  local limit=$(( rate*1000000/8*BUF_MS/1000 )) burst=$(( rate*1000000/8/250*2 )); [ $burst -lt 3000 ] && burst=3000
  ns $NS_ISP tc qdisc replace dev $dev root handle 1: netem delay ${half}ms limit 100000
  ns $NS_ISP tc qdisc add dev $dev parent 1: handle 2: tbf rate ${rate}mbit burst $burst limit $limit
  echo "bottleneck $dev: ${rate}mbit burst=${burst}B limit=${limit}B (=${BUF_MS}ms) delay=${half}ms"
}
bottleneck i-rtr $DL_MBIT      # downstream (isp -> router)
bottleneck i-srv $UL_MBIT      # NOTE: isp->srv direction carries UPLOAD traffic
echo "testbed up. smoke test: sudo ip netns exec harp_h1 ping -c3 $SRV_IP"
