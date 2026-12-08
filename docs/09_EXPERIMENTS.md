# 09 Experiments and statistics
Arms: A0 none (state root qdisc+buffer) | A1 static CAKE | A1s +static per-device marks | A2 cake-autorate v3.2.1 (pin tag AND
full commit) | A2s A2+same marks | A3 HARP deterministic | A4 HARP+ML (only if gate passes) | A5 CAKE autorate-ingress (opt) |
A3-H HTB min-rate (conditional). Comparisons: A1vsA1s, A2vsA2s, A2svsA3 (policy value), A3 capacity vs A2 (non-inferiority).
Scenarios: S1-DL/UL (100/20, call 2.5 Mbps + 4-stream ISO/backup) | S1x (25/10, call vs 8-flow backup + updater) |
S2 (100->20 at 60 s, back at 180 s; + seeded 20-100 random walk) | S3 (25 Mbps, 3 ABR TVs + gamer 60 pps + updater) |
S4 lease at 60 s TTL 60 s | S5 kill -9 + malformed tc | S6 IPv6/dual-stack | S7 physical device.
Protocol: 10 paired runs per cell, arm order randomized, seeds per configs/seeds.yaml; freeze HARP and cake-autorate params
(equal tuning budget) before test seeds; pre-register: git tag + SHA-256 of analysis plan BEFORE test runs.
Inference: cluster bootstrap over WHOLE RUNS; Wilcoxon signed-rank on run medians; Holm over 4 primary endpoints; report
median paired difference, effect size, 95% CI; null results included. Primary endpoints: S1x call p99 added RTT; S2 time-to-10%
+ integrated excess delay; S3 gamer p99 + satisfaction-Jain; S5 detection-to-restore.
Targets: H1 capacity non-inferiority; H2 call p99 -25% vs A2s (CI>0) with bulk goodput >=90% of A2s; H3 Jain>=0.95, min host>=0.8,
bulk>=5% R*; H4 restore<=3 s, false reverts<=1/hr; H5 ML gate. Budget ~470-500 runs (~4.5 min each): use tiers + 3-rep smoke mode.
Every output carries label EMULATED (or PHYSICAL DEVICE, EMULATED ISP). Code: src/harp_qos/analysis.py.
