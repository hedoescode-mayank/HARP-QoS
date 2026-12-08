"""Loopback UDP tests for >=20 Hz multi-reflector probes (docs/05, P3-2)."""
from __future__ import annotations

from harp_qos.probes import MultiReflectorProber, ReflectorTarget, UdpReflectorServer


def test_multi_reflector_probes_and_degraded_handling():
    with (
        UdpReflectorServer(("127.0.0.1", 0)) as r1,
        UdpReflectorServer(("127.0.0.1", 0)) as r2,
        UdpReflectorServer(("127.0.0.1", 0)) as r3,
    ):
        targets = [
            ReflectorTarget("127.0.0.1", r1.address[1], name="r1"),
            ReflectorTarget("127.0.0.1", r2.address[1], name="r2"),
            ReflectorTarget("127.0.0.1", r3.address[1], name="r3"),
        ]
        prober = MultiReflectorProber(
            targets=targets,
            rate_hz=30.0,
            window_s=0.1,
            min_valid_reflectors=2,
            timeout_s=0.08,
        )
        win_ok = prober.collect_window(now=1.0)
        assert win_ok.valid is True
        assert win_ok.rtt_ms is not None and win_ok.rtt_ms >= 0.0
        assert win_ok.valid_reflectors >= 2

        # Stop two reflectors -> fewer than min_valid_reflectors respond -> PROBE_DEGRADED
        r2.close()
        r3.close()
        win_bad = prober.collect_window(now=1.1)
        assert win_bad.valid is False
        assert win_bad.rtt_ms is None
        assert win_bad.valid_reflectors <= 1
