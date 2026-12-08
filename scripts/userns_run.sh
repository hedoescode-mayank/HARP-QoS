#!/usr/bin/env bash
# Runs a testbed command inside an unprivileged Linux user+network namespace (`unshare -r -n`)
# with 6 child netns processes (harp_h1..h3, harp_rtr, harp_isp, harp_srv) so real kernel CAKE,
# IFB, ctinfo, netem, TBF, and nftables run cleanly without root or touching host interfaces.
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="/usr/sbin:/sbin:$PATH"

exec unshare -r -n bash -c '
set -euo pipefail
export PATH="/usr/sbin:/sbin:$PATH"
export HARP_NETNS_DIR=$(mktemp -d /tmp/harp_userns.XXXXXX)
export HARP_EXEC_MODE="unshare-userns"

cleanup() {
  for f in "$HARP_NETNS_DIR"/*.pid; do
    [ -f "$f" ] && kill "$(cat "$f")" 2>/dev/null || true
  done
  rm -rf "$HARP_NETNS_DIR"
}
trap cleanup EXIT

for n in harp_h1 harp_h2 harp_h3 harp_rtr harp_isp harp_srv; do
  unshare -n sleep 3600 &
  echo $! > "$HARP_NETNS_DIR/$n.pid"
done
sleep 0.2

"$@"
' _ "$@"
