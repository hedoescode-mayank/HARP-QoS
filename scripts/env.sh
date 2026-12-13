# Shared settings. Override by exporting before running a script. All namespace-scoped.
export PATH="/usr/sbin:/sbin:$PATH"
export HARP_PY="${HARP_PY:-$([ -x "$(pwd)/.venv/bin/python" ] && echo "$(pwd)/.venv/bin/python" || command -v python3 || command -v python)}"
export PYTHONPATH="$(pwd)/src${PYTHONPATH:+:$PYTHONPATH}"
export DL_MBIT=${DL_MBIT:-100} UL_MBIT=${UL_MBIT:-20} RTT_MS=${RTT_MS:-20} BUF_MS=${BUF_MS:-250}
export NS_HOSTS="h1 h2 h3"            # h1=call, h2=gamer, h3=bulk/backup
export NS_RTR=harp_rtr NS_ISP=harp_isp NS_SRV=harp_srv
export SRV_IP=10.0.2.2 LAN_NET=192.168.10.0/24
export OFFLOADS=${OFFLOADS:-off}      # off = GRO/GSO/TSO disabled on testbed links (recorded in emulation card)
ns() {
  local n=$1; shift
  if [ -n "${HARP_NETNS_DIR:-}" ] && [ -f "$HARP_NETNS_DIR/$n.pid" ]; then
    nsenter -n -t "$(cat "$HARP_NETNS_DIR/$n.pid")" "$@"
  else
    ip netns exec "$n" "$@"
  fi
}
need_root() {
  [ "$(id -u)" -eq 0 ] || { echo "run with sudo or scripts/userns_run.sh (testbed only touches harp_* namespaces)"; exit 1; }
}
