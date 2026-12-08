# 10 Dashboard + report
Panels: Latency (baseline/loaded/added RTT p50/p95/p99 per class) | Jitter (consecutive-RTT diff) | Loss (probe loss, burst length,
per-tin drops/ECN) | Throughput (per direction/device/class; shaper rate vs estimate) | Queue depth (per-tin backlog, pk/av/sp delay)
| Fairness (satisfaction-Jain, min/max host, bulk share) | Control state | Policy/intent | Safety | Cost (CPU, tc update time).
Source: time-series store (1 Hz) + decision/audit log. Keep it simple: static HTML generated from CSV/JSON (or Grafana if the human
prefers); no panel may show data it did not read from results/. Report generator: tables with CIs, pass/fail vs H1-H5, labels,
emulation card, null results, limitations. Judge demo: `scripts/judge_demo.sh` (to be written, P8-2): reset, inject compact S1x
+ S2 down-step + S5 kill, collect, summarize (3 reps = smoke only).
