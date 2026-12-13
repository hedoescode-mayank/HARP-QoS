# HARP-QoS Results Index (`results/INDEX.md` — R9)

Maps every headline figure, report, and hypothesis gate directly to immutable raw artifacts under `results/raw/`.

## 1. Summary Reports & Pre-Registration Manifests
| Document | Scope | Pre-Reg / Provenance |
|---|---|---|
| `results/summary/dashboard.html` | Interactive HTML dashboard (all 10 panels + hypotheses + emulation cards) | Live-rendered from `results/raw/*/summary.json` |
| `results/summary/p7_statistical_report.md` | S1x paired arm comparison (`A0/A1/A1s/A2/A2s/A3`, `n=10`, seeds `101..110`) + **H2 FAIL** | `prereg-v1` (`results/summary/preregistration.txt`), `EMULATED` |
| `results/summary/r4_r5_s2_s2b_report.md` | S2 300 s (`A1/A2/A3/A3b`, **H1 PASS**) + S2b 180 s LTE/5G random walk (`n=8`, seeds `203..210`) | `prereg-v3` (`results/summary/preregistration_v3.txt`), `EMULATED` |
| `results/summary/r7_s3_ablations_s6.md` | R7 `S3-lite` (`satisfaction_jain`), S1x `no_verifier`/`no_lease` ablations, `S6` IPv6 NDP check | Exploratory (`n=1`, seed `1`), `EMULATED` |
| `results/summary/r11_cake_ablation.md` | R11 CAKE `rtt 20ms`/`300ms`, `overhead 44 mpu 84`, `ack-filter`, `besteffort` ablation | Exploratory (`n=1`, seed `1`), `EMULATED` |
| `docs/ROOT_CAUSE_MARKS.md` | R1 root-cause proof of why `T0 Bulk` degrades upstream `i-rtr` FIFO latency | Exploratory (`n=1`, seed `1`, 12 runs), `EMULATED` |
| `docs/CLASSIFIER_EVIDENCE.md` | R6 honest downgrade (`B1` unit-tested, NO D2/D3 accuracy claim; `tc-eBPF` `PLANNED`) | `UNIT` + `SYNTHETIC D1 (overhead ONLY)` |
| `docs/CLAIMS_VS_EVIDENCE.md` | Complete R8 Claim -> Evidence -> Sample Size -> Label -> Status audit | Combined `EMULATED` / `UNIT` / `BLOCKED` |

## 2. Headline Numbers Mapped to Exact `results/raw/` Folders
| Reported Result | Provenance & n | Exact Raw Folder(s) |
|---|---|---|
| **P0-2 IPv4+IPv6 Testbed Smoke** (0% loss) | `EMULATED`, `n=1` | `results/raw/p0_2_smoke` |
| **P0-3 A0 Calibration Gate** (added p95 `256.0 ms` vs `250 ms` TBF) | `EMULATED`, `n=1` | `results/raw/s1dl_A0_seed1_20261208T191243` |
| **P1-1 A0 vs A1 S1-DL** (`311.3 -> 29.9 ms`, `-90.4%`) | `EMULATED`, `n=2` | `results/raw/s1dl_A0_seed1_20261208T191243`, `results/raw/s1dl_A1_seed1_20261208T191349`, `results/raw/s1dl_A1_seed1_20261208T191519` |
| **P3-3 Exploratory S2** (`A2 v3.2.1 7157e2fe` vs `A3` pilot) | `EMULATED`, `n=3` | `results/raw/p3_3_s2_A2_cake_autorate_seed2_20261213T035444`, `results/raw/p3_3_s2_A3_seed1_20261208T193006`, `results/raw/p3_3_s2_A3_seed2_20261208T193218` |
| **P5-2 S4 Live Lease -> Voice Tin** (`0.038 s` effect, `+2051` DL Voice pkts) | `EMULATED`, `n=1` | `results/raw/p5_2_s4_lease_live_20261213T035649` |
| **P6-1 S5 `kill -9` + F1–F4** (`1.796 s` restore, malformed rollback) | `EMULATED`, `F1-F4 10/10` | `results/raw/p6_1_s5_f1_f4_20261213T035827` |
| **R1 Marks Hurt Ablations** (`diffserv3/4/besteffort/bulk-only/voice-only`) | `EMULATED EXPLORATORY`, `n=8` | `results/raw/r1_A1s_fps0_20261213T053041` .. `results/raw/r1_marks-voice-only_fps30_20261213T053017` (**8 dirs**) |
| **R1 ISP TBF Backlog Probes** (`A1s` `376 KB / 120 ms` vs `A1` `68 KB`) | `EMULATED EXPLORATORY`, `n=4` | `results/raw/r1_backlog_probe_20261213T053443` |
| **R2 `A3b` Live Auto-Revert** (`4.105 s`, `73.0 -> 23.7 ms` added p95) | `EMULATED`, `n=1` | `results/raw/s1x_A3b_seed1_20261213T054030`, `results/raw/s1x_A3b_seed1_20261213T060533` |
| **R3 S1x `prereg-v1` (6 arms × seeds 101..110, H2 FAIL)** | `EMULATED`, `n=60` | `results/raw/s1x_A0_seed101_20261213T040600` .. `results/raw/s1x_A3_seed110_20261213T061217` (**60 dirs**) |
| **R4 Pilot Halted (`prereg-v2` seeds 201..202)** (Seed 202 bug catch) | `EMULATED PILOT`, `n=8` | `results/raw/s2_A1_seed201_20261213T134113` .. `results/raw/s2_A3b_seed202_20261213T140644` (**8 dirs**) |
| **R4 S2 `prereg-v3` (300 s step, seeds 203..210, H1 PASS)** | `EMULATED`, `n=32` | `results/raw/s2_A1_seed203_20261213T143932` .. `results/raw/s2_A3b_seed210_20261213T164853` (**32 dirs**) |
| **R5 S2b `prereg-v3` (180 s LTE walk, seeds 203..210)** | `EMULATED`, `n=24` | `results/raw/s2b_A1_seed203_20261213T172640` .. `results/raw/s2b_A3b_seed210_20261213T184241` (**24 dirs**) |
| **R6 B1 `D1` Overhead/Ablation Check** (`27.8–81.3 us/flow`) | `SYNTHETIC D1 (not accuracy)`, `n=1` | `results/raw/r6_classifier_d1_benchmark` |
| **R7 `S3-lite` ABR+Gamer+Updater** (`A3b sat_jain=0.9927`) | `EMULATED EXPLORATORY`, `n=4` | `results/raw/r7_s3lite_A0_seed1_20261213T190918` .. `results/raw/r7_s3lite_A3b_seed308_20261213T210304` (**36 dirs**) |
| **R7 S1x Ablations (`full` / `no_verifier` / `no_lease`)** | `EMULATED EXPLORATORY`, `n=3` | `results/raw/r7_abl_full_seed1_20261213T191034`, `results/raw/r7_abl_no_lease_seed1_20261213T191106`, `results/raw/r7_abl_no_verifier_seed1_20261213T191050` |
| **R7 `S6` IPv6 NDP Recovery Under Load** (`0.204–0.427 s <= 1 s`) | `EMULATED EXPLORATORY`, `n=3` | `results/raw/r7_s6_A0_seed1_20261213T191219`, `results/raw/r7_s6_A1_seed1_20261213T191231`, `results/raw/r7_s6_A3b_seed1_20261213T191242` |
| **R11 CAKE Param Ablations (`rtt`/`overhead`/`ack-filter`)** | `EMULATED EXPLORATORY`, `n=6` | `results/raw/r11_ack_filter_seed1_20261213T192507` .. `results/raw/r11_rtt300_oceanic_seed1_20261213T192443` (**6 dirs**) |

## 3. Complete Raw Directory Manifest
| Directory | Scenario | Arm / Variant | Seed | Provenance Label | Key Summary |
|---|---|---|---:|---|---|
| `results/raw/cpu_A1_seed1_20261213T204844` | CPU-cost | A1 | 1 | `EMULATED` | added_p99=35.62ms, bulk=18.46M |
| `results/raw/cpu_A1_seed2_20261213T205006` | CPU-cost | A1 | 2 | `EMULATED` | added_p99=22.4ms, bulk=18.68M |
| `results/raw/cpu_A1_seed3_20261213T205022` | CPU-cost | A1 | 3 | `EMULATED` | added_p99=16.59ms, bulk=18.74M |
| `results/raw/cpu_A1_seed4_20261213T205111` | CPU-cost | A1 | 4 | `EMULATED` | added_p99=22.24ms, bulk=18.74M |
| `results/raw/cpu_A1_seed5_20261213T205200` | CPU-cost | A1 | 5 | `EMULATED` | added_p99=23.08ms, bulk=18.76M |
| `results/raw/cpu_A3_seed1_20261213T204917` | CPU-cost | A3 | 1 | `EMULATED` | added_p99=103.63ms, bulk=19.7M |
| `results/raw/cpu_A3_seed2_20261213T204950` | CPU-cost | A3 | 2 | `EMULATED` | added_p99=142.66ms, bulk=20.48M |
| `results/raw/cpu_A3_seed3_20261213T205039` | CPU-cost | A3 | 3 | `EMULATED` | added_p99=131.83ms, bulk=19.96M |
| `results/raw/cpu_A3_seed4_20261213T205128` | CPU-cost | A3 | 4 | `EMULATED` | added_p99=82.44ms, bulk=20.11M |
| `results/raw/cpu_A3_seed5_20261213T205216` | CPU-cost | A3 | 5 | `EMULATED` | added_p99=76.39ms, bulk=19.73M |
| `results/raw/cpu_A3b_seed1_20261213T204901` | CPU-cost | A3b | 1 | `EMULATED` | added_p99=123.73ms, bulk=19.22M |
| `results/raw/cpu_A3b_seed2_20261213T204933` | CPU-cost | A3b | 2 | `EMULATED` | added_p99=76.97ms, bulk=19.3M |
| `results/raw/cpu_A3b_seed3_20261213T205055` | CPU-cost | A3b | 3 | `EMULATED` | added_p99=119.21ms, bulk=19.44M |
| `results/raw/cpu_A3b_seed4_20261213T205143` | CPU-cost | A3b | 4 | `EMULATED` | added_p99=75.91ms, bulk=18.88M |
| `results/raw/cpu_A3b_seed5_20261213T205232` | CPU-cost | A3b | 5 | `EMULATED` | added_p99=90.39ms, bulk=19.7M |
| `results/raw/p0_2_smoke` | (setup / probe) | — | — | `EMULATED` | Support / probe / aborted folder |
| `results/raw/p3_3_s2_A2_cake_autorate_seed2_20261213T035444` | (setup / probe) | — | — | `EMULATED` | Support / probe / aborted folder |
| `results/raw/p3_3_s2_A3_seed1_20261208T193006` | (setup / probe) | — | — | `EMULATED` | Support / probe / aborted folder |
| `results/raw/p3_3_s2_A3_seed2_20261208T193218` | (setup / probe) | — | — | `EMULATED` | Support / probe / aborted folder |
| `results/raw/p5_2_s4_lease_live_20261213T035649` | S4 | lease Voice | 1 | `EMULATED` | time_to_effect=0.038s, tin=voice |
| `results/raw/p6_1_s5_f1_f4_20261213T035827` | S5/F1-F4 | watchdog | 1..10 | `EMULATED` | s5_restore=1.796s, f1=10/10, f4=10/10 |
| `results/raw/r11_ack_filter_seed1_20261213T192507` | R11-CAKE-Ablation | ack_filter | 1 | `EMULATED` | added_p99=13.442ms, bulk=19.47M |
| `results/raw/r11_baseline_internet_rtt100_seed1_20261213T192418` | R11-CAKE-Ablation | baseline_internet_rtt100 | 1 | `EMULATED` | added_p99=40.438ms, bulk=18.84M |
| `results/raw/r11_besteffort_rtt20_seed1_20261213T192520` | R11-CAKE-Ablation | besteffort_rtt20 | 1 | `EMULATED` | added_p99=13.19ms, bulk=18.792M |
| `results/raw/r11_overhead44_mpu84_seed1_20261213T192454` | R11-CAKE-Ablation | overhead44_mpu84 | 1 | `EMULATED` | added_p99=54.452ms, bulk=18.343M |
| `results/raw/r11_rtt20_metro_seed1_20261213T192430` | R11-CAKE-Ablation | rtt20_metro | 1 | `EMULATED` | added_p99=26.027ms, bulk=18.243M |
| `results/raw/r11_rtt300_oceanic_seed1_20261213T192443` | R11-CAKE-Ablation | rtt300_oceanic | 1 | `EMULATED` | added_p99=62.961ms, bulk=19.834M |
| `results/raw/r1_A1s_fps0_20261213T053041` | (setup / probe) | — | — | `EMULATED` | Support / probe / aborted folder |
| `results/raw/r1_A1s_fps15_20261213T053053` | (setup / probe) | — | — | `EMULATED` | Support / probe / aborted folder |
| `results/raw/r1_A1s_fps30_20261213T053029` | (setup / probe) | — | — | `EMULATED` | Support / probe / aborted folder |
| `results/raw/r1_backlog_probe_20261213T053443` | (setup / probe) | — | — | `EMULATED` | Support / probe / aborted folder |
| `results/raw/r1_besteffort_fps30_20261213T052940` | (setup / probe) | — | — | `EMULATED` | Support / probe / aborted folder |
| `results/raw/r1_diffserv3_fps30_20261213T052952` | (setup / probe) | — | — | `EMULATED` | Support / probe / aborted folder |
| `results/raw/r1_diffserv4_fps30_20261213T052927` | (setup / probe) | — | — | `EMULATED` | Support / probe / aborted folder |
| `results/raw/r1_marks-bulk-only_fps30_20261213T053005` | (setup / probe) | — | — | `EMULATED` | Support / probe / aborted folder |
| `results/raw/r1_marks-voice-only_fps30_20261213T053017` | (setup / probe) | — | — | `EMULATED` | Support / probe / aborted folder |
| `results/raw/r6_classifier_d1_benchmark` | — | — | — | `SYNTHETIC` | D1 unit overhead benchmark only |
| `results/raw/r7_abl_full_seed1_20261213T191034` | S1x-ablation | full | 1 | `EMULATED` | see summary.json |
| `results/raw/r7_abl_no_lease_seed1_20261213T191106` | S1x-ablation | no_lease | 1 | `EMULATED` | see summary.json |
| `results/raw/r7_abl_no_verifier_seed1_20261213T191050` | S1x-ablation | no_verifier | 1 | `EMULATED` | see summary.json |
| `results/raw/r7_s3lite_A0_seed1_20261213T190918` | S3-lite | A0 | 1 | `EMULATED` | sat_jain=0.9285, gamer_p99=398.28ms |
| `results/raw/r7_s3lite_A0_seed301_20261213T205414` | S3-lite | A0 | 301 | `EMULATED` | sat_jain=0.976, gamer_p99=292.33ms |
| `results/raw/r7_s3lite_A0_seed302_20261213T205510` | S3-lite | A0 | 302 | `EMULATED` | sat_jain=0.9541, gamer_p99=259.35ms |
| `results/raw/r7_s3lite_A0_seed303_20261213T205607` | S3-lite | A0 | 303 | `EMULATED` | sat_jain=0.9499, gamer_p99=249.84ms |
| `results/raw/r7_s3lite_A0_seed304_20261213T205704` | S3-lite | A0 | 304 | `EMULATED` | sat_jain=0.9365, gamer_p99=275.15ms |
| `results/raw/r7_s3lite_A0_seed305_20261213T205820` | S3-lite | A0 | 305 | `EMULATED` | sat_jain=0.9521, gamer_p99=250.44ms |
| `results/raw/r7_s3lite_A0_seed306_20261213T210032` | S3-lite | A0 | 306 | `EMULATED` | sat_jain=0.9422, gamer_p99=267.88ms |
| `results/raw/r7_s3lite_A0_seed307_20261213T210129` | S3-lite | A0 | 307 | `EMULATED` | sat_jain=0.8979, gamer_p99=270.42ms |
| `results/raw/r7_s3lite_A0_seed308_20261213T210207` | S3-lite | A0 | 308 | `EMULATED` | sat_jain=0.9558, gamer_p99=255.21ms |
| `results/raw/r7_s3lite_A1_seed1_20261213T190937` | S3-lite | A1 | 1 | `EMULATED` | sat_jain=0.992, gamer_p99=15.59ms |
| `results/raw/r7_s3lite_A1_seed301_20261213T205355` | S3-lite | A1 | 301 | `EMULATED` | sat_jain=0.9931, gamer_p99=17.58ms |
| `results/raw/r7_s3lite_A1_seed302_20261213T205433` | S3-lite | A1 | 302 | `EMULATED` | sat_jain=0.9921, gamer_p99=15.17ms |
| `results/raw/r7_s3lite_A1_seed303_20261213T205645` | S3-lite | A1 | 303 | `EMULATED` | sat_jain=0.9912, gamer_p99=30.56ms |
| `results/raw/r7_s3lite_A1_seed304_20261213T205723` | S3-lite | A1 | 304 | `EMULATED` | sat_jain=0.9923, gamer_p99=21.06ms |
| `results/raw/r7_s3lite_A1_seed305_20261213T205917` | S3-lite | A1 | 305 | `EMULATED` | sat_jain=0.9918, gamer_p99=17.28ms |
| `results/raw/r7_s3lite_A1_seed306_20261213T210014` | S3-lite | A1 | 306 | `EMULATED` | sat_jain=0.9921, gamer_p99=23.4ms |
| `results/raw/r7_s3lite_A1_seed307_20261213T210110` | S3-lite | A1 | 307 | `EMULATED` | sat_jain=0.9921, gamer_p99=9.62ms |
| `results/raw/r7_s3lite_A1_seed308_20261213T210226` | S3-lite | A1 | 308 | `EMULATED` | sat_jain=0.992, gamer_p99=9.98ms |
| `results/raw/r7_s3lite_A1s_seed1_20261213T190956` | S3-lite | A1s | 1 | `EMULATED` | sat_jain=0.8602, gamer_p99=48.88ms |
| `results/raw/r7_s3lite_A1s_seed301_20261213T205317` | S3-lite | A1s | 301 | `EMULATED` | sat_jain=0.8934, gamer_p99=103.63ms |
| `results/raw/r7_s3lite_A1s_seed302_20261213T205529` | S3-lite | A1s | 302 | `EMULATED` | sat_jain=0.8843, gamer_p99=42.58ms |
| `results/raw/r7_s3lite_A1s_seed303_20261213T205626` | S3-lite | A1s | 303 | `EMULATED` | sat_jain=0.8802, gamer_p99=64.65ms |
| `results/raw/r7_s3lite_A1s_seed304_20261213T205742` | S3-lite | A1s | 304 | `EMULATED` | sat_jain=0.8876, gamer_p99=32.48ms |
| `results/raw/r7_s3lite_A1s_seed305_20261213T205839` | S3-lite | A1s | 305 | `EMULATED` | sat_jain=0.8944, gamer_p99=66.1ms |
| `results/raw/r7_s3lite_A1s_seed306_20261213T205936` | S3-lite | A1s | 306 | `EMULATED` | sat_jain=0.8763, gamer_p99=42.25ms |
| `results/raw/r7_s3lite_A1s_seed307_20261213T210051` | S3-lite | A1s | 307 | `EMULATED` | sat_jain=0.8909, gamer_p99=44.14ms |
| `results/raw/r7_s3lite_A1s_seed308_20261213T210245` | S3-lite | A1s | 308 | `EMULATED` | sat_jain=0.8861, gamer_p99=59.92ms |
| `results/raw/r7_s3lite_A3b_seed1_20261213T191015` | S3-lite | A3b | 1 | `EMULATED` | sat_jain=0.9927, gamer_p99=47.65ms |
| `results/raw/r7_s3lite_A3b_seed301_20261213T205336` | S3-lite | A3b | 301 | `EMULATED` | sat_jain=0.9908, gamer_p99=82.81ms |
| `results/raw/r7_s3lite_A3b_seed302_20261213T205451` | S3-lite | A3b | 302 | `EMULATED` | sat_jain=0.9965, gamer_p99=101.37ms |
| `results/raw/r7_s3lite_A3b_seed303_20261213T205548` | S3-lite | A3b | 303 | `EMULATED` | sat_jain=0.9959, gamer_p99=172.01ms |
| `results/raw/r7_s3lite_A3b_seed304_20261213T205801` | S3-lite | A3b | 304 | `EMULATED` | sat_jain=0.999, gamer_p99=159.11ms |
| `results/raw/r7_s3lite_A3b_seed305_20261213T205858` | S3-lite | A3b | 305 | `EMULATED` | sat_jain=0.9979, gamer_p99=113.13ms |
| `results/raw/r7_s3lite_A3b_seed306_20261213T205955` | S3-lite | A3b | 306 | `EMULATED` | sat_jain=0.9889, gamer_p99=45.9ms |
| `results/raw/r7_s3lite_A3b_seed307_20261213T210148` | S3-lite | A3b | 307 | `EMULATED` | sat_jain=0.9773, gamer_p99=50.41ms |
| `results/raw/r7_s3lite_A3b_seed308_20261213T210304` | S3-lite | A3b | 308 | `EMULATED` | sat_jain=0.9992, gamer_p99=196.77ms |
| `results/raw/r7_s6_A0_seed1_20261213T191123` | (setup / probe) | — | — | `EMULATED` | Support / probe / aborted folder |
| `results/raw/r7_s6_A0_seed1_20261213T191219` | S6-NDP | A0 | 1 | `EMULATED` | rx=25/25, gap=0.23s |
| `results/raw/r7_s6_A1_seed1_20261213T191126` | (setup / probe) | — | — | `EMULATED` | Support / probe / aborted folder |
| `results/raw/r7_s6_A1_seed1_20261213T191231` | S6-NDP | A1 | 1 | `EMULATED` | rx=25/25, gap=0.204s |
| `results/raw/r7_s6_A3b_seed1_20261213T191242` | S6-NDP | A3b | 1 | `EMULATED` | rx=25/25, gap=0.427s |
| `results/raw/s1dl_A0_seed1_20261208T191243` | (setup / probe) | — | — | `EMULATED` | Support / probe / aborted folder |
| `results/raw/s1dl_A1_seed1_20261208T191349` | (setup / probe) | — | — | `EMULATED` | Support / probe / aborted folder |
| `results/raw/s1dl_A1_seed1_20261208T191519` | (setup / probe) | — | — | `EMULATED` | Support / probe / aborted folder |
| `results/raw/s1x_A0_seed101_20261213T040600` | S1x | A0 | 101 | `EMULATED` | added_p99=301.408ms, bulk=20.684M |
| `results/raw/s1x_A0_seed102_20261213T040651` | S1x | A0 | 102 | `EMULATED` | added_p99=247.522ms, bulk=21.093M |
| `results/raw/s1x_A0_seed103_20261213T040821` | S1x | A0 | 103 | `EMULATED` | added_p99=253.864ms, bulk=20.893M |
| `results/raw/s1x_A0_seed104_20261213T040924` | S1x | A0 | 104 | `EMULATED` | added_p99=249.575ms, bulk=20.991M |
| `results/raw/s1x_A0_seed105_20261213T041054` | S1x | A0 | 105 | `EMULATED` | added_p99=265.213ms, bulk=20.944M |
| `results/raw/s1x_A0_seed106_20261213T041211` | S1x | A0 | 106 | `EMULATED` | added_p99=263.858ms, bulk=20.934M |
| `results/raw/s1x_A0_seed107_20261213T060819` | S1x | A0 | 107 | `EMULATED` | added_p99=339.294ms, bulk=20.567M |
| `results/raw/s1x_A0_seed108_20261213T061013` | S1x | A0 | 108 | `EMULATED` | added_p99=248.142ms, bulk=20.964M |
| `results/raw/s1x_A0_seed109_20261213T061026` | S1x | A0 | 109 | `EMULATED` | added_p99=248.143ms, bulk=21.015M |
| `results/raw/s1x_A0_seed110_20261213T061153` | S1x | A0 | 110 | `EMULATED` | added_p99=248.098ms, bulk=21.158M |
| `results/raw/s1x_A0_seed1_20261213T041401` | S1x | A0 | 1 | `EMULATED` | added_p99=280.093ms, bulk=20.78M |
| `results/raw/s1x_A1_seed101_20261213T040547` | S1x | A1 | 101 | `EMULATED` | added_p99=18.716ms, bulk=18.698M |
| `results/raw/s1x_A1_seed102_20261213T040716` | S1x | A1 | 102 | `EMULATED` | added_p99=12.832ms, bulk=18.842M |
| `results/raw/s1x_A1_seed103_20261213T040834` | S1x | A1 | 103 | `EMULATED` | added_p99=25.945ms, bulk=18.681M |
| `results/raw/s1x_A1_seed104_20261213T040937` | S1x | A1 | 104 | `EMULATED` | added_p99=18.134ms, bulk=18.817M |
| `results/raw/s1x_A1_seed105_20261213T041028` | S1x | A1 | 105 | `EMULATED` | added_p99=31.909ms, bulk=18.592M |
| `results/raw/s1x_A1_seed106_20261213T041133` | S1x | A1 | 106 | `EMULATED` | added_p99=47.476ms, bulk=18.553M |
| `results/raw/s1x_A1_seed107_20261213T060857` | S1x | A1 | 107 | `EMULATED` | added_p99=16.683ms, bulk=18.963M |
| `results/raw/s1x_A1_seed108_20261213T060948` | S1x | A1 | 108 | `EMULATED` | added_p99=27.738ms, bulk=18.818M |
| `results/raw/s1x_A1_seed109_20261213T061038` | S1x | A1 | 109 | `EMULATED` | added_p99=11.865ms, bulk=18.932M |
| `results/raw/s1x_A1_seed110_20261213T061140` | S1x | A1 | 110 | `EMULATED` | added_p99=20.004ms, bulk=18.917M |
| `results/raw/s1x_A1_seed1_20261213T041411` | S1x | A1 | 1 | `EMULATED` | added_p99=31.655ms, bulk=18.391M |
| `results/raw/s1x_A1_seed1_20261213T060550` | S1x | A1 | 1 | `EMULATED` | added_p99=6.96ms, bulk=18.983M |
| `results/raw/s1x_A1s_seed101_20261213T040613` | S1x | A1s | 101 | `EMULATED` | added_p99=76.636ms, bulk=19.071M |
| `results/raw/s1x_A1s_seed102_20261213T040729` | S1x | A1s | 102 | `EMULATED` | added_p99=76.305ms, bulk=19.041M |
| `results/raw/s1x_A1s_seed103_20261213T040808` | S1x | A1s | 103 | `EMULATED` | added_p99=155.855ms, bulk=18.793M |
| `results/raw/s1x_A1s_seed104_20261213T041003` | S1x | A1s | 104 | `EMULATED` | added_p99=77.272ms, bulk=19.027M |
| `results/raw/s1x_A1s_seed105_20261213T041120` | S1x | A1s | 105 | `EMULATED` | added_p99=76.293ms, bulk=18.984M |
| `results/raw/s1x_A1s_seed106_20261213T041223` | S1x | A1s | 106 | `EMULATED` | added_p99=76.276ms, bulk=19.054M |
| `results/raw/s1x_A1s_seed107_20261213T060754` | S1x | A1s | 107 | `EMULATED` | added_p99=78.794ms, bulk=19.061M |
| `results/raw/s1x_A1s_seed108_20261213T060910` | S1x | A1s | 108 | `EMULATED` | added_p99=174.596ms, bulk=19.108M |
| `results/raw/s1x_A1s_seed109_20261213T061103` | S1x | A1s | 109 | `EMULATED` | added_p99=78.632ms, bulk=19.106M |
| `results/raw/s1x_A1s_seed110_20261213T061205` | S1x | A1s | 110 | `EMULATED` | added_p99=78.583ms, bulk=19.076M |
| `results/raw/s1x_A2_seed101_20261213T040510` | S1x | A2 | 101 | `EMULATED` | added_p99=108.603ms, bulk=19.888M |
| `results/raw/s1x_A2_seed102_20261213T040638` | S1x | A2 | 102 | `EMULATED` | added_p99=78.85ms, bulk=20.408M |
| `results/raw/s1x_A2_seed103_20261213T040755` | S1x | A2 | 103 | `EMULATED` | added_p99=73.807ms, bulk=19.953M |
| `results/raw/s1x_A2_seed104_20261213T040950` | S1x | A2 | 104 | `EMULATED` | added_p99=83.843ms, bulk=20.315M |
| `results/raw/s1x_A2_seed105_20261213T041107` | S1x | A2 | 105 | `EMULATED` | added_p99=78.187ms, bulk=20.504M |
| `results/raw/s1x_A2_seed106_20261213T041236` | S1x | A2 | 106 | `EMULATED` | added_p99=79.752ms, bulk=20.542M |
| `results/raw/s1x_A2_seed107_20261213T060831` | S1x | A2 | 107 | `EMULATED` | added_p99=100.827ms, bulk=20.121M |
| `results/raw/s1x_A2_seed108_20261213T060923` | S1x | A2 | 108 | `EMULATED` | added_p99=79.002ms, bulk=20.225M |
| `results/raw/s1x_A2_seed109_20261213T061127` | S1x | A2 | 109 | `EMULATED` | added_p99=80.581ms, bulk=20.394M |
| `results/raw/s1x_A2_seed110_20261213T061241` | S1x | A2 | 110 | `EMULATED` | added_p99=78.662ms, bulk=20.3M |
| `results/raw/s1x_A2s_seed101_20261213T040535` | S1x | A2s | 101 | `EMULATED` | added_p99=130.568ms, bulk=18.818M |
| `results/raw/s1x_A2s_seed102_20261213T040625` | S1x | A2s | 102 | `EMULATED` | added_p99=122.386ms, bulk=19.058M |
| `results/raw/s1x_A2s_seed103_20261213T040847` | S1x | A2s | 103 | `EMULATED` | added_p99=118.356ms, bulk=19.027M |
| `results/raw/s1x_A2s_seed104_20261213T040859` | S1x | A2s | 104 | `EMULATED` | added_p99=110.299ms, bulk=19.152M |
| `results/raw/s1x_A2s_seed105_20261213T041041` | S1x | A2s | 105 | `EMULATED` | added_p99=135.768ms, bulk=18.576M |
| `results/raw/s1x_A2s_seed106_20261213T041159` | S1x | A2s | 106 | `EMULATED` | added_p99=116.579ms, bulk=19.0M |
| `results/raw/s1x_A2s_seed107_20261213T060806` | S1x | A2s | 107 | `EMULATED` | added_p99=127.937ms, bulk=18.354M |
| `results/raw/s1x_A2s_seed108_20261213T061001` | S1x | A2s | 108 | `EMULATED` | added_p99=118.127ms, bulk=19.302M |
| `results/raw/s1x_A2s_seed109_20261213T061115` | S1x | A2s | 109 | `EMULATED` | added_p99=125.926ms, bulk=19.034M |
| `results/raw/s1x_A2s_seed110_20261213T061229` | S1x | A2s | 110 | `EMULATED` | added_p99=118.564ms, bulk=18.853M |
| `results/raw/s1x_A3_seed101_20261213T040523` | S1x | A3 | 101 | `EMULATED` | added_p99=73.136ms, bulk=19.495M |
| `results/raw/s1x_A3_seed102_20261213T040704` | S1x | A3 | 102 | `EMULATED` | added_p99=77.986ms, bulk=20.091M |
| `results/raw/s1x_A3_seed103_20261213T040741` | S1x | A3 | 103 | `EMULATED` | added_p99=95.058ms, bulk=19.546M |
| `results/raw/s1x_A3_seed104_20261213T040912` | S1x | A3 | 104 | `EMULATED` | added_p99=76.287ms, bulk=19.794M |
| `results/raw/s1x_A3_seed105_20261213T041015` | S1x | A3 | 105 | `EMULATED` | added_p99=89.505ms, bulk=18.888M |
| `results/raw/s1x_A3_seed106_20261213T041146` | S1x | A3 | 106 | `EMULATED` | added_p99=76.946ms, bulk=19.299M |
| `results/raw/s1x_A3_seed107_20261213T060844` | S1x | A3 | 107 | `EMULATED` | added_p99=93.387ms, bulk=17.881M |
| `results/raw/s1x_A3_seed108_20261213T060936` | S1x | A3 | 108 | `EMULATED` | added_p99=187.317ms, bulk=19.005M |
| `results/raw/s1x_A3_seed109_20261213T061051` | S1x | A3 | 109 | `EMULATED` | added_p99=84.594ms, bulk=19.424M |
| `results/raw/s1x_A3_seed110_20261213T061217` | S1x | A3 | 110 | `EMULATED` | added_p99=78.432ms, bulk=19.946M |
| `results/raw/s1x_A3_seed1_20261213T041422` | S1x | A3 | 1 | `EMULATED` | added_p99=82.056ms, bulk=19.588M |
| `results/raw/s1x_A3b_seed1_20261213T054030` | S1x | A3b | 1 | `EMULATED` | added_p99=76.784ms, bulk=19.015M |
| `results/raw/s1x_A3b_seed1_20261213T060533` | S1x | A3b | 1 | `EMULATED` | added_p99=73.643ms, bulk=18.685M |
| `results/raw/s2_A1_seed1_20261213T132726` | S2 | A1 | 1 | `EMULATED` | added_p99=245.492ms, bulk=67.939M |
| `results/raw/s2_A1_seed201_20261213T134113` | S2 | A1 | 201 | `EMULATED` | added_p99=274.389ms, bulk=58.457M |
| `results/raw/s2_A1_seed202_20261213T141655` | S2 | A1 | 202 | `EMULATED` | added_p99=246.173ms, bulk=58.6M |
| `results/raw/s2_A1_seed203_20261213T143932` | S2 | A1 | 203 | `EMULATED` | added_p99=252.688ms, bulk=58.764M |
| `results/raw/s2_A1_seed204_20261213T145956` | S2 | A1 | 204 | `EMULATED` | added_p99=251.857ms, bulk=58.188M |
| `results/raw/s2_A1_seed205_20261213T151621` | S2 | A1 | 205 | `EMULATED` | added_p99=252.952ms, bulk=58.387M |
| `results/raw/s2_A1_seed206_20261213T153643` | S2 | A1 | 206 | `EMULATED` | added_p99=265.876ms, bulk=58.488M |
| `results/raw/s2_A1_seed207_20261213T160213` | S2 | A1 | 207 | `EMULATED` | added_p99=246.292ms, bulk=58.987M |
| `results/raw/s2_A1_seed208_20261213T161309` | S2 | A1 | 208 | `EMULATED` | added_p99=251.908ms, bulk=58.565M |
| `results/raw/s2_A1_seed209_20261213T162831` | S2 | A1 | 209 | `EMULATED` | added_p99=246.924ms, bulk=59.373M |
| `results/raw/s2_A1_seed210_20261213T170410` | S2 | A1 | 210 | `EMULATED` | added_p99=246.957ms, bulk=59.389M |
| `results/raw/s2_A2_seed1_20261213T132831` | S2 | A2 | 1 | `EMULATED` | added_p99=311.614ms, bulk=67.776M |
| `results/raw/s2_A2_seed201_20261213T134618` | S2 | A2 | 201 | `EMULATED` | added_p99=232.028ms, bulk=60.239M |
| `results/raw/s2_A2_seed202_20261213T140137` | S2 | A2 | 202 | `EMULATED` | added_p99=284.805ms, bulk=60.312M |
| `results/raw/s2_A2_seed203_20261213T142920` | S2 | A2 | 203 | `EMULATED` | added_p99=217.767ms, bulk=60.49M |
| `results/raw/s2_A2_seed204_20261213T145449` | S2 | A2 | 204 | `EMULATED` | added_p99=237.903ms, bulk=60.817M |
| `results/raw/s2_A2_seed205_20261213T150608` | S2 | A2 | 205 | `EMULATED` | added_p99=357.817ms, bulk=59.814M |
| `results/raw/s2_A2_seed206_20261213T154148` | S2 | A2 | 206 | `EMULATED` | added_p99=230.52ms, bulk=60.504M |
| `results/raw/s2_A2_seed207_20261213T154656` | S2 | A2 | 207 | `EMULATED` | added_p99=238.363ms, bulk=60.531M |
| `results/raw/s2_A2_seed208_20261213T160802` | S2 | A2 | 208 | `EMULATED` | added_p99=121.408ms, bulk=60.4M |
| `results/raw/s2_A2_seed209_20261213T163841` | S2 | A2 | 209 | `EMULATED` | added_p99=237.361ms, bulk=60.604M |
| `results/raw/s2_A2_seed210_20261213T165358` | S2 | A2 | 210 | `EMULATED` | added_p99=234.776ms, bulk=60.775M |
| `results/raw/s2_A3_seed1_20261213T132936` | S2 | A3 | 1 | `EMULATED` | added_p99=112.332ms, bulk=64.803M |
| `results/raw/s2_A3_seed1_20261213T133712` | S2 | A3 | 1 | `EMULATED` | added_p99=78.478ms, bulk=64.257M |
| `results/raw/s2_A3_seed201_20261213T135631` | S2 | A3 | 201 | `EMULATED` | added_p99=84.957ms, bulk=59.483M |
| `results/raw/s2_A3_seed202_20261213T141150` | S2 | A3 | 202 | `EMULATED` | added_p99=245.898ms, bulk=59.407M |
| `results/raw/s2_A3_seed203_20261213T142414` | S2 | A3 | 203 | `EMULATED` | added_p99=151.296ms, bulk=58.72M |
| `results/raw/s2_A3_seed204_20261213T144943` | S2 | A3 | 204 | `EMULATED` | added_p99=219.524ms, bulk=59.274M |
| `results/raw/s2_A3_seed205_20261213T152126` | S2 | A3 | 205 | `EMULATED` | added_p99=171.038ms, bulk=59.178M |
| `results/raw/s2_A3_seed206_20261213T152632` | S2 | A3 | 206 | `EMULATED` | added_p99=154.864ms, bulk=59.513M |
| `results/raw/s2_A3_seed207_20261213T155203` | S2 | A3 | 207 | `EMULATED` | added_p99=159.751ms, bulk=59.43M |
| `results/raw/s2_A3_seed208_20261213T161814` | S2 | A3 | 208 | `EMULATED` | added_p99=84.31ms, bulk=59.74M |
| `results/raw/s2_A3_seed209_20261213T163336` | S2 | A3 | 209 | `EMULATED` | added_p99=66.767ms, bulk=60.033M |
| `results/raw/s2_A3_seed210_20261213T165905` | S2 | A3 | 210 | `EMULATED` | added_p99=208.703ms, bulk=59.478M |
| `results/raw/s2_A3b_seed1_20261213T133041` | S2 | A3b | 1 | `EMULATED` | added_p99=92.236ms, bulk=63.695M |
| `results/raw/s2_A3b_seed1_20261213T133817` | S2 | A3b | 1 | `EMULATED` | added_p99=125.938ms, bulk=62.617M |
| `results/raw/s2_A3b_seed201_20261213T135125` | S2 | A3b | 201 | `EMULATED` | added_p99=70.215ms, bulk=58.004M |
| `results/raw/s2_A3b_seed202_20261213T140644` | S2 | A3b | 202 | `EMULATED` | added_p99=241.405ms, bulk=59.427M |
| `results/raw/s2_A3b_seed203_20261213T143427` | S2 | A3b | 203 | `EMULATED` | added_p99=28.145ms, bulk=59.138M |
| `results/raw/s2_A3b_seed204_20261213T144438` | S2 | A3b | 204 | `EMULATED` | added_p99=207.16ms, bulk=58.891M |
| `results/raw/s2_A3b_seed205_20261213T151115` | S2 | A3b | 205 | `EMULATED` | added_p99=29.208ms, bulk=57.739M |
| `results/raw/s2_A3b_seed206_20261213T153137` | S2 | A3b | 206 | `EMULATED` | added_p99=28.57ms, bulk=59.233M |
| `results/raw/s2_A3b_seed207_20261213T155708` | S2 | A3b | 207 | `EMULATED` | added_p99=26.74ms, bulk=58.426M |
| `results/raw/s2_A3b_seed208_20261213T162319` | S2 | A3b | 208 | `EMULATED` | added_p99=490.837ms, bulk=27.201M |
| `results/raw/s2_A3b_seed209_20261213T164348` | S2 | A3b | 209 | `EMULATED` | added_p99=60.931ms, bulk=59.191M |
| `results/raw/s2_A3b_seed210_20261213T164853` | S2 | A3b | 210 | `EMULATED` | added_p99=30.602ms, bulk=59.893M |
| `results/raw/s2b_A1_seed1_20261213T133306` | S2b | A1 | 1 | `EMULATED` | added_p99=231.158ms, bulk=77.935M |
| `results/raw/s2b_A1_seed203_20261213T172640` | S2b | A1 | 203 | `EMULATED` | added_p99=250.774ms, bulk=51.993M |
| `results/raw/s2b_A1_seed204_20261213T174209` | S2b | A1 | 204 | `EMULATED` | added_p99=248.13ms, bulk=60.332M |
| `results/raw/s2b_A1_seed205_20261213T174820` | S2b | A1 | 205 | `EMULATED` | added_p99=246.904ms, bulk=75.278M |
| `results/raw/s2b_A1_seed206_20261213T175430` | S2b | A1 | 206 | `EMULATED` | added_p99=247.499ms, bulk=48.896M |
| `results/raw/s2b_A1_seed207_20261213T180837` | S2b | A1 | 207 | `EMULATED` | added_p99=252.829ms, bulk=52.416M |
| `results/raw/s2b_A1_seed208_20261213T182101` | S2b | A1 | 208 | `EMULATED` | added_p99=266.604ms, bulk=52.631M |
| `results/raw/s2b_A1_seed209_20261213T183324` | S2b | A1 | 209 | `EMULATED` | added_p99=249.76ms, bulk=60.352M |
| `results/raw/s2b_A1_seed210_20261213T183936` | S2b | A1 | 210 | `EMULATED` | added_p99=245.082ms, bulk=75.815M |
| `results/raw/s2b_A2_seed1_20261213T133410` | S2b | A2 | 1 | `EMULATED` | added_p99=91.869ms, bulk=80.636M |
| `results/raw/s2b_A2_seed203_20261213T173250` | S2b | A2 | 203 | `EMULATED` | added_p99=213.847ms, bulk=51.381M |
| `results/raw/s2b_A2_seed204_20261213T173557` | S2b | A2 | 204 | `EMULATED` | added_p99=120.52ms, bulk=59.901M |
| `results/raw/s2b_A2_seed205_20261213T174514` | S2b | A2 | 205 | `EMULATED` | added_p99=2616.271ms, bulk=58.949M |
| `results/raw/s2b_A2_seed206_20261213T180041` | S2b | A2 | 206 | `EMULATED` | added_p99=147.194ms, bulk=48.462M |
| `results/raw/s2b_A2_seed207_20261213T181143` | S2b | A2 | 207 | `EMULATED` | added_p99=170.127ms, bulk=51.567M |
| `results/raw/s2b_A2_seed208_20261213T181754` | S2b | A2 | 208 | `EMULATED` | added_p99=157.925ms, bulk=51.869M |
| `results/raw/s2b_A2_seed209_20261213T183017` | S2b | A2 | 209 | `EMULATED` | added_p99=118.473ms, bulk=60.012M |
| `results/raw/s2b_A2_seed210_20261213T183629` | S2b | A2 | 210 | `EMULATED` | added_p99=169.921ms, bulk=76.6M |
| `results/raw/s2b_A3b_seed1_20261213T133517` | S2b | A3b | 1 | `EMULATED` | added_p99=41.595ms, bulk=78.148M |
| `results/raw/s2b_A3b_seed203_20261213T172945` | S2b | A3b | 203 | `EMULATED` | added_p99=80.89ms, bulk=49.179M |
| `results/raw/s2b_A3b_seed204_20261213T173904` | S2b | A3b | 204 | `EMULATED` | added_p99=72.639ms, bulk=57.074M |
| `results/raw/s2b_A3b_seed205_20261213T175125` | S2b | A3b | 205 | `EMULATED` | added_p99=133.521ms, bulk=73.3M |
| `results/raw/s2b_A3b_seed206_20261213T175735` | S2b | A3b | 206 | `EMULATED` | added_p99=150.711ms, bulk=46.637M |
| `results/raw/s2b_A3b_seed207_20261213T181449` | S2b | A3b | 207 | `EMULATED` | added_p99=53.418ms, bulk=49.794M |
| `results/raw/s2b_A3b_seed208_20261213T182406` | S2b | A3b | 208 | `EMULATED` | added_p99=146.043ms, bulk=49.787M |
| `results/raw/s2b_A3b_seed209_20261213T182711` | S2b | A3b | 209 | `EMULATED` | added_p99=234.573ms, bulk=57.713M |
| `results/raw/s2b_A3b_seed210_20261213T184241` | S2b | A3b | 210 | `EMULATED` | added_p99=178.411ms, bulk=6.43M |
