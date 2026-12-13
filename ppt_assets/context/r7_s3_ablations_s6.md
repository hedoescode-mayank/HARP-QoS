# R7 Evaluation Report: S3-Lite Fairness, S1x Component Ablations & S6 IPv6 NDP Check
**Provenance label:** `EMULATED (unshare-userns, Linux 6.12.101+deb13-amd64, exploratory seed 1, n=1 per arm)`.

## 1. S3-Lite Multi-Client Fairness & Gamer Protection (`25/10 Mbps`, 15 s)
Workloads: 3 ABR-like rate-capped TCP DL clients (`3.0`, `6.0`, `12.0 Mbps` on `h1`, `h2`, `h4`), `25 Mbps` TCP updater (`h3`), + `60 pps` UDP gamer (`h1`). Max-min fair targets @ `23.75 Mbps`: `[3.0, 6.0, 7.375, 7.375]` Mbps.

| Arm | ABR1/ABR2/ABR3/Updater (Mbps) | Satisfaction-Jain (>=0.95) | Min Host Sat (>=0.80) | Gamer Added p95/p99 (ms) | Gamer Loss | Raw Folder |
|---|---|---:|---:|---|---:|---|
| A0 | 1.89/3.67/3.96/13.08 | 0.9285 | 0.494 | 282.0 / 398.3 | 0.00% | `results/raw/r7_s3lite_A0_seed1_20261213T190918` |
| A1 | 3.00/5.76/6.04/6.05 | 0.9920 | 0.820 | 9.8 / 15.6 | 0.00% | `results/raw/r7_s3lite_A1_seed1_20261213T190937` |
| A1s | 3.00/6.00/9.66/1.81 | 0.8602 | 0.245 | 22.9 / 48.9 | 0.00% | `results/raw/r7_s3lite_A1s_seed1_20261213T190956` |
| A3b | 3.00/5.96/7.07/5.92 | 0.9927 | 0.802 | 42.1 / 47.6 | 0.00% | `results/raw/r7_s3lite_A3b_seed1_20261213T191015` |

- **Key Finding:** Static marks (`A1s`) starve `h3` updater to `1.81 Mbps` (`min_sat = 0.245`, `sat_jain = 0.8602` FAIL), while `A3b` (`DoNoHarmGuard`) revokes harmful static marks at `t = 4.12 s` and restores `satisfaction_jain = 0.9927`, `min_sat = 0.802` (`H3 PASS` on S3-lite).

## 2. S1x Two-Component Ablations (`no_verifier`, `no_lease` vs `full A3b`, 12 s)
| Variant | Full Added p50/p95/p99 (ms) | Pre->Post Revert Added p95/p99 (ms) | Bulk DL (Mbps) | Marks Revoked | Raw Folder |
|---|---|---|---|---|---|
| full | 4.2 / 98.4 / 130.4 | 116.6/141.5 -> 43.4/50.4 (@4.09s) | 19.43 | True | `results/raw/r7_abl_full_seed1_20261213T191034` |
| no_verifier | 8.5 / 69.4 / 77.6 | — | 20.17 | False | `results/raw/r7_abl_no_verifier_seed1_20261213T191050` |
| no_lease | 0.9 / 29.6 / 41.9 | — | 19.44 | False | `results/raw/r7_abl_no_lease_seed1_20261213T191106` |

## 3. S6 IPv6 NDP Recovery Under Bidirectional Saturation (`25 DL / 10 UL Mbps` IPv6 ULA)
| Arm | Ping6 RX / TX | p50 / p95 (ms) | Max Inter-Reply Gap After `neigh flush` (s) | Neighbor State | IPv6 DL / UL (Mbps) | Raw Folder |
|---|---:|---|---:|---|---|---|
| A0 | 25/25 | 233.0 / 272.6 | 0.230 | REACHABLE | 17.9 / 9.4 | `results/raw/r7_s6_A0_seed1_20261213T191219` |
| A1 | 25/25 | 22.5 / 23.6 | 0.204 | REACHABLE | 20.4 / 7.6 | `results/raw/r7_s6_A1_seed1_20261213T191231` |
| A3b | 25/25 | 23.6 / 35.4 | 0.427 | REACHABLE | 19.3 / 7.2 | `results/raw/r7_s6_A3b_seed1_20261213T191242` |
