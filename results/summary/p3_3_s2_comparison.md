# P3-3: Live S2 Capacity Controller Comparison — HARP v2 (A3) vs cake-autorate v3.2.1 (A2)
**Provenance label:** `EMULATED` (`unshare-userns`, 100 -> 20 -> 100 Mbps step trace, 2-stream TCP DL + call-shaped UDP canary, 3 reflectors).

| Metric | A2 (`cake-autorate v3.2.1`, `7157e2fe`) | A3 (HARP Capacity v2) | H1 Target / Note |
|---|---|---|---|
| Raw folder | `results/raw/p3_3_s2_A2_cake_autorate_seed2_20261213T035444` | `results/raw/p3_3_s2_A3_seed2_20261208T193218` | |
| Down-step to within 10% of R*=19M (<=20.9M) | 3.32 s | 0.74 s | <= 3.0 s |
| Min shaper rate during 20M step (undershoot) | 12.44 Mbps | 10.83 Mbps | A3 dipped after drain |
| Max shaper rate reached in 16s recovery window | 138.46 Mbps | 54.10 Mbps | 90% R*=85.5M (>16s needed) |
| Canary RTT p50 / p95 / p99 (ms) | 45.74 / 201.04 / 312.61 | 39.19 / 100.21 / 138.73 | Lower p95/p99 on A3 |
| Mean canary excess delay over 27.4ms | 37.29 ms | 17.33 ms | Ratio A3/A2 = 0.46x (<=1.10x) |
| Canary loss fraction | 3.37% | 11.37% | Higher loss on A3 undershoot |
| 2-stream TCP DL goodput (Mbps) | 50.73 | 28.92 | Lower goodput on A3 during ramp |
