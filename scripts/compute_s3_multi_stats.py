#!/usr/bin/env python3
"""Compute pre-registered prereg-v4 S3-lite statistics over seeds 301..308 (n=8)."""
from __future__ import annotations

import glob
import json
import statistics
from pathlib import Path

from harp_qos.stats import holm_adjust, paired_effect

SEEDS = [301, 302, 303, 304, 305, 306, 307, 308]
ARMS = ["A0", "A1", "A1s", "A3b"]


def load_runs(root: Path) -> dict[str, dict[int, dict]]:
    data: dict[str, dict[int, dict]] = {a: {} for a in ARMS}
    for arm in ARMS:
        for seed in SEEDS:
            matches = sorted(glob.glob(str(root / f"r7_s3lite_{arm}_seed{seed}_*")))
            if not matches:
                raise FileNotFoundError(f"Missing raw dir for {arm} seed {seed}")
            data[arm][seed] = json.loads((Path(matches[-1]) / "summary.json").read_text(encoding="utf-8"))
    return data


def main() -> None:
    root = Path("results/raw")
    data = load_runs(root)

    jain = {arm: [data[arm][s]["satisfaction_jain"] for s in SEEDS] for arm in ARMS}
    min_sat = {arm: [data[arm][s]["min_satisfaction"] for s in SEEDS] for arm in ARMS}
    updater = {arm: [data[arm][s]["goodputs_mbps"][3] for s in SEEDS] for arm in ARMS}
    gm_p99 = {arm: [data[arm][s]["gamer"]["added_p99_ms"] for s in SEEDS] for arm in ARMS}
    gm_loss = {arm: [data[arm][s]["gamer"]["loss_pct"] for s in SEEDS] for arm in ARMS}

    # 3 pre-registered paired contrasts (Holm m=3)
    contrasts = [
        ("A3b vs A1s (sat_jain)", jain["A1s"], jain["A3b"]),
        ("A3b vs A1s (gamer_added_p99)", gm_p99["A1s"], gm_p99["A3b"]),
        ("A1s vs A1 (sat_jain starvation)", jain["A1"], jain["A1s"]),
    ]
    effects = [paired_effect(a, b, seed=42) for _, a, b in contrasts]
    holm_p = holm_adjust([e.p_value for e in effects])

    med_jain_a3b = statistics.median(jain["A3b"])
    med_min_a3b = statistics.median(min_sat["A3b"])
    h3_pass = bool(med_jain_a3b >= 0.95 and med_min_a3b >= 0.80 and holm_p[0] < 0.05)

    lines = [
        "# H3 Multi-Seed Statistical Report: S3-Lite Fairness (`prereg-v4`, seeds 301–308, n=8)",
        "**Provenance label:** `EMULATED (unshare-userns, Linux 6.12.101+deb13-amd64, 25/10 Mbps, 15s active, randomized arm order)`.",
        "",
        "## 1. Per-Arm Medians Across Paired Seeds 301..308 (n = 8)",
        "| Arm | Satisfaction-Jain (>=0.95) | Min Host Sat (>=0.80) | Updater Median (Mbps) | Gamer Added p99 (ms) | Gamer Loss (%) |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for arm in ARMS:
        lines.append(
            f"| {arm} | {statistics.median(jain[arm]):.4f} ({min(jain[arm]):.4f}–{max(jain[arm]):.4f}) | "
            f"{statistics.median(min_sat[arm]):.3f} | {statistics.median(updater[arm]):.2f} | "
            f"{statistics.median(gm_p99[arm]):.1f} | {statistics.mean(gm_loss[arm]):.2f}% |"
        )

    lines += [
        "",
        "## 2. Pre-Registered Non-Parametric Paired Contrasts (10,000 Bootstrap, Holm m=3)",
        "| Comparison | Median Diff | % Change | 95% Bootstrap CI | Exact Wilcoxon p | Holm Adj p | Rank-Biserial r |",
        "|---|---:|---:|---|---:|---:|---:|",
    ]
    for (lbl, _, _), e, hp in zip(contrasts, effects, holm_p):
        lines.append(
            f"| {lbl} | {e.median_diff:+.4f} | {e.pct_change:+.1f}% | [{e.ci_lo:+.4f}, {e.ci_hi:+.4f}] | "
            f"{e.p_value:.5f} | {hp:.5f} | {e.rank_biserial:+.2f} |"
        )

    lines += [
        "",
        f"## 3. H3 Gate Verdict: **{'PASS' if h3_pass else 'PARTIAL / FAIL'}**",
        f"- `A3b median satisfaction_jain = {med_jain_a3b:.4f}` (target `>= 0.95`)",
        f"- `A3b median min_satisfaction = {med_min_a3b:.3f}` (target `>= 0.80`)",
        f"- `A3b vs A1s` updater rescue: median `{statistics.median(updater['A1s']):.2f} -> {statistics.median(updater['A3b']):.2f} Mbps`; `satisfaction_jain Holm p = {holm_p[0]:.5f}`.",
    ]

    out_md = Path("results/summary/h3_s3_multi_report.md")
    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(out_md.read_text(encoding="utf-8"))

    hyp_p = Path("results/summary/hypotheses.json")
    if hyp_p.is_file():
        hyps = json.loads(hyp_p.read_text(encoding="utf-8"))
        for h in hyps:
            if h["id"] == "H3":
                h["status"] = "PASS" if h3_pass else "PARTIAL"
                h["detail"] = (
                    f"EMULATED S3-lite (n=8 prereg-v4 seeds 301..308): A3b sat_jain={med_jain_a3b:.4f} (>=0.95), "
                    f"min_sat={med_min_a3b:.3f} (>=0.80), A3b vs A1s updater {statistics.median(updater['A1s']):.2f}->{statistics.median(updater['A3b']):.2f}M "
                    f"(Holm p={holm_p[0]:.5f}); S1x min bulk_share=0.753"
                )
        hyp_p.write_text(json.dumps(hyps, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
