# 10 Dashboard + report
Implemented in `src/harp_qos/report.py`, `src/harp_qos/report_extractors.py`, and `templates/dashboard.html`:
- **Six metric families (multi-run aggregates, never last-run overwrites):** Latency (baseline/added RTT p50/p95/p99, excess delay integral) | Jitter (consecutive-RTT diff p95/p99) | Loss (probe/canary loss, burst length, per-tin drops/ECN) | Throughput (DL/UL goodput vs shaper rate & utilisation) | Queue depth (per-tin peak delay, backlog) | Fairness (satisfaction-Jain, min host, bulk share).
- **Four operational panels:** Control state | Policy/intent | Safety | Cost (VM `x86_64` CPU% / peak RSS, `tc change` duration).
- **Interactive vector SVG visualizations (zero external CDN dependencies, Light Radar / Dark NOC themes, synchronized crosshairs):**
  - Complete **Architecture** section (`#sec-architecture`) with Gemini-generated subsystem icons & end-to-end isometric pipeline visual (`templates/assets/*.webp`), 5 module contracts, 7-stage engineering lifecycle (`Stage 1..7`), and interactive 6-tier pipeline & metric attachment map.
  - S2 (300 s step) & S2b (180 s LTE/5G random walk) dual-synchronized rate vs added RTT charts (`n=8` median+IQR & per-seed selector, VM gap callouts, `[Linear | Log10]` RTT scale toggle).
  - R1 root-cause upstream `i-rtr` FIFO queue time-series + drop-shift & `r1_*_fps*` ablation table.
  - R2 `DoNoHarmGuard` dual-canary (`in_class` vs `be_shadow`) auto-revert trace (`30 ms` ceiling).
  - S1x paired per-seed trajectories (`n=10`, highlighting `Seed 108` & `H2 FAIL`) + 10,000-bootstrap 95% CI / Holm-adjusted forest plot.
  - S3-lite per-client throughput vs max-min fair target & fairness-vs-gamer-p99 trade-off scatter (`n=8`).
  - S4 live Intent API lease `diffserv4` tin deltas (`tc_before`/`tc_after`), R11 CAKE sensitivity lollipops, S5/F1-F4/S6 safety gates, VM CPU cost, and D1/D2 classifier boundary.

Source: raw `summary.json`, `controller_trace.jsonl`, `cake-autorate.harp.log*`, `canary_h1.jsonl`, `in_class.live.jsonl`, `be_shadow.live.jsonl`, `tc_stats_end.json`, `emulation_card.txt`, `fault_results.json`, `lease_effect.json`, `results/summary/hypotheses.json`, and `results/summary/d2_evaluation.json`.
No panel may show data it did not read from `results/`; missing data renders explicitly as `NO MEASURED DATA ON DISK`.
Every figure and table carries its provenance badge (`EMULATED`, `PHYSICAL DEVICE, EMULATED ISP`, `SYNTHETIC`, or `PENDING`).

Generate static dashboard:
```bash
PYTHONPATH=src python3 -m harp_qos.report --results-dir results --out results/summary/dashboard.html
```
Judge demo: `scripts/judge_demo.sh` (P8-2): reset, inject compact S1x + S2 down-step + S5 kill, collect, summarize (3 reps = smoke only).
