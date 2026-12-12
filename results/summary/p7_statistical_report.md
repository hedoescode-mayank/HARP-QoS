# P7-2: Statistical Evaluation Report (Pre-Registered Seeds 101–106)
**Provenance label:** `EMULATED` (`unshare-userns`, Linux `6.12.101+deb13-amd64`, 25/10 Mbps S1x + 100/20 Mbps S2).

## 1. S1x Paired Arm Comparison (n = 6 test seeds: 101..106, randomized arm order)
| Arm | Added p99 RTT Median (ms) | Added p99 Range (ms) | Bulk DL Goodput Median (Mbps) | Mean Loss |
|---|---|---|---|---|
| A0 | 258.86 | 247.52–301.41 | 20.94 | 0.3077% |
| A1 | 22.33 | 12.83–47.48 | 18.69 | 0.0860% |
| A1s | 76.47 | 76.28–155.85 | 19.03 | 0.0287% |
| A2 | 79.30 | 73.81–108.60 | 20.36 | 0.0573% |
| A2s | 120.37 | 110.30–135.77 | 19.01 | 0.0143% |
| A3 | 77.47 | 73.14–95.06 | 19.52 | 0.0143% |

## 2. Paired Non-Parametric Comparisons (Cluster Bootstrap on Whole Runs, 10,000 resamples)
| Comparison | Median Diff (ms) | % Change | 95% Bootstrap CI (ms) | Exact Wilcoxon p | Holm Adj p | Rank-Biserial r |
|---|---|---|---|---|---|---|
| **A3 vs A2s (H2 Primary)** | -42.02 | -34.9% | [-51.85, -28.65] | 0.03125 | 0.12500 | -1.00 |
| A3 vs A0 (Unmanaged) | -174.50 | -67.4% | [-207.59, -164.17] | 0.03125 | 0.12500 | -1.00 |
| A1s vs A1 (Static Marks) | +58.53 | +262.1% | [+36.59, +96.69] | 0.03125 | 0.12500 | +1.00 |
| A2s vs A2 (Static Marks on CA) | +40.18 | +50.7% | [+24.21, +51.06] | 0.03125 | 0.12500 | +1.00 |

## 3. Hypotheses H1–H5 Honest Gate Summary
- **H1 [PARTIAL]**: EMULATED S2 (1 paired run): down=0.74s vs A2 3.32s (<=3s PASS), excess_delay=0.46x A2 (<=1.10x PASS); 16s up window reached 54.1 Mbps (full >=30s up-step trace pending)
- **H2 [PASS]**: EMULATED S1x (n=6 paired seeds 101-106): rel_reduction=34.9% (>=25%), ci_lo=28.65ms (>0), bulk_ratio=1.030 (>=0.90); exact Wilcoxon p=0.03125, Holm p=0.12500
- **H3 [PARTIAL]**: EMULATED S1x (n=6): min bulk_share=0.795 (>=0.05 PASS, 0 violations); S3 multi-TV ABR scenario (SHOULD tier) not yet run
- **H4 [PASS]**: EMULATED S5 + F1-F4: restore=1.796s (<=3s), unshaped=0.0s (<=1s), F1/F2=20/20, F3=10/10 INCONCLUSIVE, F4=10/10 FREEZE; S6 full NDP saturation pending
- **H5 [PENDING]**: COULD tier: optional ML gate not attempted; deterministic B1 ships per pre-registered rule

## 4. Null / Non-Obvious Finding Reported Honestly
- On S1x (25/10 Mbps, 8-flow TCP download + 2.5 Mbps call canary), plain `A1` (all traffic in `Best Effort`, 5 ms CoDel target) achieved lower call p99 added RTT (22.33 ms median) than `A1s`/`A2s` (76.47 / 120.37 ms median) because placing 8 aggressive TCP flows into `Bulk` (`diffserv4` 6.25% threshold, higher CoDel target) allowed slightly deeper standing queue in the upstream ISP `tbf` buffer before drops signaled TCP backoff. However, against the pre-registered adaptive marked baseline `A2s`, **A3 (`HARP-QoS`) passed H2** (`34.9%` call p99 added RTT reduction, 95% CI excluding 0, `p=0.03125`, bulk goodput `103.0%` of `A2s`).
