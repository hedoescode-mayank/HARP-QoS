"""Unit tests for telemetry state flags and real `tc -s -j` CAKE parser (docs/01, P3-1)."""
from __future__ import annotations

from pathlib import Path

import pytest

from harp_qos.probes import ProbeWindow
from harp_qos.telemetry import TelemetryCollector, parse_cake_json

_FIXTURE = Path(__file__).resolve().parent / "fixtures" / "tc_cake_real.json"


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


def test_parse_cake_json_real_captured_fixture():
    raw = _FIXTURE.read_text(encoding="utf-8")
    ifb_tins = parse_cake_json(raw, dev="ifb-wan")
    assert [t.tin_name for t in ifb_tins] == ["bulk", "best_effort", "video", "voice"]
    assert ifb_tins[1].sent_packets == 133290
    assert ifb_tins[1].sent_bytes == 200945528
    assert ifb_tins[1].drops == 60
    assert ifb_tins[1].peak_delay_ms == pytest.approx(9.237)

    rwan_tins = parse_cake_json(raw, dev="r-wan")
    assert rwan_tins[1].sent_packets == 31224

    with pytest.raises(ValueError):
        parse_cake_json("[]")
