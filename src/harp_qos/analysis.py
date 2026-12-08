"""Measurement analysis helpers (docs/09_EXPERIMENTS.md)."""
from __future__ import annotations

import random
import re
import statistics

_PING = re.compile(r"\[(\d+\.\d+)\].*icmp_seq=(\d+).*time=([\d.]+) ms")


def parse_ping(text: str) -> list[tuple[float, int, float]]:
    """Parse `ping -D` output -> [(unix_ts, seq, rtt_ms)]."""
    return [(float(a), int(b), float(c)) for a, b, c in _PING.findall(text)]


def percentile(values, q: float) -> float:
    s = sorted(values)
    if not s:
        raise ValueError("empty sample")
    k = (len(s) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def loss_fraction(rows) -> float:
    seqs = [s for _, s, _ in rows]
    return 0.0 if not seqs else 1 - len(seqs) / (max(seqs) - min(seqs) + 1)


def max_min_fair(demands: list[float], capacity: float) -> list[float]:
    """Equal-weight max-min fair allocation x_i = min(d_i, lambda), sum = min(B, sum d)."""
    x, left, active = [0.0] * len(demands), capacity, set(range(len(demands)))
    while active and left > 1e-12:
        share = left / len(active)
        done = {i for i in active if demands[i] <= share}
        if not done:
            for i in active:
                x[i] = share
            break
        for i in done:
            x[i] = demands[i]
            left -= demands[i]
        active -= done
    return x


def satisfaction(goodput: list[float], demands: list[float], capacity: float) -> list[float]:
    fair = max_min_fair(demands, capacity)
    return [1.0 if f == 0 else min(1.0, g / f) for g, f in zip(goodput, fair)]


def jain(xs: list[float]) -> float:
    n, s, s2 = len(xs), sum(xs), sum(x * x for x in xs)
    return 1.0 if s2 == 0 else s * s / (n * s2)


def satisfaction_jain(goodput, demands, capacity) -> float:
    return jain(satisfaction(goodput, demands, capacity))


def bootstrap_median_ci(paired_diffs: list[float], n: int = 10000, seed: int = 0,
                        alpha: float = 0.05) -> tuple[float, float, float]:
    """Run-level bootstrap: resample WHOLE RUNS (paired differences), never raw RTT samples."""
    rng = random.Random(seed)
    meds = sorted(statistics.median(rng.choices(paired_diffs, k=len(paired_diffs))) for _ in range(n))
    return statistics.median(paired_diffs), meds[int(alpha / 2 * n)], meds[int((1 - alpha / 2) * n) - 1]
