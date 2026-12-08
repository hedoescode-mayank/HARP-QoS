#!/usr/bin/env bash
# Prints the emulation card fields (docs/03_TESTBED.md). Redirect into the run folder.
. "$(dirname "$0")/env.sh"
echo "date: $(date -Is)"; echo "label: EMULATED"
echo "exec_mode: ${HARP_EXEC_MODE:-sudo-ip-netns}"
echo "kernel: $(uname -r)"; echo "iproute2: $(ip -V)"
if command -v iperf3 >/dev/null 2>&1; then
  echo "loadgen: $(iperf3 --version | head -1)"
else
  echo "loadgen: harp_qos.loadgen (Python kernel TCP sockets; iperf3 absent)"
fi
echo "cpu: $(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2)"; echo "governor: $(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor 2>/dev/null || echo n/a)"
echo "virt: $(systemd-detect-virt 2>/dev/null || echo unknown)"; echo "git: $(git rev-parse HEAD 2>/dev/null || echo n/a)"
echo "DL_MBIT=$DL_MBIT UL_MBIT=$UL_MBIT RTT_MS=$RTT_MS BUF_MS=$BUF_MS OFFLOADS=$OFFLOADS"
echo "buffer_bytes_dl: $(( DL_MBIT*1000000/8*BUF_MS/1000 )) buffer_bytes_ul: $(( UL_MBIT*1000000/8*BUF_MS/1000 ))"
echo "--- isp bottleneck qdiscs ---"; ns "$NS_ISP" tc qdisc show 2>/dev/null || true
