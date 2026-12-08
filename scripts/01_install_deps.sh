#!/usr/bin/env bash
# Debian/Ubuntu only. Installs tools; does not touch network config.
set -euo pipefail
sudo apt-get update
sudo apt-get install -y iproute2 nftables iperf3 iputils-ping fping ethtool tcpdump \
     python3 python3-venv python3-pip sysstat jq git
sudo apt-get install -y flent netperf || echo "flent/netperf optional: install later if needed"
python3 -m venv .venv && . .venv/bin/activate && pip install -e '.[dev]'
echo "done: run scripts/00_check_env.sh"
