"""Metadata-only flow feature & 8-bin histogram extractor (docs/08, docs/13, P9-4 user space).

No packet payload is ever inspected or stored. Device IDs are salted SHA-256 hashed.
"""
from __future__ import annotations

import hashlib
import math
from collections.abc import Sequence
from dataclasses import dataclass

from .classifier import Flow

# 8-bin packet size edges (bytes) matching eBPF histogram design (docs/08_CLASSIFIER_EBPF.md)
SIZE_EDGES = (128, 256, 384, 512, 768, 1024, 1280)
# 8-bin log2(IAT_us) edges: <0.25ms, <0.5ms, <1ms, <2ms, <4ms, <8ms, <16ms, >=16ms
LOG_IAT_US_EDGES = (250.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0, 16000.0)


@dataclass(frozen=True)
class PacketMeta:
    ts_s: float
    size_bytes: int
    direction: int  # 0 = upload (LAN->WAN), 1 = download (WAN->LAN)


@dataclass(frozen=True)
class FlowHistograms:
    up_size_bins: tuple[int, ...]
    down_size_bins: tuple[int, ...]
    up_iat_bins: tuple[int, ...]
    down_iat_bins: tuple[int, ...]


def _bin_index(val: float, edges: Sequence[float]) -> int:
    for idx, edge in enumerate(edges):
        if val < edge:
            return idx
    return len(edges)


def build_histograms(packets: Sequence[PacketMeta]) -> FlowHistograms:
    """Compute 8-bin packet-size and log-IAT histograms per direction from metadata packets."""
    up_sz = [0] * 8
    dn_sz = [0] * 8
    up_iat = [0] * 8
    dn_iat = [0] * 8
    last_ts: dict[int, float] = {}

    for pkt in sorted(packets, key=lambda p: p.ts_s):
        sz_bin = _bin_index(pkt.size_bytes, SIZE_EDGES)
        if pkt.direction == 0:
            up_sz[sz_bin] += 1
        else:
            dn_sz[sz_bin] += 1

        prev = last_ts.get(pkt.direction)
        if prev is not None:
            iat_us = max(1.0, (pkt.ts_s - prev) * 1_000_000.0)
            iat_bin = _bin_index(math.pow(2.0, math.log2(iat_us)), LOG_IAT_US_EDGES)
            if pkt.direction == 0:
                up_iat[iat_bin] += 1
            else:
                dn_iat[iat_bin] += 1
        last_ts[pkt.direction] = pkt.ts_s

    return FlowHistograms(
        up_size_bins=tuple(up_sz),
        down_size_bins=tuple(dn_sz),
        up_iat_bins=tuple(up_iat),
        down_iat_bins=tuple(dn_iat),
    )


def flow_from_packets(proto: str, packets: Sequence[PacketMeta]) -> Flow:
    """Aggregate PacketMeta records into a classifier.Flow summary without identity/ports."""
    if not packets:
        raise ValueError("packets must be non-empty")
    ordered = sorted(packets, key=lambda p: p.ts_s)
    dur = max(1e-3, ordered[-1].ts_s - ordered[0].ts_s)
    total_bytes = sum(p.size_bytes for p in ordered)
    up_bytes = sum(p.size_bytes for p in ordered if p.direction == 0)
    down_bytes = sum(p.size_bytes for p in ordered if p.direction == 1)
    n = len(ordered)
    return Flow(
        proto=proto.lower(),
        packets=n,
        duration_s=dur,
        mean_pkt_bytes=total_bytes / n,
        pps=n / dur,
        rate_mbps=(total_bytes * 8.0) / (dur * 1_000_000.0),
        down_up_ratio=down_bytes / max(1, up_bytes),
    )


def hash_device_id(raw_id: str, salt: bytes) -> str:
    """Return salted SHA-256 hex digest for privacy-preserving local device logs."""
    return hashlib.sha256(salt + raw_id.encode("utf-8")).hexdigest()
