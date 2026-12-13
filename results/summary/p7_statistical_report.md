# P7-2 / R3: Statistical Evaluation Report (Pre-Registered Seeds 101–110, n=10)
**Provenance label:** `EMULATED` (`unshare-userns`, Linux `6.12.101+deb13-amd64`, 25/10 Mbps S1x).

## 1. S1x Paired Arm Comparison (n = 10 test seeds: 101..110, randomized arm order)
| Arm | Added p95 Median (ms) | Added p99 Median (ms) | Added p99 Range (ms) | Bulk DL Median (Mbps) | Mean Loss |
|---|---:|---:|---|---:|---:|
| A0 | 246.92 | 251.72 | 247.52–339.29 | 20.95 | 0.3435% |
| A1 | 7.50 | 19.36 | 11.87–47.48 | 18.82 | 0.0731% |
| A1s | 64.74 | 77.93 | 76.28–174.60 | 19.06 | 0.0258% |
| A2 | 72.30 | 79.38 | 73.81–108.60 | 20.31 | 0.0602% |
| A2s | 107.80 | 120.47 | 110.30–135.77 | 19.01 | 0.0086% |
| A3 | 65.35 | 81.51 | 73.14–187.32 | 19.46 | 0.0172% |

## 2. Pre-Registered Paired Non-Parametric Comparisons (n=10, 10,000 Bootstrap Resamples, Holm m=4)
| Comparison | Median Diff (ms) | % Change | 95% Bootstrap CI (ms) | Exact Wilcoxon p | Holm Adj p (m=4) | Rank-Biserial r |
|---|---:|---:|---|---:|---:|---:|
| **A3 vs A2s (H2 Primary)** | -39.88 | -33.1% | [-44.40, -28.92] | 0.08398 | 0.08398 | -0.64 |
| A3 vs A0 (Unmanaged) | -171.48 | -68.1% | [-201.99, -163.55] | 0.00195 | 0.00781 | -1.00 |
| A1s vs A1 (Static Marks) | +60.62 | +313.1% | [+51.48, +96.01] | 0.00195 | 0.00781 | +1.00 |
| A2s vs A2 (Static Marks on CA) | +39.51 | +49.8% | [+27.11, +44.55] | 0.00195 | 0.00781 | +1.00 |

## 3. EXPLORATORY Paired Comparisons (Outside Pre-Registered H2)
| Comparison (EXPLORATORY) | Median Diff (ms) | % Change | 95% Bootstrap CI (ms) | Exact Wilcoxon p (unadjusted) | Rank-Biserial r |
|---|---:|---:|---|---:|---:|
| A3 vs A1 (EXPLORATORY) | +61.79 | +319.2% | [+56.29, +72.91] | 0.00195 | +1.00 |
| A3 vs A2 (EXPLORATORY) | -0.55 | -0.7% | [-7.44, +12.63] | 0.92188 | +0.05 |

## 4. Hypotheses H1–H5 Honest Gate Summary (Rule: H2 PASS only if Holm p<0.05 AND CI>0 AND effect>=25%)
- **H1 [PARTIAL]**: EMULATED S2 (1 paired run): down=0.74s vs A2 3.32s (<=3s PASS), excess_delay=0.46x A2 (<=1.10x PASS); 16s up window reached 54.1 Mbps (full >=30s up-step trace pending)
- **H2 [FAIL]**: EMULATED S1x (n=10 paired seeds 101-110): holm_p=0.08398 (<0.05), rel_reduction=33.1% (>=25%), ci_lo=28.92ms (>0), bulk_ratio=1.024 (>=0.90); exact Wilcoxon p=0.08398, Holm p=0.08398 (H2 PASS requires Holm p<0.05 AND CI>0 AND effect>=25%)
- **H3 [PARTIAL]**: EMULATED S1x (n=10): min bulk_share=0.753 (>=0.05 PASS, 0 violations); S3 multi-TV ABR scenario pending R7
- **H4 [PASS]**: EMULATED S5 + F1-F4: restore=1.796s (<=3s), unshaped=0.0s (<=1s), F1/F2=20/20, F3=10/10 INCONCLUSIVE, F4=10/10 FREEZE; S6 full NDP saturation pending
- **H5 [PENDING]**: COULD tier: optional ML gate not attempted; deterministic B1 ships per pre-registered rule

## 5. Honest Interpretation & Link to R1/R2
- Under the strict pre-registered rule (`Holm p < 0.05 AND CI > 0 AND effect >= 25%`), **H2 FAILS** at `n=10` (`Holm p = 0.08398`), and the **EXPLORATORY** contrasts confirm `A3` is worse than unmarked `A1` (`+61.79 ms, +319.2%`) and tied with unmarked `A2` (`-0.55 ms`). Meanwhile `A1s vs A1` (`+313.1%`, `Holm p = 0.00781`) and `A2s vs A2` (`+49.8%`, `Holm p = 0.00781`) prove static `Bulk` marking causes the regression, which is root-caused in `docs/ROOT_CAUSE_MARKS.md` (R1) and guarded by `DoNoHarmGuard` (`A3b`) in R2.
