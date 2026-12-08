# 10 Dashboard + report
Panels (all 10 implemented in `src/harp_qos/report.py` + `templates/dashboard.html`):
- **Six metric families:** Latency (baseline/loaded/added RTT p50/p95/p99 per class) | Jitter (consecutive-RTT diff p95/p99) | Loss (probe/canary loss, burst length, per-tin drops/ECN) | Throughput (per direction/device/class goodput; shaper rate vs estimated capacity) | Queue depth (per-tin backlog, pk/av/sp delay) | Fairness (satisfaction-Jain, min/max host, bulk share).
- **Four operational panels:** Control state | Policy/intent | Safety | Cost (CPU delta, tc update duration).

Source: time-series / per-run `summary.json`, `emulation_card.txt`, and `results/summary/hypotheses.json`.
No panel may show data it did not read from `results/`; missing data renders explicitly as `NO MEASURED DATA ON DISK`.
Every figure and table carries its provenance badge (`EMULATED`, `PHYSICAL DEVICE, EMULATED ISP`, or `SYNTHETIC`).

Generate static dashboard:
```bash
PYTHONPATH=src python3 -m harp_qos.report --results-dir results --out results/summary/dashboard.html
```
Judge demo: `scripts/judge_demo.sh` (P8-2): reset, inject compact S1x + S2 down-step + S5 kill, collect, summarize (3 reps = smoke only).
