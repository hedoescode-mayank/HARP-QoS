"""Telemetry collector & real `tc -s -j` CAKE JSON parser (docs/01_ARCHITECTURE.md, P3-1).

Parser is implemented strictly against real captured kernel output in `tests/fixtures/tc_cake_real.json`.
"""
from __future__ import annotations

import json
import logging
from collections.abc import Sequence
from dataclasses import dataclass

from .enforcer import CommandRunner, SubprocessRunner
from .probes import ProbeWindow

LOG = logging.getLogger(__name__)

DIFFSERV4_TIN_NAMES = ("bulk", "best_effort", "video", "voice")


@dataclass(frozen=True)
class TinStats:
    tin_name: str
    sent_bytes: int
    sent_packets: int
    backlog_bytes: int
    drops: int
    ecn_mark: int
    peak_delay_ms: float
    avg_delay_ms: float
    sparse_delay_ms: float


@dataclass(frozen=True)
class TelemetrySample:
    ts: float
    source: str
    direction: str          # "ul" | "dl"
    bytes_total: int
    packets_total: int
    rtt_ms: float | None
    validity: str           # "OK" | "STALE" | "PROBE_DEGRADED"
    tins: tuple[TinStats, ...] = ()


class TelemetryCollector:
    """Tracks interface/qdisc counter freshness and emits validity-tagged samples."""

    def __init__(self, direction: str, source: str, stale_after_s: float = 2.0):
        self.direction = direction
        self.source = source
        self.stale_after_s = stale_after_s
        self._last_bytes: int | None = None
        self._last_pkts: int | None = None
        self._unchanged_since: float | None = None

    def ingest(
        self,
        ts: float,
        bytes_total: int,
        packets_total: int,
        probe: ProbeWindow,
        tins: Sequence[TinStats] = (),
        expected_active: bool = False,
    ) -> TelemetrySample:
        stale = False
        if self._last_bytes == bytes_total and self._last_pkts == packets_total:
            if self._unchanged_since is None:
                self._unchanged_since = ts
            if expected_active and (ts - self._unchanged_since) >= self.stale_after_s:
                stale = True
        else:
            self._unchanged_since = ts
            self._last_bytes = bytes_total
            self._last_pkts = packets_total

        if stale:
            validity = "STALE"
            LOG.warning(
                "telemetry %s (%s) STALE: counters frozen at %s bytes",
                self.source,
                self.direction,
                bytes_total,
            )
        elif not probe.valid:
            validity = "PROBE_DEGRADED"
        else:
            validity = "OK"

        return TelemetrySample(
            ts=ts,
            source=self.source,
            direction=self.direction,
            bytes_total=bytes_total,
            packets_total=packets_total,
            rtt_ms=probe.rtt_ms,
            validity=validity,
            tins=tuple(tins),
        )


def parse_cake_json(raw_json: str, dev: str | None = None) -> list[TinStats]:
    """Parse real `tc -s -j qdisc show` JSON output for CAKE qdisc into per-tin TinStats."""
    records = json.loads(raw_json)
    if not isinstance(records, list):
        raise TypeError("expected JSON list from tc -s -j qdisc show")
    cake_objs = [
        obj for obj in records
        if isinstance(obj, dict) and obj.get("kind") == "cake"
        and (dev is None or obj.get("dev") in (None, dev))
    ]
    if not cake_objs:
        raise ValueError(f"no CAKE qdisc found in tc JSON (dev={dev!r})")
    tins_raw = cake_objs[0].get("tins")
    if not isinstance(tins_raw, list) or not tins_raw:
        raise ValueError("CAKE JSON object missing 'tins' list")

    out: list[TinStats] = []
    for idx, t in enumerate(tins_raw):
        name = DIFFSERV4_TIN_NAMES[idx] if len(tins_raw) == 4 else f"tin_{idx}"
        out.append(
            TinStats(
                tin_name=name,
                sent_bytes=int(t["sent_bytes"]),
                sent_packets=int(t["sent_packets"]),
                backlog_bytes=int(t["backlog_bytes"]),
                drops=int(t["drops"]),
                ecn_mark=int(t["ecn_mark"]),
                peak_delay_ms=int(t["peak_delay_us"]) / 1000.0,
                avg_delay_ms=int(t["avg_delay_us"]) / 1000.0,
                sparse_delay_ms=int(t["base_delay_us"]) / 1000.0,
            )
        )
    return out


def read_cake_stats(netns: str, dev: str, runner: CommandRunner | None = None) -> list[TinStats]:
    """Read CAKE stats inside `netns` and parse via `parse_cake_json`."""
    exec_runner = runner or SubprocessRunner(netns)
    out = exec_runner.run(f"ip netns exec {netns} tc -s -j qdisc show dev {dev}")
    if out.returncode != 0:
        raise RuntimeError(f"tc -s -j failed on {netns}/{dev}: {out.stderr.strip()}")
    return parse_cake_json(out.stdout, dev=dev)
