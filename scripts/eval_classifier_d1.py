#!/usr/bin/env python3
"""R6 Classifier B0 vs B1 determinism, port-ablation, and N=20/50/100 timing check.

IMPORTANT PROVENANCE NOTICE:
Uses SYNTHETIC (D1) PacketMeta schedules strictly for unit/CPU-overhead/time-to-decision
verification per docs/08_CLASSIFIER_EBPF.md ("D1 generator = unit tests/overhead ONLY (never accuracy)").
This script does NOT constitute external real-app (D2/D3) accuracy evidence.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from harp_qos.classifier import Flow, classify
from harp_qos.features import PacketMeta, build_histograms, flow_from_packets


def b0_port_baseline(proto: str, dport: int, packets: int) -> str:
    """Port-based baseline B0 (blind to flow metadata; fails on randomized/QUIC/NAT ports)."""
    if packets < 20:
        return "UNKNOWN"
    if proto.lower() == "udp" and dport in (3478, 3479, 5500, 19302):
        return "INTERACTIVE_REALTIME"
    if proto.lower() == "tcp" and dport in (443, 80):
        return "BEST_EFFORT"
    return "UNKNOWN"


def make_d1_streams() -> list[tuple[str, str, int, list[PacketMeta]]]:
    """Build deterministic synthetic streams cleanly tagged as D1 unit stimuli."""
    streams: list[tuple[str, str, int, list[PacketMeta]]] = []
    # 1) Call-like symmetric UDP on non-standard port 49152 (B0 misses port; B1 catches metadata)
    pkts_call: list[PacketMeta] = []
    t = 0.0
    for i in range(120):
        pkts_call.append(PacketMeta(ts_s=t, size_bytes=160, direction=i % 2))
        t += 0.01  # 100 pps bidirectional -> 50 pps each way
    streams.append(("SYNTHETIC_D1_CALL_RANDOM_PORT", "udp", 49152, pkts_call))

    # 2) Bulk TCP on HTTPS port 443 (>10s high-rate one-way DL)
    pkts_bulk_fast: list[PacketMeta] = [
        PacketMeta(ts_s=i * 0.00055, size_bytes=1400 if (i % 5 != 0) else 64, direction=1 if (i % 5 != 0) else 0)
        for i in range(20000)
    ]
    streams.append(("SYNTHETIC_D1_BULK_PORT443", "tcp", 443, pkts_bulk_fast))
    return streams


def main() -> None:
    out_dir = Path("results/raw/r6_classifier_d1_benchmark")
    out_dir.mkdir(parents=True, exist_ok=True)
    results = []
    # Measure Flow schema contains no identity/port fields
    assert set(Flow.__dataclass_fields__.keys()) == {
        "proto", "packets", "duration_s", "mean_pkt_bytes", "pps", "rate_mbps", "down_up_ratio"
    }

    for name, proto, dport, pkts in make_d1_streams():
        by_n = {}
        for n in (10, 20, 50, 100, len(pkts)):
            if n > len(pkts):
                continue
            sub = pkts[:n]
            t0 = time.perf_counter_ns()
            hist = build_histograms(sub)
            flow = flow_from_packets(proto, sub)
            v_b1 = classify(flow)
            b1_us = (time.perf_counter_ns() - t0) / 1000.0
            v_b0 = b0_port_baseline(proto, dport, n)
            by_n[str(n)] = {
                "b0_port_only": v_b0,
                "b1_metadata_only": v_b1.label,
                "b1_confidence": v_b1.confidence,
                "hist_total_pkts": sum(hist.up_size_bins) + sum(hist.down_size_bins),
                "feature_plus_classify_us": round(b1_us, 2),
                "window_span_s": round(sub[-1].ts_s - sub[0].ts_s, 4),
            }
        results.append({"stream": name, "proto": proto, "dport": dport, "by_packet_count": by_n})

    payload = {
        "label": "SYNTHETIC (D1 unit/overhead verification ONLY; never used for D2/D3 accuracy claims)",
        "device_id_and_port_in_B1_Flow_schema": False,
        "b1_abstains_below_min_packets_20": all(
            r["by_packet_count"]["10"]["b1_metadata_only"] == "UNKNOWN" for r in results
        ),
        "streams": results,
    }
    (out_dir / "summary.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
