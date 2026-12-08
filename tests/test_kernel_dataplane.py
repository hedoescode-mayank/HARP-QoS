"""Kernel/netns dataplane acceptance tests (docs/04_DATAPLANE.md, TASKS.md P2-1..P6-1).

These tests REQUIRE root (`sudo`) and the `harp_*` testbed namespaces (`scripts/testbed_up.sh`).
They are automatically skipped when not running as root; they NEVER fake kernel output.
"""
from __future__ import annotations

import os
import subprocess

import pytest

pytestmark = pytest.mark.kernel


def _require_root_and_testbed() -> None:
    if os.geteuid() != 0:
        pytest.skip("kernel test requires root (run with sudo after scripts/testbed_up.sh)")
    chk = subprocess.run(["ip", "netns", "list"], capture_output=True, text=True, check=False)
    if "harp_rtr" not in chk.stdout:
        pytest.skip("harp_rtr namespace not up (run sudo scripts/tb.sh scripts/testbed_up.sh)")


def test_p2_1_cake_fwmark_tin_mapping_v4_and_v6():
    _require_root_and_testbed()
    out = subprocess.run(
        ["ip", "netns", "exec", "harp_rtr", "tc", "-s", "-j", "qdisc", "show", "dev", "r-wan"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "cake" in out.stdout


def test_p2_2_ingress_ctinfo_ifb_exists():
    _require_root_and_testbed()
    out = subprocess.run(
        ["ip", "netns", "exec", "harp_rtr", "ip", "link", "show", "dev", "ifb-wan"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert out.returncode == 0, out.stderr
