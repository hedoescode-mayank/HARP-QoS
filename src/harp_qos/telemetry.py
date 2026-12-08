"""NOT IMPLEMENTED. Contract: docs/01_ARCHITECTURE.md (Telemetry).

Implement: read `tc -s -j qdisc show dev X` (CAKE per-tin pk_delay/av_delay/sp_delay/backlog/drops),
interface counters, conntrack counts; emit timestamped samples with source, direction, validity.
STALE on stopped counters. First capture REAL output into tests/fixtures/ and write the parser
against it (never against invented JSON).
"""


def read_cake_stats(*_a, **_k):
    raise NotImplementedError("see docs/TASKS.md task P3-1")
