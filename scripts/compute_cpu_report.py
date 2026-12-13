#!/usr/bin/env python3
"""Summarize EMULATED VM x86_64 controller CPU & peak RSS overhead (A1 vs A3 vs A3b, seeds 1..5)."""
from __future__ import annotations

import glob
import json
import statistics
from pathlib import Path

SEEDS = [1, 2, 3, 4, 5]
ARMS = ["A1", "A3", "A3b"]


def main() -> None:
    data: dict[str, list[dict]] = {a: [] for a in ARMS}
    for arm in ARMS:
        for seed in SEEDS:
            matches = sorted(glob.glob(f"results/raw/cpu_{arm}_seed{seed}_*"))
            if not matches:
                raise FileNotFoundError(f"Missing CPU run for {arm} seed {seed}")
            data[arm].append(json.loads((Path(matches[-1]) / "summary.json").read_text(encoding="utf-8")))

    lines = [
        "# Controller CPU & Memory Cost Report (Exploratory VM x86_64, n=5 seeds 1..5)",
        "**Provenance label:** `EMULATED (unshare-userns, x86_64 Linux 6.12 VM — NOT physical OpenWrt ARM router CPU)`.",
        "",
        "> Measured via Linux `getrusage(RUSAGE_CHILDREN)` across the `harp_qos.controller` process AND its child `tc change` / `nft flush` invocations during loaded `12 s` `S1x` (`25/10 Mbps`) runs.",
        "",
        "| Arm | Description | Median Controller CPU % (1 core) | Median Peak RSS (MiB) | Median Added Call p99 (ms) | Median Bulk DL (Mbps) |",
        "|---|---|---:|---:|---:|---:|",
    ]
    descs = {
        "A1": "Static CAKE (no userspace control loop)",
        "A3": "Capacity v2 (`20 Hz` prober + `tc` shaper + bulk/voice marks)",
        "A3b": "Capacity v2 + `DoNoHarmGuard` dual-canary auto-revert",
    }
    for arm in ARMS:
        cpus = [r["cost"]["cpu_pct"] for r in data[arm]]
        rss = [r["cost"]["peak_rss_mib"] for r in data[arm]]
        ap99 = [r["latency"]["added_p99_ms"] for r in data[arm]]
        bulk = [r["throughput"]["dl_mbps"] for r in data[arm]]
        lines.append(
            f"| {arm} | {descs[arm]} | {statistics.median(cpus):.2f}% ({min(cpus):.2f}–{max(cpus):.2f}%) | "
            f"{statistics.median(rss):.1f} | {statistics.median(ap99):.1f} | {statistics.median(bulk):.2f} |"
        )
    out_md = Path("results/summary/cpu_overhead_report.md")
    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(out_md.read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
