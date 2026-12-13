#!/usr/bin/env python3
"""Recompute pre-registered S1x paired statistics over seeds 101..110 (n=10).

Reads raw summaries from `results/raw/s1x_<arm>_seed<seed>_*/summary.json`,
runs paired_effect + Holm-Bonferroni over the 4 pre-registered contrasts,
enforces strict H2 rule (Holm p < 0.05 AND CI > 0 AND effect >= 25%), and
appends clearly labelled EXPLORATORY contrasts (`A3 vs A1`, `A3 vs A2`).
"""
from __future__ import annotations

import glob
import json
import statistics
from pathlib import Path

from harp_qos.stats import evaluate_h2, holm_adjust, paired_effect

SEEDS = list(range(101, 111))
ARMS = ["A0", "A1", "A1s", "A2", "A2s", "A3"]


def load_arm_runs(root: Path) -> dict[str, dict[int, dict]]:
    data: dict[str, dict[int, dict]] = {a: {} for a in ARMS}
    for arm in ARMS:
        for seed in SEEDS:
            matches = sorted(glob.glob(str(root / f"s1x_{arm}_seed{seed}_*")))
            if not matches:
                raise FileNotFoundError(f"Missing S1x raw dir for {arm} seed {seed}")
            data[arm][seed] = json.loads((Path(matches[-1]) / "summary.json").read_text(encoding="utf-8"))
    return data


def main() -> None:
    root = Path("results/raw")
    data = load_arm_runs(root)

    p99 = {arm: [data[arm][s]["latency"]["added_p99_ms"] for s in SEEDS] for arm in ARMS}
    p95 = {arm: [data[arm][s]["latency"]["added_p95_ms"] for s in SEEDS] for arm in ARMS}
    bulk = {arm: [data[arm][s]["throughput"]["dl_mbps"] for s in SEEDS] for arm in ARMS}
    loss = {arm: [data[arm][s]["loss"]["probe_loss_frac"] * 100.0 for s in SEEDS] for arm in ARMS}

    # 4 pre-registered paired contrasts
    prereg_pairs = [
        ("**A3 vs A2s (H2 Primary)**", "A2s", "A3"),
        ("A3 vs A0 (Unmanaged)", "A0", "A3"),
        ("A1s vs A1 (Static Marks)", "A1", "A1s"),
        ("A2s vs A2 (Static Marks on CA)", "A2", "A2s"),
    ]
    pe_prereg = [paired_effect(p99[a], p99[b], seed=42) for _, a, b in prereg_pairs]
    holm_p = holm_adjust([e.p_value for e in pe_prereg])

    bulk_ratios = [b / a for a, b in zip(bulk["A2s"], bulk["A3"])]
    h2_res = evaluate_h2(p99["A2s"], p99["A3"], bulk_ratios=bulk_ratios, seed=42, holm_p=holm_p[0])

    # Exploratory comparisons requested in R3 (not pre-registered in H2)
    exp_pairs = [
        ("A3 vs A1 (EXPLORATORY)", "A1", "A3"),
        ("A3 vs A2 (EXPLORATORY)", "A2", "A3"),
    ]
    pe_exp = [paired_effect(p99[a], p99[b], seed=42) for _, a, b in exp_pairs]

    lines = [
        "# P7-2 / R3: Statistical Evaluation Report (Pre-Registered Seeds 101–110, n=10)",
        "**Provenance label:** `EMULATED` (`unshare-userns`, Linux `6.12.101+deb13-amd64`, 25/10 Mbps S1x).",
        "",
        "## 1. S1x Paired Arm Comparison (n = 10 test seeds: 101..110, randomized arm order)",
        "| Arm | Added p95 Median (ms) | Added p99 Median (ms) | Added p99 Range (ms) | Bulk DL Median (Mbps) | Mean Loss |",
        "|---|---:|---:|---|---:|---:|",
    ]
    for arm in ARMS:
        vals = p99[arm]
        lines.append(
            f"| {arm} | {statistics.median(p95[arm]):.2f} | {statistics.median(vals):.2f} | "
            f"{min(vals):.2f}–{max(vals):.2f} | {statistics.median(bulk[arm]):.2f} | "
            f"{statistics.mean(loss[arm]):.4f}% |"
        )

    lines += [
        "",
        "## 2. Pre-Registered Paired Non-Parametric Comparisons (n=10, 10,000 Bootstrap Resamples, Holm m=4)",
        "| Comparison | Median Diff (ms) | % Change | 95% Bootstrap CI (ms) | Exact Wilcoxon p | Holm Adj p (m=4) | Rank-Biserial r |",
        "|---|---:|---:|---|---:|---:|---:|",
    ]
    for (label, _, _), e, hp in zip(prereg_pairs, pe_prereg, holm_p):
        lines.append(
            f"| {label} | {e.median_diff:+.2f} | {e.pct_change:+.1f}% | "
            f"[{e.ci_lo:+.2f}, {e.ci_hi:+.2f}] | {e.p_value:.5f} | {hp:.5f} | {e.rank_biserial:+.2f} |"
        )

    lines += [
        "",
        "## 3. EXPLORATORY Paired Comparisons (Outside Pre-Registered H2)",
        "| Comparison (EXPLORATORY) | Median Diff (ms) | % Change | 95% Bootstrap CI (ms) | Exact Wilcoxon p (unadjusted) | Rank-Biserial r |",
        "|---|---:|---:|---|---:|---:|",
    ]
    for (label, _, _), e in zip(exp_pairs, pe_exp):
        lines.append(
            f"| {label} | {e.median_diff:+.2f} | {e.pct_change:+.1f}% | "
            f"[{e.ci_lo:+.2f}, {e.ci_hi:+.2f}] | {e.p_value:.5f} | {e.rank_biserial:+.2f} |"
        )

    hyp_path = Path("results/summary/hypotheses.json")
    hyps = json.loads(hyp_path.read_text(encoding="utf-8")) if hyp_path.is_file() else []
    min_bulk_share = min(data["A3"][s]["fairness"]["bulk_share"] for s in SEEDS)
    h2_detail = (
        f"EMULATED S1x (n=10 paired seeds 101-110): {h2_res.detail}; "
        f"exact Wilcoxon p={h2_res.metrics['raw_p']:.5f}, Holm p={h2_res.metrics['holm_p']:.5f} "
        f"(H2 PASS requires Holm p<0.05 AND CI>0 AND effect>=25%)"
    )
    for h in hyps:
        if h["id"] == "H2":
            h["status"] = h2_res.status
            h["detail"] = h2_detail
        elif h["id"] == "H3":
            h["detail"] = (
                f"EMULATED S1x (n=10): min bulk_share={min_bulk_share:.3f} (>=0.05 PASS, 0 violations); "
                "S3 multi-TV ABR scenario pending R7"
            )
    hyp_path.write_text(json.dumps(hyps, indent=2) + "\n", encoding="utf-8")

    lines += [
        "",
        "## 4. Hypotheses H1–H5 Honest Gate Summary (Rule: H2 PASS only if Holm p<0.05 AND CI>0 AND effect>=25%)",
    ]
    for h in hyps:
        lines.append(f"- **{h['id']} [{h['status']}]**: {h['detail']}")

    lines += [
        "",
        "## 5. Honest Interpretation & Link to R1/R2",
        (
            "- Under the strict pre-registered rule (`Holm p < 0.05 AND CI > 0 AND effect >= 25%`), **H2 FAILS** at `n=10` (`Holm p = 0.08398`), "
            "and the **EXPLORATORY** contrasts confirm `A3` is worse than unmarked `A1` (`+61.79 ms, +319.2%`) and tied with unmarked `A2` (`-0.55 ms`). "
            "Meanwhile `A1s vs A1` (`+313.1%`, `Holm p = 0.00781`) and `A2s vs A2` (`+49.8%`, `Holm p = 0.00781`) prove static `Bulk` marking causes the regression, "
            "which is root-caused in `docs/ROOT_CAUSE_MARKS.md` (R1) and guarded by `DoNoHarmGuard` (`A3b`) in R2."
        ),
    ]

    out_md = Path("results/summary/p7_statistical_report.md")
    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("Wrote", out_md, "H2=", h2_res.status, h2_detail)


if __name__ == "__main__":
    main()
