#!/usr/bin/env python3
"""Analyze prereg-v2 S2 (R4) and S2b (R5) raw results across completed test seeds 201..210."""
from __future__ import annotations

import glob
import json
import statistics
import sys
from pathlib import Path

from harp_qos.stats import (
    evaluate_h1,
    holm_adjust,
    paired_effect,
)

SEEDS_ALL = list(range(203, 211))


def load_scenario(root: Path, scen: str, arms: list[str]) -> tuple[list[int], dict[str, dict[int, dict]]]:
    prefix = scen.lower()
    found_seeds: list[int] = []
    data: dict[str, dict[int, dict]] = {a: {} for a in arms}
    for s in SEEDS_ALL:
        per_arm: dict[str, dict] = {}
        ok = True
        for arm in arms:
            matches = sorted(glob.glob(str(root / f"{prefix}_{arm}_seed{s}_*")))
            if not matches or not (Path(matches[-1]) / "summary.json").is_file():
                ok = False
                break
            rec = json.loads((Path(matches[-1]) / "summary.json").read_text(encoding="utf-8"))
            rec["_raw_dir"] = matches[-1]
            per_arm[arm] = rec
        if ok:
            found_seeds.append(s)
            for arm in arms:
                data[arm][s] = per_arm[arm]
    return found_seeds, data


def med_or_na(vals: list[float | None]) -> str:
    clean = [v for v in vals if v is not None]
    if not clean:
        return "N/A"
    return f"{statistics.median(clean):.2f}"


def summarize_s2(root: Path) -> tuple[list[str], dict]:
    arms = ["A1", "A2", "A3", "A3b"]
    seeds, data = load_scenario(root, "S2", arms)
    lines = [
        "# R4: S2 Rigorous Capacity-Step Evaluation (`prereg-v3`)",
        "",
        "> **Pilot Note (`prereg-v2`, `seeds 201..202`):** Halted at `n=2` after Seed 202 revealed `min_bloat_load_frac=0.20` ignored a `20 Mbps` drop when `dl_rate > 100 Mbps` (`19.6/102.5 = 0.191`). Fixed in `controller.py` (`0.05`); `201..202` excluded from `prereg-v3` (`203..210`, `n=8` fresh unseen seeds).",
        "",
    ]
    if not seeds:
        lines.append("No completed S2 `203..210` seed sets found yet.")
        return lines, {"n": 0, "seeds": []}

    lines.append(
        f"**Provenance label:** `EMULATED (unshare-userns)`, **n = {len(seeds)}** paired seeds `{seeds}`, "
        "`300 s` trace (`t=60 s` 100->20 Mbps, `t=180 s` 20->100 Mbps, `120 s` recovery), randomized arm order per seed."
    )
    lines += [
        "",
        "## 1. Per-Arm Summary (Medians across paired seeds)",
        "| Arm | Goodput (Mbps) | Util | Down Enter (s) | Down Stay-2s (s) | Up 90% R* (s) | Overshoot (s) | Undershoot (Mbit*s) | Added p50/p95/p99 (ms) | Excess Delay Int (ms*s) | Loss (%) | Revoked |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|",
    ]
    for arm in arms:
        rows = [data[arm][s] for s in seeds]
        gp = med_or_na([r["throughput"]["dl_mbps"] for r in rows])
        util = med_or_na([r["throughput"]["utilisation"] for r in rows])
        de = med_or_na([r["control"]["down_enter_s"] for r in rows])
        ds = med_or_na([r["control"]["down_stay2s_s"] for r in rows])
        up = med_or_na([r["control"]["up_to_90pct_r_star_s"] for r in rows])
        ovs = med_or_na([r["control"]["overshoot_s"] for r in rows])
        us = med_or_na([r["control"]["undershoot_lost_goodput_mbit_s"] for r in rows])
        p50 = med_or_na([r["latency"]["added_p50_ms"] for r in rows])
        p95 = med_or_na([r["latency"]["added_p95_ms"] for r in rows])
        p99 = med_or_na([r["latency"]["added_p99_ms"] for r in rows])
        exi = med_or_na([r["latency"]["integrated_excess_delay_ms_s"] for r in rows])
        loss = med_or_na([r["loss"]["loss_pct"] for r in rows])
        revs = sum(1 for r in rows if r["safety"].get("marks_revoked"))
        lines.append(
            f"| {arm} | {gp} | {util} | {de} | {ds} | {up} | {ovs} | {us} | {p50} / {p95} / {p99} | {exi} | {loss} | {revs}/{len(seeds)} |"
        )

    lines += [
        "",
        "## 2. Paired Non-Inferiority & Effect Comparisons vs A2 (`cake-autorate v3.2.1`)",
        "| Comparison | Metric | Median Diff | 95% Bootstrap CI | Exact Wilcoxon p | Holm Adj p | Goodput Ratio (vs A2) |",
        "|---|---|---:|---|---:|---:|---:|",
    ]
    contrasts = [
        ("A3b vs A2", "integrated_excess_delay_ms_s", [data["A2"][s]["latency"]["integrated_excess_delay_ms_s"] for s in seeds], [data["A3b"][s]["latency"]["integrated_excess_delay_ms_s"] for s in seeds]),
        ("A3 vs A2", "integrated_excess_delay_ms_s", [data["A2"][s]["latency"]["integrated_excess_delay_ms_s"] for s in seeds], [data["A3"][s]["latency"]["integrated_excess_delay_ms_s"] for s in seeds]),
        ("A3b vs A1", "integrated_excess_delay_ms_s", [data["A1"][s]["latency"]["integrated_excess_delay_ms_s"] for s in seeds], [data["A3b"][s]["latency"]["integrated_excess_delay_ms_s"] for s in seeds]),
        ("A3b vs A2", "added_p99_ms", [data["A2"][s]["latency"]["added_p99_ms"] for s in seeds], [data["A3b"][s]["latency"]["added_p99_ms"] for s in seeds]),
    ]
    pes = [paired_effect(base, trt, seed=42) for _, _, base, trt in contrasts]
    holms = holm_adjust([pe.p_value for pe in pes])
    gp_a3b = [data["A3b"][s]["throughput"]["dl_mbps"] / data["A2"][s]["throughput"]["dl_mbps"] for s in seeds]
    gp_a3 = [data["A3"][s]["throughput"]["dl_mbps"] / data["A2"][s]["throughput"]["dl_mbps"] for s in seeds]
    for (lbl, metric, _, _), pe, hp in zip(contrasts, pes, holms):
        gpr = statistics.median(gp_a3 if lbl.startswith("A3 ") else gp_a3b)
        lines.append(
            f"| {lbl} | {metric} | {pe.median_diff:+.2f} ({pe.pct_change:+.1f}%) | [{pe.ci_lo:+.2f}, {pe.ci_hi:+.2f}] | {pe.p_value:.5f} | {hp:.5f} | {gpr:.3f} |"
        )

    ratios_a3b = [
        data["A3b"][s]["latency"]["integrated_excess_delay_ms_s"] / max(1e-6, data["A2"][s]["latency"]["integrated_excess_delay_ms_s"])
        for s in seeds
    ]
    ds_a3b = [r["control"]["down_stay2s_s"] for r in [data["A3b"][s] for s in seeds] if r["control"]["down_stay2s_s"] is not None]
    up_a3b = [r["control"]["up_to_90pct_r_star_s"] for r in [data["A3b"][s] for s in seeds] if r["control"]["up_to_90pct_r_star_s"] is not None]
    h1_eval = evaluate_h1(
        down_median_s=statistics.median(ds_a3b) if ds_a3b else 999.0,
        up_s=statistics.median(up_a3b) if up_a3b else 999.0,
        excess_delay_ratios=ratios_a3b,
        seed=42,
    )
    gp_ok = statistics.median(gp_a3b) >= 0.90
    overall_ok = (len(seeds) >= 8) and (h1_eval.status == "PASS") and gp_ok
    lines += [
        "",
        f"## 3. H1 (`prereg-v2`) Gate Decision: **{'PASS' if overall_ok else ('FAIL' if len(seeds) >= 8 else 'PARTIAL')}**",
        f"- `H1_delay`: {h1_eval.detail}",
        f"- `Goodput non-inferiority`: A3b/A2 median = {statistics.median(gp_a3b):.3f} (>= 0.90 required -> {'PASS' if gp_ok else 'FAIL'})",
        f"- Sample size: `n = {len(seeds)}` (`{'sufficient for Holm' if len(seeds) >= 8 else 'needs n>=8'}`)",
        "- Raw folders: " + ", ".join(f"`{data[arm][s]['_raw_dir']}`" for s in seeds for arm in arms),
    ]
    return lines, {
        "n": len(seeds),
        "seeds": seeds,
        "status": "PASS" if overall_ok else ("FAIL" if len(seeds) >= 8 else "PARTIAL"),
        "detail": f"EMULATED S2 (n={len(seeds)} seeds {seeds[0]}..{seeds[-1]}): {h1_eval.detail}, gp_ratio={statistics.median(gp_a3b):.3f} (>=0.90)",
    }


def summarize_s2b(root: Path) -> tuple[list[str], dict]:
    arms = ["A1", "A2", "A3b"]
    seeds, data = load_scenario(root, "S2b", arms)
    lines = ["", "# R5: S2b Variable LTE/5G Random-Walk Evaluation (`prereg-v3`)", ""]
    if not seeds:
        lines.append("No completed S2b `203..210` seed sets found yet.")
        return lines, {"n": 0, "seeds": []}

    lines.append(
        f"**Provenance label:** `EMULATED (unshare-userns)`, **n = {len(seeds)}** paired seeds `{seeds}`, "
        "`180 s` seeded random walk `20..100 Mbps`, randomized arm order per seed."
    )
    lines += [
        "",
        "| Arm | Goodput (Mbps) | Util | Overshoot (s) | Undershoot (Mbit*s) | Added p50/p95/p99 (ms) | Excess Delay Int (ms*s) | Loss (%) |",
        "|---|---:|---:|---:|---:|---|---:|---:|",
    ]
    for arm in arms:
        rows = [data[arm][s] for s in seeds]
        lines.append(
            f"| {arm} | {med_or_na([r['throughput']['dl_mbps'] for r in rows])} | "
            f"{med_or_na([r['throughput']['utilisation'] for r in rows])} | "
            f"{med_or_na([r['control']['overshoot_s'] for r in rows])} | "
            f"{med_or_na([r['control']['undershoot_lost_goodput_mbit_s'] for r in rows])} | "
            f"{med_or_na([r['latency']['added_p50_ms'] for r in rows])} / "
            f"{med_or_na([r['latency']['added_p95_ms'] for r in rows])} / "
            f"{med_or_na([r['latency']['added_p99_ms'] for r in rows])} | "
            f"{med_or_na([r['latency']['integrated_excess_delay_ms_s'] for r in rows])} | "
            f"{med_or_na([r['loss']['loss_pct'] for r in rows])} |"
        )

    contrasts = [
        ("A3b vs A1 (Static CAKE fails variable link)", "added_p99_ms", [data["A1"][s]["latency"]["added_p99_ms"] for s in seeds], [data["A3b"][s]["latency"]["added_p99_ms"] for s in seeds]),
        ("A3b vs A1 (Excess delay integral)", "integrated_excess_delay_ms_s", [data["A1"][s]["latency"]["integrated_excess_delay_ms_s"] for s in seeds], [data["A3b"][s]["latency"]["integrated_excess_delay_ms_s"] for s in seeds]),
        ("A3b vs A2 (Added p99)", "added_p99_ms", [data["A2"][s]["latency"]["added_p99_ms"] for s in seeds], [data["A3b"][s]["latency"]["added_p99_ms"] for s in seeds]),
        ("A3b vs A2 (Excess delay integral)", "integrated_excess_delay_ms_s", [data["A2"][s]["latency"]["integrated_excess_delay_ms_s"] for s in seeds], [data["A3b"][s]["latency"]["integrated_excess_delay_ms_s"] for s in seeds]),
    ]
    pes = [paired_effect(b, t, seed=42) for _, _, b, t in contrasts]
    holms = holm_adjust([pe.p_value for pe in pes])
    gp_ratio = statistics.median([data["A3b"][s]["throughput"]["dl_mbps"] / data["A2"][s]["throughput"]["dl_mbps"] for s in seeds])
    lines += [
        "",
        "| Comparison | Metric | Median Diff | 95% Bootstrap CI | Exact Wilcoxon p | Holm Adj p (m=4) |",
        "|---|---|---:|---|---:|---:|",
    ]
    for (lbl, metric, _, _), pe, hp in zip(contrasts, pes, holms):
        lines.append(
            f"| {lbl} | {metric} | {pe.median_diff:+.2f} ({pe.pct_change:+.1f}%) | [{pe.ci_lo:+.2f}, {pe.ci_hi:+.2f}] | {pe.p_value:.5f} | {hp:.5f} |"
        )
    lines.append(f"\n- **S2b goodput ratio A3b / A2 median:** `{gp_ratio:.3f}`")
    lines.append("- Raw folders: " + ", ".join(f"`{data[arm][s]['_raw_dir']}`" for s in seeds for arm in arms))
    return lines, {"n": len(seeds), "seeds": seeds, "gp_ratio_vs_a2": gp_ratio}


def main() -> None:
    root = Path("results/raw")
    s2_lines, s2_meta = summarize_s2(root)
    s2b_lines, s2b_meta = summarize_s2b(root)

    out_md = Path("results/summary/r4_r5_s2_s2b_report.md")
    out_md.write_text("\n".join(s2_lines + s2b_lines) + "\n", encoding="utf-8")

    if "--update-hypotheses" in sys.argv and s2_meta.get("n", 0) > 0:
        hyp_path = Path("results/summary/hypotheses.json")
        if hyp_path.is_file():
            hyps = json.loads(hyp_path.read_text(encoding="utf-8"))
            for h in hyps:
                if h["id"] == "H1":
                    h["status"] = s2_meta["status"]
                    h["detail"] = s2_meta["detail"]
            hyp_path.write_text(json.dumps(hyps, indent=2) + "\n", encoding="utf-8")

    print(f"Wrote {out_md} (S2 n={s2_meta.get('n')}, S2b n={s2b_meta.get('n')})")


if __name__ == "__main__":
    main()
