"""Hand-computable unit tests for stats.py (docs/09_EXPERIMENTS.md, SWARM_PLAN T-B)."""
from __future__ import annotations

import pytest

from harp_qos.stats import (
    evaluate_h1,
    evaluate_h2,
    evaluate_h3,
    evaluate_h4,
    evaluate_h5,
    holm_adjust,
    paired_effect,
    wilcoxon_signed_rank,
)


def test_wilcoxon_exact_hand_computed():
    # n=10 strictly negative differences: W+ = 0, exact two-sided p = 2 / 2^10 = 1/512
    diffs = [-5.0, -6.0, -4.0, -7.0, -5.5, -6.5, -3.0, -4.5, -8.0, -9.0]
    res = wilcoxon_signed_rank(diffs)
    assert res.n == 10
    assert res.w_plus == 0.0
    assert res.p_value == pytest.approx(2.0 / 1024.0)
    assert res.rank_biserial == pytest.approx(-1.0)

    # Symmetric +/- diffs -> p == 1.0
    sym = wilcoxon_signed_rank([1.0, -1.0, 2.0, -2.0])
    assert sym.p_value == pytest.approx(1.0)
    assert sym.rank_biserial == pytest.approx(0.0)

    # All zeros -> degenerate p=1.0, n=0 effective pairs
    zeros = wilcoxon_signed_rank([0.0, 0.0, 0.0])
    assert zeros.n == 0 and zeros.p_value == 1.0


def test_holm_bonferroni_hand_computed():
    # Sorted p = [0.002, 0.01, 0.04, 0.20] -> multipliers [4, 3, 2, 1]
    # Adjusted sorted = [0.008, 0.03, 0.08, 0.20]
    raw = [0.04, 0.002, 0.20, 0.01]
    adj = holm_adjust(raw)
    assert adj == pytest.approx([0.08, 0.008, 0.20, 0.03])

    # Monotonicity clamp: [0.01, 0.012] -> [0.02, 0.02] (Wait: 0.01*2=0.02, 0.012*1=0.012 -> max=0.02)
    assert holm_adjust([0.012, 0.01]) == pytest.approx([0.02, 0.02])


def test_paired_effect_deterministic():
    a = [100.0] * 10
    b = [70.0, 68.0, 72.0, 69.0, 71.0, 70.0, 73.0, 67.0, 74.0, 66.0]
    summary = paired_effect(a, b, seed=42, n_boot=2000)
    assert summary.n == 10
    assert summary.median_diff == pytest.approx(-30.0)
    assert summary.pct_change == pytest.approx(-30.0)
    assert summary.ci_hi < 0.0
    assert summary.p_value == pytest.approx(2.0 / 1024.0)


def test_hypothesis_evaluators_do_not_weaken_targets():
    assert evaluate_h1(down_median_s=2.1, up_s=18.5, excess_delay_ratios=[0.95, 1.02, 1.01, 0.99, 1.04]).status == "PASS"
    assert evaluate_h1(down_median_s=3.2, up_s=18.5, excess_delay_ratios=[1.0] * 5).status == "FAIL"

    # H2 requires Holm p<0.05 AND >=25% call p99 reduction AND 95% CI > 0 AND bulk >=90%
    a2s = [40.0] * 10
    a3 = [28.0] * 10  # 30% lower
    assert evaluate_h2(a2s, a3, bulk_ratios=[0.94] * 10, holm_p=0.008).status == "PASS"
    assert evaluate_h2(a2s, a3, bulk_ratios=[0.94] * 10, holm_p=0.125).status == "FAIL"
    # 20% lower fails pre-registered 25% target
    assert evaluate_h2(a2s, [32.0] * 10, bulk_ratios=[0.95] * 10).status == "FAIL"
    # Bulk starvation fails even if latency improves
    assert evaluate_h2(a2s, a3, bulk_ratios=[0.85] * 10).status == "FAIL"

    assert evaluate_h3(jain=0.96, min_host=0.84, max_host=0.88, bulk_floor_violations=0).status == "PASS"
    assert evaluate_h3(jain=0.96, min_host=0.79, max_host=0.88, bulk_floor_violations=0).status == "FAIL"

    assert evaluate_h4(restore_s=1.8, unshaped_s=0.4, f1_f2_detected=10, f1_f2_total=10,
                       false_reverts_per_hr=0.0, ndp_loss_s=0.2).status == "PASS"
    assert evaluate_h4(restore_s=3.5, unshaped_s=0.4, f1_f2_detected=10, f1_f2_total=10,
                       false_reverts_per_hr=0.0, ndp_loss_s=0.2).status == "FAIL"

    assert evaluate_h5(macro_f1_gain_pts=6.0, ci_lo_pts=1.5, ece=0.03, extra_cpu_pts=0.5).status == "PASS"
    assert evaluate_h5(macro_f1_gain_pts=3.0, ci_lo_pts=0.5, ece=0.03, extra_cpu_pts=0.5).status == "FAIL"
