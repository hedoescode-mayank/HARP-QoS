"""Paired non-parametric statistics, Holm-Bonferroni correction, and H1-H5 evaluators (docs/09)."""
from __future__ import annotations

import math
import random
import statistics
from collections.abc import Sequence
from dataclasses import dataclass

from .analysis import bootstrap_median_ci


@dataclass(frozen=True)
class WilcoxonResult:
    n: int
    w_plus: float
    w_minus: float
    p_value: float
    rank_biserial: float


@dataclass(frozen=True)
class PairedSummary:
    n: int
    median_a: float
    median_b: float
    median_diff: float       # median(b - a)
    pct_change: float        # (median_diff / median_a) * 100
    ci_lo: float
    ci_hi: float
    p_value: float
    rank_biserial: float


@dataclass(frozen=True)
class HypothesisResult:
    hypothesis_id: str
    status: str              # "PASS" | "FAIL" | "PENDING"
    detail: str
    metrics: dict[str, float | int | str]


def _average_ranks(values: Sequence[float]) -> list[float]:
    indexed = sorted(enumerate(values), key=lambda kv: kv[1])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(indexed):
        j = i + 1
        while j < len(indexed) and indexed[j][1] == indexed[i][1]:
            j += 1
        avg_rank = (i + 1 + j) / 2.0
        for k in range(i, j):
            ranks[indexed[k][0]] = avg_rank
        i = j
    return ranks


def _exact_wilcoxon_p(ranks: Sequence[float], w_obs: float) -> float:
    n = len(ranks)
    if n <= 25:
        # Scale ranks by 2 so half-integer average ranks (ties) remain exact integers.
        int_ranks = [round(2 * r) for r in ranks]
        total_sum = sum(int_ranks)
        dp = [0] * (total_sum + 1)
        dp[0] = 1
        for r in int_ranks:
            for s in range(total_sum, r - 1, -1):
                dp[s] += dp[s - r]
        w_int = round(2 * w_obs)
        w_min = min(w_int, total_sum - w_int)
        tail = sum(dp[: w_min + 1])
        return min(1.0, 2.0 * tail / (1 << n))

    # Normal approximation for n > 25
    mean_w = sum(ranks) / 2.0
    var_w = sum(r * r for r in ranks) / 4.0
    if var_w <= 0.0:
        return 1.0
    z = abs(w_obs - mean_w) / math.sqrt(var_w)
    return min(1.0, math.erfc(z / math.sqrt(2.0)))


def wilcoxon_signed_rank(diffs: Sequence[float]) -> WilcoxonResult:
    """Two-sided paired Wilcoxon signed-rank test on differences (drops zero diffs)."""
    nz = [float(d) for d in diffs if d != 0.0]
    n = len(nz)
    if n == 0:
        return WilcoxonResult(n=0, w_plus=0.0, w_minus=0.0, p_value=1.0, rank_biserial=0.0)
    abs_d = [abs(d) for d in nz]
    ranks = _average_ranks(abs_d)
    w_plus = sum(r for d, r in zip(nz, ranks) if d > 0)
    w_minus = sum(r for d, r in zip(nz, ranks) if d < 0)
    total_rank = w_plus + w_minus
    r_rb = (w_plus - w_minus) / total_rank if total_rank > 0 else 0.0
    p_val = _exact_wilcoxon_p(ranks, w_plus)
    return WilcoxonResult(n=n, w_plus=w_plus, w_minus=w_minus, p_value=p_val, rank_biserial=r_rb)


def holm_adjust(p_values: Sequence[float]) -> list[float]:
    """Holm-Bonferroni step-down adjusted p-values preserving input order."""
    m = len(p_values)
    if m == 0:
        return []
    order = sorted(range(m), key=lambda i: p_values[i])
    adjusted = [0.0] * m
    running_max = 0.0
    for k, idx in enumerate(order):
        scaled = min(1.0, float(p_values[idx]) * (m - k))
        running_max = max(running_max, scaled)
        adjusted[idx] = running_max
    return adjusted


def paired_effect(
    baseline: Sequence[float],
    treatment: Sequence[float],
    seed: int = 0,
    n_boot: int = 10000,
    alpha: float = 0.05,
) -> PairedSummary:
    """Run-level paired effect summary: median(treatment - baseline), bootstrap CI, Wilcoxon."""
    if len(baseline) != len(treatment) or not baseline:
        raise ValueError("baseline and treatment must be non-empty sequences of equal length")
    diffs = [float(b) - float(a) for a, b in zip(baseline, treatment)]
    med_a = statistics.median(baseline)
    med_b = statistics.median(treatment)
    med_diff, ci_lo, ci_hi = bootstrap_median_ci(diffs, n=n_boot, seed=seed, alpha=alpha)
    pct = (med_diff / med_a * 100.0) if med_a != 0 else 0.0
    w = wilcoxon_signed_rank(diffs)
    return PairedSummary(
        n=len(diffs),
        median_a=med_a,
        median_b=med_b,
        median_diff=med_diff,
        pct_change=pct,
        ci_lo=ci_lo,
        ci_hi=ci_hi,
        p_value=w.p_value,
        rank_biserial=w.rank_biserial,
    )


def one_sided_upper_ci(
    values: Sequence[float], n_boot: int = 10000, seed: int = 0, alpha: float = 0.05
) -> float:
    """Deterministic run-level one-sided upper (1 - alpha) bootstrap CI of the median."""
    if not values:
        raise ValueError("values must be non-empty")
    rng = random.Random(seed)
    vals = [float(v) for v in values]
    meds = sorted(statistics.median(rng.choices(vals, k=len(vals))) for _ in range(n_boot))
    idx = min(n_boot - 1, max(0, int((1.0 - alpha) * n_boot) - 1))
    return meds[idx]


def evaluate_h1(
    down_median_s: float,
    up_s: float,
    excess_delay_ratios: Sequence[float],
    seed: int = 0,
) -> HypothesisResult:
    """H1: capacity non-inferiority (down <=3 s, up <=30 s, excess delay <=110% A2 one-sided 95% CI)."""
    upper = one_sided_upper_ci(excess_delay_ratios, seed=seed)
    ok = down_median_s <= 3.0 and up_s <= 30.0 and upper <= 1.10
    return HypothesisResult(
        hypothesis_id="H1",
        status="PASS" if ok else "FAIL",
        detail=f"down={down_median_s:.2f}s (<=3), up={up_s:.2f}s (<=30), upper95={upper:.3f} (<=1.10)",
        metrics={"down_median_s": down_median_s, "up_s": up_s, "excess_delay_upper95": upper},
    )


def evaluate_h2(
    a2s_call_p99_ms: Sequence[float],
    a3_call_p99_ms: Sequence[float],
    bulk_ratios: Sequence[float],
    seed: int = 0,
    holm_p: float | None = None,
) -> HypothesisResult:
    """H2: PASS only if Holm p<0.05 AND CI>0 AND effect>=25% (and bulk >=90% of baseline)."""
    if len(a2s_call_p99_ms) != len(a3_call_p99_ms) or not a2s_call_p99_ms or not bulk_ratios:
        raise ValueError("inputs must be non-empty and matched in length")
    improvements = [a - b for a, b in zip(a2s_call_p99_ms, a3_call_p99_ms)]
    med_imp, ci_lo, ci_hi = bootstrap_median_ci(improvements, seed=seed)
    base_med = statistics.median(a2s_call_p99_ms)
    rel_red = med_imp / base_med if base_med > 0 else 0.0
    bulk_med = statistics.median(bulk_ratios)
    raw_p = wilcoxon_signed_rank(improvements).p_value
    effective_p = raw_p if holm_p is None else holm_p
    ok = effective_p < 0.05 and rel_red >= 0.25 and ci_lo > 0.0 and bulk_med >= 0.90
    return HypothesisResult(
        hypothesis_id="H2",
        status="PASS" if ok else "FAIL",
        detail=(
            f"holm_p={effective_p:.5f} (<0.05), rel_reduction={rel_red:.1%} (>=25%), "
            f"ci_lo={ci_lo:.2f}ms (>0), bulk_ratio={bulk_med:.3f} (>=0.90)"
        ),
        metrics={
            "raw_p": raw_p,
            "holm_p": effective_p,
            "rel_reduction": rel_red,
            "ci_lo_ms": ci_lo,
            "ci_hi_ms": ci_hi,
            "bulk_ratio_median": bulk_med,
        },
    )


def evaluate_h3(
    jain: float,
    min_host: float,
    max_host: float,
    bulk_floor_violations: int,
) -> HypothesisResult:
    """H3: satisfaction-Jain >=0.95, min host >=0.80, min/max >=0.95, bulk >=5% R*."""
    ratio = (min_host / max_host) if max_host > 0 else 0.0
    ok = jain >= 0.95 and min_host >= 0.80 and ratio >= 0.95 and bulk_floor_violations == 0
    return HypothesisResult(
        hypothesis_id="H3",
        status="PASS" if ok else "FAIL",
        detail=(
            f"jain={jain:.3f} (>=0.95), min_host={min_host:.3f} (>=0.80), "
            f"min/max={ratio:.3f} (>=0.95), bulk_violations={bulk_floor_violations}"
        ),
        metrics={
            "jain": jain,
            "min_host": min_host,
            "min_max_ratio": ratio,
            "bulk_floor_violations": bulk_floor_violations,
        },
    )


def evaluate_h4(
    restore_s: float,
    unshaped_s: float,
    f1_f2_detected: int,
    f1_f2_total: int,
    false_reverts_per_hr: float,
    ndp_loss_s: float,
) -> HypothesisResult:
    """H4: restore <=3 s, unshaped <=1 s, F1/F2 10/10, false reverts <=1/hr, NDP loss <=1 s."""
    ok = (
        restore_s <= 3.0
        and unshaped_s <= 1.0
        and f1_f2_total > 0
        and f1_f2_detected == f1_f2_total
        and false_reverts_per_hr <= 1.0
        and ndp_loss_s <= 1.0
    )
    return HypothesisResult(
        hypothesis_id="H4",
        status="PASS" if ok else "FAIL",
        detail=(
            f"restore={restore_s:.2f}s (<=3), unshaped={unshaped_s:.2f}s (<=1), "
            f"F1/F2={f1_f2_detected}/{f1_f2_total}, false_rev/hr={false_reverts_per_hr:.2f}, "
            f"ndp_loss={ndp_loss_s:.2f}s"
        ),
        metrics={
            "restore_s": restore_s,
            "unshaped_s": unshaped_s,
            "f1_f2_detected": f1_f2_detected,
            "f1_f2_total": f1_f2_total,
            "false_reverts_per_hr": false_reverts_per_hr,
            "ndp_loss_s": ndp_loss_s,
        },
    )


def evaluate_h5(
    macro_f1_gain_pts: float,
    ci_lo_pts: float,
    ece: float,
    extra_cpu_pts: float,
) -> HypothesisResult:
    """H5: ML gate (macro-F1 >= +5 pts over B1, CI > 0, ECE <= 0.05, extra CPU <= +1 pt)."""
    ok = macro_f1_gain_pts >= 5.0 and ci_lo_pts > 0.0 and ece <= 0.05 and extra_cpu_pts <= 1.0
    return HypothesisResult(
        hypothesis_id="H5",
        status="PASS" if ok else "FAIL",
        detail=(
            f"f1_gain={macro_f1_gain_pts:.2f} pts (>=5), ci_lo={ci_lo_pts:.2f} (>0), "
            f"ece={ece:.3f} (<=0.05), cpu_delta={extra_cpu_pts:.2f} pts (<=1)"
        ),
        metrics={
            "macro_f1_gain_pts": macro_f1_gain_pts,
            "ci_lo_pts": ci_lo_pts,
            "ece": ece,
            "extra_cpu_pts": extra_cpu_pts,
        },
    )
