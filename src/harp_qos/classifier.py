"""Deterministic metadata classifier B1 (docs/08_CLASSIFIER_EBPF.md).

Uses ONLY flow metadata. Device identity and port are intentionally NOT inputs.
Confidence is a heuristic score, NOT a calibrated probability.
"""
from __future__ import annotations

from dataclasses import dataclass

CLASSES = ("INTERACTIVE_REALTIME", "STREAMING", "BULK", "BEST_EFFORT", "UNKNOWN")


@dataclass(frozen=True)
class Flow:
    proto: str            # "tcp" | "udp"  (QUIC = udp)
    packets: int
    duration_s: float
    mean_pkt_bytes: float
    pps: float
    rate_mbps: float
    down_up_ratio: float  # bytes down / bytes up


@dataclass(frozen=True)
class Verdict:
    label: str
    confidence: float
    reason: str


def classify(f: Flow, min_packets: int = 20, min_conf: float = 0.8) -> Verdict:
    if f.packets < min_packets:
        return Verdict("UNKNOWN", 0.0, f"only {f.packets} packets (< {min_packets})")
    if f.proto == "udp" and f.pps >= 20:
        if f.mean_pkt_bytes <= 300 and f.rate_mbps <= 0.3:
            v = Verdict("INTERACTIVE_REALTIME", 0.85, "small, frequent UDP (game/voice-like)")
        elif 0.3 <= f.down_up_ratio <= 3.0 and f.rate_mbps <= 8 and f.mean_pkt_bytes <= 1300:
            v = Verdict("INTERACTIVE_REALTIME", 0.8, "symmetric mid-rate UDP (call-like)")
        else:
            v = None
        if v:
            return v if v.confidence >= min_conf else Verdict("UNKNOWN", v.confidence, "below min_conf")
    if f.duration_s >= 10 and f.rate_mbps >= 1 and f.down_up_ratio >= 5 and f.mean_pkt_bytes >= 800:
        if f.rate_mbps >= 12 and f.proto == "tcp":
            return Verdict("BULK", 0.8, "sustained high-rate one-way TCP")
        return Verdict("STREAMING", 0.75, "sustained one-way downlink, moderate rate")
    if f.proto == "tcp" and f.duration_s >= 10 and f.rate_mbps >= 5 and f.mean_pkt_bytes >= 1000:
        return Verdict("BULK", 0.8, "long-lived high-volume TCP")
    return Verdict("UNKNOWN", 0.0, "no rule matched; abstain to best-effort")
