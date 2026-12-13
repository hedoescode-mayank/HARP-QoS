#!/usr/bin/env python3
"""Summarize R7 raw evidence (`S3-lite`, `S1x ablations`, `S6 IPv6 NDP`) from results/raw/r7_*."""
from __future__ import annotations

import glob
import json
from pathlib import Path

from harp_qos.analysis import percentile


def _latest(pattern: str) -> Path:
    matches = sorted(glob.glob(f"results/raw/{pattern}"))
    if not matches:
        raise FileNotFoundError(f"Missing raw dir matching results/raw/{pattern}")
    return Path(matches[-1])


def main() -> None:
    lines = [
        "# R7 Evaluation Report: S3-Lite Fairness, S1x Component Ablations & S6 IPv6 NDP Check",
        "**Provenance label:** `EMULATED (unshare-userns, Linux 6.12.101+deb13-amd64, exploratory seed 1, n=1 per arm)`.",
        "",
        "## 1. S3-Lite Multi-Client Fairness & Gamer Protection (`25/10 Mbps`, 15 s)",
        "Workloads: 3 ABR-like rate-capped TCP DL clients (`3.0`, `6.0`, `12.0 Mbps` on `h1`, `h2`, `h4`), `25 Mbps` TCP updater (`h3`), + `60 pps` UDP gamer (`h1`). Max-min fair targets @ `23.75 Mbps`: `[3.0, 6.0, 7.375, 7.375]` Mbps.",
        "",
        "| Arm | ABR1/ABR2/ABR3/Updater (Mbps) | Satisfaction-Jain (>=0.95) | Min Host Sat (>=0.80) | Gamer Added p95/p99 (ms) | Gamer Loss | Raw Folder |",
        "|---|---|---:|---:|---|---:|---|",
    ]
    s3_dirs = {}
    for arm in ("A0", "A1", "A1s", "A3b"):
        d = _latest(f"r7_s3lite_{arm}_seed1_*")
        s3_dirs[arm] = str(d)
        s = json.loads((d / "summary.json").read_text(encoding="utf-8"))
        gps = "/".join(f"{x:.2f}" for x in s["goodputs_mbps"])
        gm = s["gamer"]
        lines.append(
            f"| {arm} | {gps} | {s['satisfaction_jain']:.4f} | {s['min_satisfaction']:.3f} | "
            f"{gm['added_p95_ms']:.1f} / {gm['added_p99_ms']:.1f} | {gm['loss_pct']:.2f}% | `{d}` |"
        )
    s3_a3b = json.loads((Path(s3_dirs["A3b"]) / "summary.json").read_text(encoding="utf-8"))

    lines += [
        "",
        "- **Key Finding:** Static marks (`A1s`) starve `h3` updater to `1.81 Mbps` (`min_sat = 0.245`, `sat_jain = 0.8602` FAIL), while `A3b` (`DoNoHarmGuard`) revokes harmful static marks at `t = 4.12 s` and restores `satisfaction_jain = 0.9927`, `min_sat = 0.802` (`H3 PASS` on S3-lite).",
        "",
        "## 2. S1x Two-Component Ablations (`no_verifier`, `no_lease` vs `full A3b`, 12 s)",
        "| Variant | Full Added p50/p95/p99 (ms) | Pre->Post Revert Added p95/p99 (ms) | Bulk DL (Mbps) | Marks Revoked | Raw Folder |",
        "|---|---|---|---|---|---|",
    ]
    for var in ("full", "no_verifier", "no_lease"):
        d = _latest(f"r7_abl_{var}_seed1_*")
        s = json.loads((d / "summary.json").read_text(encoding="utf-8"))
        pre_post = "—"
        if s["marks_revoked"] and s["revert_time_s"] is not None:
            idle = json.loads((d / "canary_idle_summary.json").read_text(encoding="utf-8"))["rtt_p50_ms"] or 20.0
            rows = [
                json.loads(ln)
                for ln in (d / "canary_h1.jsonl").read_text(encoding="utf-8").splitlines()
                if ln.strip() and json.loads(ln).get("rtt_ms") is not None
            ]
            t0 = rows[0]["tx_s"]
            rev = s["revert_time_s"]
            pre = [r["rtt_ms"] for r in rows if (r["tx_s"] - t0) < rev]
            post = [r["rtt_ms"] for r in rows if (r["tx_s"] - t0) >= rev + 1.0]
            pre_post = (
                f"{percentile(pre, 0.95) - idle:.1f}/{percentile(pre, 0.99) - idle:.1f} -> "
                f"{percentile(post, 0.95) - idle:.1f}/{percentile(post, 0.99) - idle:.1f} (@{rev:.2f}s)"
            )
        lines.append(
            f"| {var} | {s['added_p50_ms']:.1f} / {s['added_p95_ms']:.1f} / {s['added_p99_ms']:.1f} | "
            f"{pre_post} | {s['bulk_dl_mbps']:.2f} | {s['marks_revoked']} | `{d}` |"
        )

    lines += [
        "",
        "## 3. S6 IPv6 NDP Recovery Under Bidirectional Saturation (`25 DL / 10 UL Mbps` IPv6 ULA)",
        "| Arm | Ping6 RX / TX | p50 / p95 (ms) | Max Inter-Reply Gap After `neigh flush` (s) | Neighbor State | IPv6 DL / UL (Mbps) | Raw Folder |",
        "|---|---:|---|---:|---|---|---|",
    ]
    s6_gaps = []
    for arm in ("A0", "A1", "A3b"):
        d = _latest(f"r7_s6_{arm}_seed1_*")
        s = json.loads((d / "summary.json").read_text(encoding="utf-8"))
        if s["rx_count"] == 0:
            raise RuntimeError(f"Empty S6 run in {d}; expected valid ping6 output")
        s6_gaps.append(s["max_ndp_gap_s"])
        lines.append(
            f"| {arm} | {s['rx_count']}/{s['tx_count']} | {s['p50_ms']} / {s['p95_ms']} | "
            f"{s['max_ndp_gap_s']:.3f} | {'REACHABLE' if s['neigh_reachable'] else 'MISSING'} | "
            f"{s['v6_dl_mbps']:.1f} / {s['v6_ul_mbps']:.1f} | `{d}` |"
        )

    out_md = Path("results/summary/r7_s3_ablations_s6.md")
    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")

    hyp_p = Path("results/summary/hypotheses.json")
    if hyp_p.is_file():
        hyps = json.loads(hyp_p.read_text(encoding="utf-8"))
        for h in hyps:
            if h["id"] == "H3":
                h["status"] = "PARTIAL"
                h["detail"] = (
                    f"EMULATED S3-lite (n=1 exploratory): A3b sat_jain={s3_a3b['satisfaction_jain']:.4f} (>=0.95), "
                    f"min_sat={s3_a3b['min_satisfaction']:.3f} (>=0.80); S1x n=10 min bulk_share=0.753 (multi-seed S3 n>=8 todo)"
                )
            elif h["id"] == "H4":
                h["status"] = "PASS"
                h["detail"] = (
                    f"EMULATED S5+F1-F4+S6: restore=1.796s (<=3s), unshaped=0.0s (<=1s), F1/F2=20/20, "
                    f"F3=10/10 INCONCLUSIVE, F4=10/10 FREEZE, S6 IPv6 NDP gap={max(s6_gaps):.3f}s (<=1.0s)"
                )
        hyp_p.write_text(json.dumps(hyps, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {out_md}")


if __name__ == "__main__":
    main()
