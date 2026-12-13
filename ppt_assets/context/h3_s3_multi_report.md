# H3 Multi-Seed Statistical Report: S3-Lite Fairness (`prereg-v4`, seeds 301–308, n=8)
**Provenance label:** `EMULATED (unshare-userns, Linux 6.12.101+deb13-amd64, 25/10 Mbps, 15s active, randomized arm order)`.

## 1. Per-Arm Medians Across Paired Seeds 301..308 (n = 8)
| Arm | Satisfaction-Jain (>=0.95) | Min Host Sat (>=0.80) | Updater Median (Mbps) | Gamer Added p99 (ms) | Gamer Loss (%) |
|---|---:|---:|---:|---:|---:|
| A0 | 0.9510 (0.8979–0.9760) | 0.558 | 11.57 | 263.6 | 0.00% |
| A1 | 0.9921 (0.9912–0.9931) | 0.820 | 6.14 | 17.4 | 0.00% |
| A1s | 0.8868 (0.8763–0.8944) | 0.316 | 2.33 | 52.0 | 0.00% |
| A3b | 0.9962 (0.9773–0.9992) | 0.866 | 6.41 | 107.2 | 0.00% |

## 2. Pre-Registered Non-Parametric Paired Contrasts (10,000 Bootstrap, Holm m=3)
| Comparison | Median Diff | % Change | 95% Bootstrap CI | Exact Wilcoxon p | Holm Adj p | Rank-Biserial r |
|---|---:|---:|---|---:|---:|---:|
| A3b vs A1s (sat_jain) | +0.1118 | +12.6% | [+0.0974, +0.1131] | 0.00781 | 0.02344 | +1.00 |
| A3b vs A1s (gamer_added_p99) | +52.9100 | +101.7% | [+3.6500, +126.6300] | 0.03906 | 0.03906 | +0.83 |
| A1s vs A1 (sat_jain starvation) | -0.1053 | -10.6% | [-0.1110, -0.0997] | 0.00781 | 0.02344 | -1.00 |

## 3. H3 Gate Verdict: **PASS**
- `A3b median satisfaction_jain = 0.9962` (target `>= 0.95`)
- `A3b median min_satisfaction = 0.866` (target `>= 0.80`)
- `A3b vs A1s` updater rescue: median `2.33 -> 6.41 Mbps`; `satisfaction_jain Holm p = 0.02344`.
