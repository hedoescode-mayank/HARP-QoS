#!/usr/bin/env bash
# Usage: arm_apply.sh A0|A1|A1s   (A2/A2s/A3 are orchestrated by the controller + cake-autorate)
# A0: no router QoS (explicit pfifo). A1: static CAKE at 95% of line rate.
# A1s: static CAKE + static per-device nft marks (h1=.11->voice, h2=.12->video, h3=.13->bulk).
set -euo pipefail
. "$(dirname "$0")/env.sh"; need_root
ARM=${1:?arm}
ns "$NS_RTR" tc qdisc del dev r-wan root 2>/dev/null || true
ns "$NS_RTR" tc qdisc del dev r-wan clsact 2>/dev/null || true
ns "$NS_RTR" ip link del ifb-wan 2>/dev/null || true
ns "$NS_RTR" nft delete table inet harp_marks 2>/dev/null || true

apply_cake_base() {
  local ul=$(( UL_MBIT*95/100 )) dl=$(( DL_MBIT*95/100 ))
  ns "$NS_RTR" tc qdisc replace dev r-wan root cake bandwidth "${ul}mbit" diffserv4 dual-srchost nat fwmark 0xff wash
  ns "$NS_RTR" ip link add ifb-wan type ifb
  ns "$NS_RTR" ip link set ifb-wan up
  ns "$NS_RTR" tc qdisc replace dev r-wan clsact
  ns "$NS_RTR" tc filter replace dev r-wan ingress protocol ip pref 10 matchall \
    action ct zone 0 pipe action ctinfo cpmark 0x000000ff pipe action mirred egress redirect dev ifb-wan
  ns "$NS_RTR" tc filter replace dev r-wan ingress protocol ipv6 pref 11 matchall \
    action ct zone 0 pipe action ctinfo cpmark 0x000000ff pipe action mirred egress redirect dev ifb-wan
  ns "$NS_RTR" tc qdisc replace dev ifb-wan root cake bandwidth "${dl}mbit" diffserv4 dual-dsthost nat ingress fwmark 0xff wash
}

case "$ARM" in
 A0) ns "$NS_RTR" tc qdisc replace dev r-wan root pfifo limit 1000 ;;
 A1) apply_cake_base ;;
 A1s)
     apply_cake_base
     ns "$NS_RTR" nft add table inet harp_marks
     ns "$NS_RTR" nft 'add chain inet harp_marks forward { type filter hook forward priority -10; }'
     ns "$NS_RTR" nft add rule inet harp_marks forward ip saddr 192.168.10.11 ct mark set 4 meta mark set 4
     ns "$NS_RTR" nft add rule inet harp_marks forward ip saddr 192.168.10.12 ct mark set 3 meta mark set 3
     ns "$NS_RTR" nft add rule inet harp_marks forward ip saddr 192.168.10.13 ct mark set 1 meta mark set 1
     ;;
 *) echo "arm $ARM handled externally or not implemented yet (docs/TASKS.md)"; exit 2 ;;
esac
echo "== $ARM applied =="; ns "$NS_RTR" tc qdisc show dev r-wan
