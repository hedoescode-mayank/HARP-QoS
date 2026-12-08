"""Tests for classifier->mark resolution, correction override, and metadata histograms (P5-1)."""
from __future__ import annotations

from harp_qos.classifier import Flow, Verdict, classify, resolve_policy_mark
from harp_qos.features import PacketMeta, build_histograms, flow_from_packets, hash_device_id
from harp_qos.lease import FakeClock, LeaseManager


def test_policy_mark_class_scoped_vs_device_scoped():
    m = LeaseManager(FakeClock(), devices={"laptop": "alice"})
    call_flow = Flow("udp", 500, 10.0, 120.0, 60.0, 0.06, 1.0)
    bulk_flow = Flow("tcp", 9000, 60.0, 1400.0, 900.0, 40.0, 50.0)
    unk_flow = Flow("tcp", 100, 2.0, 600.0, 30.0, 0.2, 1.0)

    v_call = classify(call_flow)
    v_bulk = classify(bulk_flow)
    v_unk = classify(unk_flow)

    # Class-scoped lease on laptop promotes ONLY INTERACTIVE_REALTIME, NOT bulk or unknown
    ls_class = m.create("alice", "member", "laptop", "interactive_realtime", scope="class", ttl=120)
    d_call = resolve_policy_mark(v_call, [ls_class])
    d_bulk = resolve_policy_mark(v_bulk, [ls_class])
    d_unk = resolve_policy_mark(v_unk, [ls_class])
    assert d_call.tin == "voice" and d_call.mark != 0
    assert d_bulk.tin == "bulk"
    assert d_unk.tin == "best_effort" and d_unk.mark == 0

    # Correction override wins over classifier verdict
    d_corr = resolve_policy_mark(v_call, [ls_class], correction_override="BULK")
    assert d_corr.tin == "bulk" and d_corr.reason.startswith("correction")

    # Device-scoped lease explicitly promotes all device traffic
    m.cancel(ls_class.lease_id, "alice", "member")
    ls_dev = m.create("alice", "member", "laptop", "interactive_realtime", scope="device", ttl=120)
    d_bulk_dev = resolve_policy_mark(v_bulk, [ls_dev])
    assert d_bulk_dev.tin == "voice" and d_bulk_dev.scope_applied == "device"


def test_metadata_histograms_and_privacy_hash():
    pkts = [
        PacketMeta(ts_s=0.00 + i * 0.02, size_bytes=160, direction=(i % 2))
        for i in range(40)
    ]
    hist = build_histograms(pkts)
    assert len(hist.up_size_bins) == 8 and len(hist.up_iat_bins) == 8
    assert sum(hist.up_size_bins) + sum(hist.down_size_bins) == 40

    flow = flow_from_packets("udp", pkts)
    assert flow.packets == 40
    assert classify(flow) == Verdict("INTERACTIVE_REALTIME", 0.85, "small, frequent UDP (game/voice-like)")

    h1 = hash_device_id("aa:bb:cc:dd:ee:ff", salt=b"test-salt")
    h2 = hash_device_id("aa:bb:cc:dd:ee:ff", salt=b"test-salt")
    h3 = hash_device_id("aa:bb:cc:dd:ee:ff", salt=b"other-salt")
    assert h1 == h2 and h1 != h3 and "aa:bb" not in h1
