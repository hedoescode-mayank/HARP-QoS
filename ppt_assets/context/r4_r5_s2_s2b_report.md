# R4: S2 Rigorous Capacity-Step Evaluation (`prereg-v3`)

> **Pilot Note (`prereg-v2`, `seeds 201..202`):** Halted at `n=2` after Seed 202 revealed `min_bloat_load_frac=0.20` ignored a `20 Mbps` drop when `dl_rate > 100 Mbps` (`19.6/102.5 = 0.191`). Fixed in `controller.py` (`0.05`); `201..202` excluded from `prereg-v3` (`203..210`, `n=8` fresh unseen seeds).
> **Hash Audit Note:** All `prereg-v3` S2/S2b experiments (`203..210`) ran on frozen commit `5588d61` (`prereg-v3` tag). Later in `R9`, `scripts/run_s2_cell.sh` was edited strictly for zero-`.venv` fresh-clone portability (`.venv/bin/python` -> `env PYTHONPATH=src $HARP_PY`); `configs/analysis_plan_v3.yaml`, `configs/seeds_v3.yaml`, `capacity.py`, `controller.py`, and `verifier.py` still match `results/summary/preregistration_v3.txt` byte-for-byte.

**Provenance label:** `EMULATED (unshare-userns)`, **n = 8** paired seeds `[203, 204, 205, 206, 207, 208, 209, 210]`, `300 s` trace (`t=60 s` 100->20 Mbps, `t=180 s` 20->100 Mbps, `120 s` recovery), randomized arm order per seed.

## 1. Per-Arm Summary (Medians across paired seeds)
| Arm | Goodput (Mbps) | Util | Down Enter (s) | Down Stay-2s (s) | Up 90% R* (s) | Overshoot (s) | Undershoot (Mbit*s) | Added p50/p95/p99 (ms) | Excess Delay Int (ms*s) | Loss (%) | Revoked |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|
| A1 | 58.66 | 0.86 | N/A | N/A | N/A | 120.00 | 0.00 | 1.33 / 239.77 / 251.88 | 25432.35 | 0.04 | 0/8 |
| A2 | 60.52 | 0.89 | 2.06 | 4.85 | 6.63 | 255.60 | 242.70 | 31.33 / 74.10 / 236.07 | 11195.50 | 2.88 | 0/8 |
| A3 | 59.45 | 0.87 | 0.82 | 0.82 | 6.36 | 139.28 | 295.29 | 4.65 / 60.99 / 157.31 | 3971.35 | 0.01 | 0/8 |
| A3b | 59.01 | 0.87 | 0.83 | 0.83 | 8.01 | 133.14 | 362.95 | 3.87 / 20.44 / 29.91 | 2035.25 | 0.03 | 8/8 |

## 2. Paired Non-Inferiority & Effect Comparisons vs A2 (`cake-autorate v3.2.1`)
| Comparison | Metric | Median Diff | 95% Bootstrap CI | Exact Wilcoxon p | Holm Adj p | Goodput Ratio (vs A2) |
|---|---|---:|---|---:|---:|---:|
| A3b vs A2 | integrated_excess_delay_ms_s | -9193.75 (-82.1%) | [-9466.70, -7424.50] | 0.01562 | 0.03125 | 0.973 |
| A3 vs A2 | integrated_excess_delay_ms_s | -7204.80 (-64.4%) | [-8276.30, -5791.60] | 0.00781 | 0.03125 | 0.983 |
| A3b vs A1 | integrated_excess_delay_ms_s | -23304.30 (-91.6%) | [-23611.20, -21729.20] | 0.00781 | 0.03125 | 0.973 |
| A3b vs A2 | added_p99_ms | -195.79 (-82.9%) | [-211.62, -30.74] | 0.19531 | 0.19531 | 0.973 |

## 3. H1 (`prereg-v3`) Gate Decision: **PASS**
- `H1_delay`: down=0.83s (<=3), up=8.01s (<=30), upper95=0.297 (<=1.10)
- `Goodput non-inferiority`: A3b/A2 median = 0.973 (A3/A2 median = 0.983; >= 0.90 required -> PASS)
- Sample size: `n = 8` (`sufficient for Holm`)
- Host VM timer-gap check (`>10s` gap in `canary_h1.jsonl`): A3b seed 208 (97.3s gap)
- Note: ALL `n=8` seeds (`203..210`) are retained in the primary analysis above without exclusion.
- Raw folders: `results/raw/s2_A1_seed203_20261213T143932`, `results/raw/s2_A2_seed203_20261213T142920`, `results/raw/s2_A3_seed203_20261213T142414`, `results/raw/s2_A3b_seed203_20261213T143427`, `results/raw/s2_A1_seed204_20261213T145956`, `results/raw/s2_A2_seed204_20261213T145449`, `results/raw/s2_A3_seed204_20261213T144943`, `results/raw/s2_A3b_seed204_20261213T144438`, `results/raw/s2_A1_seed205_20261213T151621`, `results/raw/s2_A2_seed205_20261213T150608`, `results/raw/s2_A3_seed205_20261213T152126`, `results/raw/s2_A3b_seed205_20261213T151115`, `results/raw/s2_A1_seed206_20261213T153643`, `results/raw/s2_A2_seed206_20261213T154148`, `results/raw/s2_A3_seed206_20261213T152632`, `results/raw/s2_A3b_seed206_20261213T153137`, `results/raw/s2_A1_seed207_20261213T160213`, `results/raw/s2_A2_seed207_20261213T154656`, `results/raw/s2_A3_seed207_20261213T155203`, `results/raw/s2_A3b_seed207_20261213T155708`, `results/raw/s2_A1_seed208_20261213T161309`, `results/raw/s2_A2_seed208_20261213T160802`, `results/raw/s2_A3_seed208_20261213T161814`, `results/raw/s2_A3b_seed208_20261213T162319`, `results/raw/s2_A1_seed209_20261213T162831`, `results/raw/s2_A2_seed209_20261213T163841`, `results/raw/s2_A3_seed209_20261213T163336`, `results/raw/s2_A3b_seed209_20261213T164348`, `results/raw/s2_A1_seed210_20261213T170410`, `results/raw/s2_A2_seed210_20261213T165358`, `results/raw/s2_A3_seed210_20261213T165905`, `results/raw/s2_A3b_seed210_20261213T164853`

# R5: S2b Variable LTE/5G Random-Walk Evaluation (`prereg-v3`)

**Provenance label:** `EMULATED (unshare-userns)`, **n = 8** paired seeds `[203, 204, 205, 206, 207, 208, 209, 210]`, `180 s` seeded random walk `20..100 Mbps`, randomized arm order per seed.

| Arm | Goodput (Mbps) | Util | Overshoot (s) | Undershoot (Mbit*s) | Added p50/p95/p99 (ms) | Excess Delay Int (ms*s) | Loss (%) |
|---|---:|---:|---:|---:|---|---:|---:|
| A1 | 56.48 | 0.90 | 150.50 | 0.00 | 136.66 / 239.07 / 248.94 | 21941.25 | 0.24 |
| A2 | 55.41 | 0.89 | 151.10 | 38.25 | 33.26 / 95.17 / 163.92 | 7156.00 | 4.16 |
| A3b | 49.79 | 0.85 | 85.47 | 134.28 | 3.54 / 48.36 / 139.78 | 1676.30 | 0.02 |

| Comparison | Metric | Median Diff | 95% Bootstrap CI | Exact Wilcoxon p | Holm Adj p (m=4) |
|---|---|---:|---|---:|---:|
| A3b vs A1 (Static CAKE fails variable link) | added_p99_ms | -116.97 (-47.0%) | [-175.49, -66.67] | 0.00781 | 0.03125 |
| A3b vs A1 (Excess delay integral) | integrated_excess_delay_ms_s | -19658.40 (-89.6%) | [-22528.20, -9190.00] | 0.19531 | 0.58594 |
| A3b vs A2 (Added p99) | added_p99_ms | -29.88 (-18.2%) | [-132.96, +8.49] | 0.19531 | 0.58594 |
| A3b vs A2 (Excess delay integral) | integrated_excess_delay_ms_s | -5465.40 (-76.4%) | [-5977.80, -4467.00] | 0.19531 | 0.58594 |

- **S2b goodput ratio A3b / A2 median:** `0.961`
- **Host VM timer-gap check (`>10s` gap in `canary_h1.jsonl`):** A2 seed 205 (41.9s gap), A3b seed 210 (987.6s gap) (ALL `n=8` seeds retained without exclusion)
- Raw folders: `results/raw/s2b_A1_seed203_20261213T172640`, `results/raw/s2b_A2_seed203_20261213T173250`, `results/raw/s2b_A3b_seed203_20261213T172945`, `results/raw/s2b_A1_seed204_20261213T174209`, `results/raw/s2b_A2_seed204_20261213T173557`, `results/raw/s2b_A3b_seed204_20261213T173904`, `results/raw/s2b_A1_seed205_20261213T174820`, `results/raw/s2b_A2_seed205_20261213T174514`, `results/raw/s2b_A3b_seed205_20261213T175125`, `results/raw/s2b_A1_seed206_20261213T175430`, `results/raw/s2b_A2_seed206_20261213T180041`, `results/raw/s2b_A3b_seed206_20261213T175735`, `results/raw/s2b_A1_seed207_20261213T180837`, `results/raw/s2b_A2_seed207_20261213T181143`, `results/raw/s2b_A3b_seed207_20261213T181449`, `results/raw/s2b_A1_seed208_20261213T182101`, `results/raw/s2b_A2_seed208_20261213T181754`, `results/raw/s2b_A3b_seed208_20261213T182406`, `results/raw/s2b_A1_seed209_20261213T183324`, `results/raw/s2b_A2_seed209_20261213T183017`, `results/raw/s2b_A3b_seed209_20261213T182711`, `results/raw/s2b_A1_seed210_20261213T183936`, `results/raw/s2b_A2_seed210_20261213T183629`, `results/raw/s2b_A3b_seed210_20261213T184241`
