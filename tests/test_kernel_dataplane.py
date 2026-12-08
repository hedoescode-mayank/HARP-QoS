"""Kernel/netns dataplane acceptance tests (docs/04_DATAPLANE.md, TASKS.md P2-1, P2-2, P4-1).

These tests REQUIRE CAP_NET_ADMIN in testbed namespaces (either `sudo` + `testbed_up.sh` or
`scripts/userns_run.sh` with `HARP_NETNS_DIR`). They are skipped otherwise and NEVER fake output.
"""
from __future__ import annotations

import os
import socket
import subprocess
import time
from pathlib import Path

import pytest

from harp_qos.telemetry import parse_cake_json

pytestmark = pytest.mark.kernel


def _ns_cmd(netns: str, *args: str) -> list[str]:
    netns_dir = os.environ.get("HARP_NETNS_DIR")
    if netns_dir and (Path(netns_dir) / f"{netns}.pid").is_file():
        pid = (Path(netns_dir) / f"{netns}.pid").read_text(encoding="utf-8").strip()
        return ["nsenter", "-n", "-t", pid, *args]
    return ["ip", "netns", "exec", netns, *args]


def _require_testbed() -> None:
    if os.geteuid() != 0:
        pytest.skip("kernel test requires root or scripts/userns_run.sh")
    out = subprocess.run(_ns_cmd("harp_rtr", "ip", "link", "show", "dev", "r-wan"),
                         capture_output=True, text=True, check=False)
    if out.returncode != 0:
        pytest.skip("harp_rtr testbed is not up")


def test_p2_1_and_p2_2_tin_mapping_and_ctinfo_ifb_v4_v6():
    _require_testbed()
    srv = subprocess.Popen(
        _ns_cmd(
            "harp_srv",
            ".venv/bin/python",
            "-c",
            (
                "import socket\n"
                "s=socket.socket(socket.AF_INET6, socket.SOCK_DGRAM)\n"
                "s.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 0)\n"
                "s.bind(('::', 5599))\n"
                "while True:\n"
                "  d,p=s.recvfrom(2048); s.sendto(d,p)\n"
            ),
        )
    )
    try:
        time.sleep(0.4)
        assert srv.poll() is None, "UDP echo server exited early"
        subprocess.run(_ns_cmd("harp_rtr", "nft", "delete", "table", "inet", "harp_ktest"),
                       capture_output=True, check=False)
        subprocess.run(_ns_cmd("harp_rtr", "nft", "add", "table", "inet", "harp_ktest"), check=True)

        expected = {1: "bulk", 2: "best_effort", 3: "video", 4: "voice"}
        for mark, tin in expected.items():
            subprocess.run(
                _ns_cmd("harp_rtr", "tc", "qdisc", "del", "dev", "r-wan", "root"),
                capture_output=True,
                check=False,
            )
            subprocess.run(
                _ns_cmd("harp_rtr", "tc", "qdisc", "del", "dev", "ifb-wan", "root"),
                capture_output=True,
                check=False,
            )
            subprocess.run(["bash", "scripts/arm_apply.sh", "A1"], check=True)
            subprocess.run(_ns_cmd("harp_rtr", "nft", "flush", "table", "inet", "harp_ktest"), check=True)
            subprocess.run(
                _ns_cmd("harp_rtr", "nft", "add chain inet harp_ktest forward { type filter hook forward priority -10; }"),
                check=True,
            )
            subprocess.run(
                _ns_cmd("harp_rtr", "nft", "add", "rule", "inet", "harp_ktest", "forward",
                       "ip", "saddr", "192.168.10.11", "ct", "mark", "set", str(mark), "meta", "mark", "set", str(mark)),
                check=True,
            )
            subprocess.run(
                _ns_cmd("harp_rtr", "nft", "add", "rule", "inet", "harp_ktest", "forward",
                       "ip6", "saddr", "fd00:10::11", "ct", "mark", "set", str(mark), "meta", "mark", "set", str(mark)),
                check=True,
            )

            before_u = {t.tin_name: t.sent_packets for t in parse_cake_json(
                subprocess.check_output(_ns_cmd("harp_rtr", "tc", "-s", "-j", "qdisc", "show", "dev", "r-wan"), text=True),
                dev="r-wan",
            )}
            before_d = {t.tin_name: t.sent_packets for t in parse_cake_json(
                subprocess.check_output(_ns_cmd("harp_rtr", "tc", "-s", "-j", "qdisc", "show", "dev", "ifb-wan"), text=True),
                dev="ifb-wan",
            )}

            # Send 5 IPv4 + 5 IPv6 UDP packets on unique ports so conntrack sees fresh flows
            subprocess.run(
                _ns_cmd(
                    "harp_h1",
                    ".venv/bin/python",
                    "-c",
                    (
                        "import socket\n"
                        "for fam, dst in [(socket.AF_INET, '10.0.2.2'), (socket.AF_INET6, 'fd00:2::2')]:\n"
                        "  s=socket.socket(fam, socket.SOCK_DGRAM); s.settimeout(1.0)\n"
                        "  for _ in range(5):\n"
                        "    s.sendto(b'H'*200, (dst, 5599)); s.recvfrom(2048)\n"
                        "  s.close()\n"
                    ),
                ),
                check=True,
            )

            after_u = {t.tin_name: t.sent_packets for t in parse_cake_json(
                subprocess.check_output(_ns_cmd("harp_rtr", "tc", "-s", "-j", "qdisc", "show", "dev", "r-wan"), text=True),
                dev="r-wan",
            )}
            after_d = {t.tin_name: t.sent_packets for t in parse_cake_json(
                subprocess.check_output(_ns_cmd("harp_rtr", "tc", "-s", "-j", "qdisc", "show", "dev", "ifb-wan"), text=True),
                dev="ifb-wan",
            )}
            assert after_u[tin] - before_u[tin] >= 10, f"UL tin {tin} did not receive mark {mark} flows"
            assert after_d[tin] - before_d[tin] >= 10, f"DL(IFB) tin {tin} did not recover mark {mark}"
    finally:
        srv.terminate()
        srv.wait(timeout=2.0)


def test_p4_1_cake_rate_only_change_in_netns():
    _require_testbed()
    subprocess.run(["bash", "scripts/arm_apply.sh", "A1"], check=True)
    t0 = time.monotonic()
    subprocess.run(
        _ns_cmd("harp_rtr", "tc", "qdisc", "change", "dev", "ifb-wan", "root", "cake", "bandwidth", "50mbit"),
        check=True,
    )
    dur_ms = (time.monotonic() - t0) * 1000.0
    raw = subprocess.check_output(_ns_cmd("harp_rtr", "tc", "-s", "-j", "qdisc", "show", "dev", "ifb-wan"), text=True)
    assert '"bandwidth":6250000' in raw or '"bandwidth": 6250000' in raw
    assert dur_ms < 1000.0
    assert socket.AF_INET is not None
