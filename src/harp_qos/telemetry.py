"""Telemetry collector & validity state machine (docs/01_ARCHITECTURE.md, P3-1).

IMPORTANT (RULES.md Section 4):
`parse_cake_json` MUST NOT be implemented against guessed JSON. Capture REAL `tc -s -j qdisc show`
CAKE output into `tests/fixtures/` on the testbed first (task P3-1), then implement the parser.
"""
from __future__ import annotations

import logging
from collections.abc import Sequence
from dataclasses import dataclass

from .enforcer import CommandRunner, SubprocessRunner
from .probes import ProbeWindow

LOG = logging.getLogger(__name__)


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
            LOG.warning("telemetry %s (%s) STALE: counters frozen at %s bytes", self.source, self.direction, bytes_total)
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


def parse_cake_json(raw_json: str) -> list[TinStats]:
    """Parse real `tc -s -j qdisc show` CAKE output (blocked on P3-1 real fixture capture)."""
    raise NotImplementedError(
        "P3-1: capture REAL 'tc -s -j qdisc show dev <dev>' CAKE output into tests/fixtures/ first"
    )


def read_cake_stats(netns: str, dev: str, runner: CommandRunner | None = None) -> list[TinStats]:
    """Read CAKE stats inside `netns` and parse via `parse_cake_json`."""
    exec_runner = runner or SubprocessRunner(netns)
    out = exec_runner.run(f"ip netns exec {netns} tc -s -j qdisc show dev {dev}")
    if out.returncode != 0:
        raise RuntimeError(f"tc -s -j failed on {netns}/{dev}: {out.stderr.strip()}")
    return parse_cake_json(out.stdout)
