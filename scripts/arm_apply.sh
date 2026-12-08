#!/usr/bin/env bash
# Usage: arm_apply.sh A0|A1   (A1s/A2/A2s/A3 are tasks in docs/TASKS.md)
# A0: no router QoS (state root qdisc explicitly). A1: static CAKE at 95% of line rate, no policy.
set -euo pipefail
. "$(dirname "$0")/env.sh"; need_root
ARM=${1:?arm}
ns $NS_RTR tc qdisc del dev r-wan root 2>/dev/null || true
ns $NS_RTR tc qdisc del dev r-wan clsact 2>/dev/null || true
ns $NS_RTR ip link del ifb-wan 2>/dev/null || true
case $ARM in
 A0) ns $NS_RTR tc qdisc replace dev r-wan root pfifo limit 1000 ;;   # explicit, not distro default
 A1) UL=$(( UL_MBIT*95/100 )); DL=$(( DL_MBIT*95/100 ))
     ns $NS_RTR tc qdisc replace dev r-wan root cake bandwidth ${UL}mbit diffserv4 dual-srchost nat wash
     ns $NS_RTR ip link add ifb-wan type ifb; ns $NS_RTR ip link set ifb-wan up
     ns $NS_RTR tc qdisc replace dev r-wan clsact
     ns $NS_RTR tc filter replace dev r-wan ingress protocol all pref 10 matchall action mirred egress redirect dev ifb-wan
     ns $NS_RTR tc qdisc replace dev ifb-wan root cake bandwidth ${DL}mbit diffserv4 dual-dsthost nat ingress wash ;;
 *) echo "arm $ARM not implemented yet (docs/TASKS.md)"; exit 2 ;;
esac
echo "== $ARM applied =="; ns $NS_RTR tc qdisc show dev r-wan
