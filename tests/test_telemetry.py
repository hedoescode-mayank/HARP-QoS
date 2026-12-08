"""Unit tests for telemetry state flags and fixture guard (docs/01, P3-1)."""
from __future__ import annotations

import pytest

from harp_qos.probes import ProbeWindow
from harp_qos.telemetry import TelemetryCollector, parse_cake_json


def test_telemetry_stale_and_probe_degraded_flags():
    tc = TelemetryCollector(direction="dl", source="ifb-wan", stale_after_s=1.0)
    ok_probe = ProbeWindow(1.0, 20.0, True, 3, 3, 1.0, "ok")
    s1 = tc.ingest(ts=1.0, bytes_total=1000, packets_total=10, probe=ok_probe, expected_active=True)
    assert s1.validity == "OK"

    # Frozen counters for >= 1.0 s under expected active traffic -> STALE
    s2 = tc.ingest(ts=2.1, bytes_total=1000, packets_total=10, probe=ok_probe, expected_active=True)
    assert s2.validity == "STALE"

    # Advancing counters + invalid probes -> PROBE_DEGRADED
    bad_probe = ProbeWindow(2.2, None, False, 1, 3, None, "too few reflectors")
    s3 = tc.ingest(ts=2.2, bytes_total=5000, packets_total=20, probe=bad_probe, expected_active=True)
    assert s3.validity == "PROBE_DEGRADED"


def test_parse_cake_json_refuses_until_real_fixture_captured():
    with pytest.raises(NotImplementedError):
        parse_cake_json("[]")
