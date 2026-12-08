#!/usr/bin/env bash
# Idempotent teardown of everything testbed_up.sh created.
. "$(dirname "$0")/env.sh"; need_root
for n in $NS_HOSTS; do ip netns del harp_$n 2>/dev/null; done
for n in $NS_RTR $NS_ISP $NS_SRV; do ip netns del $n 2>/dev/null; done
ip link del ifb-wan 2>/dev/null; true
