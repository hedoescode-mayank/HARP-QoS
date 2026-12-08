"""Deterministic metadata classifier B1 + policy mark resolution (docs/08, docs/06, P5-1).

Uses ONLY flow metadata. Device identity and port are intentionally NOT inputs to classify().
Confidence is a heuristic score, NOT a calibrated probability.
TENTATIVE_CLASS_MARK values MUST be verified on the target kernel via P2-1 before production use.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .lease import Lease

CLASSES = ("INTERACTIVE_REALTIME", "STREAMING", "BULK", "BEST_EFFORT", "UNKNOWN")

# Verified fwmark values (mask 0xff, 1-based on kernel 6.12.101 diffserv4 per P2-1/P2-2).
VERIFIED_TIN_MARK: dict[str, int] = {
    "bulk": 1,
    "best_effort": 0,
    "video": 3,
    "voice": 4,
}
TENTATIVE_TIN_MARK = VERIFIED_TIN_MARK  # backwards-compatible alias

CLASS_DEFAULT_TIN: dict[str, str] = {
    "INTERACTIVE_REALTIME": "best_effort",  # boosted to "voice" by an active class/device lease
    "STREAMING": "video",
    "BULK": "bulk",
    "BEST_EFFORT": "best_effort",
    "UNKNOWN": "best_effort",
}

_LEASE_LABEL_MATCH = {
    "interactive_realtime": "INTERACTIVE_REALTIME",
    "streaming_priority": "STREAMING",
    "background": "BULK",
}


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


@dataclass(frozen=True)
class MarkDecision:
    label: str
    tin: str
    mark: int
    scope_applied: str    # "none" | "class" | "device" | "correction"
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


def resolve_policy_mark(
    verdict: Verdict,
    active_leases: Sequence[Lease],
    correction_override: str | None = None,
) -> MarkDecision:
    """Resolve classifier verdict + active device leases + correction override into CAKE tin & mark."""
    if correction_override is not None:
        tin = CLASS_DEFAULT_TIN.get(correction_override, "best_effort")
        return MarkDecision(
            label=correction_override,
            tin=tin,
            mark=TENTATIVE_TIN_MARK[tin],
            scope_applied="correction",
            reason=f"correction override -> {correction_override}",
        )

    for ls in active_leases:
        if ls.scope == "device":
            return MarkDecision(
                label=verdict.label,
                tin=ls.tin,
                mark=TENTATIVE_TIN_MARK[ls.tin],
                scope_applied="device",
                reason=f"device-scoped lease {ls.lease_id} ({ls.profile})",
            )

    if verdict.label == "UNKNOWN":
        return MarkDecision(
            label="UNKNOWN",
            tin="best_effort",
            mark=TENTATIVE_TIN_MARK["best_effort"],
            scope_applied="none",
            reason="abstain UNKNOWN -> best-effort",
        )

    for ls in active_leases:
        if ls.scope == "class" and _LEASE_LABEL_MATCH.get(ls.profile) == verdict.label:
            return MarkDecision(
                label=verdict.label,
                tin=ls.tin,
                mark=TENTATIVE_TIN_MARK[ls.tin],
                scope_applied="class",
                reason=f"class-scoped lease {ls.lease_id} ({ls.profile})",
            )

    tin = CLASS_DEFAULT_TIN[verdict.label]
    return MarkDecision(
        label=verdict.label,
        tin=tin,
        mark=TENTATIVE_TIN_MARK[tin],
        scope_applied="none",
        reason=verdict.reason,
    )
