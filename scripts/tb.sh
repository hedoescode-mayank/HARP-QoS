#!/usr/bin/env bash
# Single-operator lock for testbed scripts: scripts/tb.sh scripts/run_s1.sh A1 1
LOCK=/tmp/harp_testbed.lock
exec 9>"$LOCK"
if ! flock -n 9; then echo "BUSY: another agent/session owns the testbed ($LOCK). Do software-only work instead."; exit 3; fi
"$@"
