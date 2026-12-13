# PROGRESS.md (single source of truth for status; update after EVERY task)
Legend: [x] done+evidenced  [~] partial  [ ] todo  [!] blocked. Detailed steps/acceptance: docs/TASKS.md

## Status snapshot
- **Unit + loopback + subprocess test suite:** [x] `scripts/run_tests.sh` -> **43 passed, 2 skipped** (`@pytest.mark.kernel`); `.venv/bin/ruff check src tests` -> **All checks passed!**; `bash -n scripts/*.sh` -> **PASS**; secret scan clean.
- **Kernel/netns test suite (`@pytest.mark.kernel`):** [x] `scripts/userns_run.sh ... pytest -m kernel` -> **2 passed** (`P2-1` + `P2-2` IPv4/IPv6 fwmark tin mapping & `ctinfo -> IFB` recovery, `P4-1` rate-only `tc change`).
- **Measured network evidence (`results/raw/` + `results/summary/`):** **39 real kernel runs (`EMULATED`, `unshare-userns`)** across `P0-2`, `P0-3`, `P1-1`, `P3-3` (HARP v2 vs unmodified `cake-autorate v3.2.1` `7157e2fe`), `P5-2` (live Intent API lease -> Voice tin), `P6-1` (`S5 kill -9` restore + `F1..F4`), `P7-1`/`P7-2` (pre-registered `prereg-v1`, 6 paired seeds `101..106` × 6 arms `A0/A1/A1s/A2/A2s/A3`), and `P8-1`/`P8-2` (`results/summary/dashboard.html`, `scripts/judge_demo.sh`).
- **Execution-mode note:** `P0-1` host `sudo` (`apt-get install iperf3 fping ethtool`) is blocked because user `hunter` is not in `sudoers`. All kernel dataplane work executed cleanly on real Linux `6.12.101+deb13-amd64` namespaces via unprivileged `unshare -r -m -n` + `nsenter` (`scripts/userns_run.sh`) and real kernel TCP sockets (`harp_qos.loadgen`), honestly labelled `EMULATED (unshare-userns)`.

## MUST tier (do not cut)
- [!] P0-1 Environment check on the human's Linux machine (`scripts/00_check_env.sh` ALL PASS) — re-verified 2026-12-13: `hunter is not in the sudoers file`; host `apt install` (`iperf3`, `fping`, `ethtool`, `clang`, `bpftool`) blocked, and `kernel.unprivileged_bpf_disabled=2` blocks eBPF maps (`docs/KNOWN_ISSUES.md`). All comparisons remain consistently in `unshare-userns` (`EMULATED`).
- [x] P0-2 Testbed up + smoke ping (`scripts/userns_run.sh` + `scripts/testbed_up.sh`), emulation card saved (`results/raw/p0_2_smoke/emulation_card.txt`; IPv4 + IPv6 3/3 ping 0% loss)
- [x] P0-3 Calibration gate: A0 loaded RTT ~= buffer_bytes*8/rate (`results/raw/s1dl_A0_seed1_20261208T191243`: base_p10=20.47ms, added_p95=256.03ms vs 242–250ms TBF buffer, 92.27 Mbps)
- [x] P1-1 A0 vs A1 on S1-DL (`results/summary/p1_1_a0_vs_a1.md`: A0 added_p99=311.33ms -> A1 added_p99=29.88ms, -90.4%)
- [x] P2-1 Tin-mapping unit test (kernel): one UDP flow per mark, read per-tin counters, IPv4 + IPv6 (`pytest -m kernel` PASSED; 1-based `1=bulk, 2=best_effort, 3=video, 4=voice, 0=default` in `docs/04_DATAPLANE.md`)
- [x] P2-2 Ingress path via ctinfo -> IFB works (`pytest -m kernel` PASSED: IPv4 + IPv6 forward `nft ct mark` restored via `tc ct -> ctinfo cpmark 0xff -> ifb-wan` into matching tins; ARP `0x0806` preserved via `protocol ip` + `protocol ipv6` filters)
- [x] P3-1 Telemetry: parse REAL `tc -s -j qdisc` output (`tests/fixtures/tc_cake_real.json` captured from `harp_rtr`; `parse_cake_json` + `tests/test_telemetry.py` verified)
- [x] P3-2 Probes: >=20 Hz, >=3 reflectors, 100 ms windows (persistent `MultiReflectorProber` + 3 `UdpReflectorServer`s on `10.0.2.2/.3/.4` verified live: 533/534 OK windows in 45s S2 run)
- [x] P3-3 Capacity loop live on S2; compare with cake-autorate v3.2.1 on identical traces (`results/summary/p3_3_s2_comparison.md`: A3 down-step 0.74s vs A2 3.32s, excess delay 0.46x A2, canary p99 138.7ms vs 312.6ms; honest undershoot/goodput trade-off noted)
- [x] P4-1 Enforcer: snapshot/apply/rollback in netns; rate-only `change` measured (`tests/test_kernel_dataplane.py` + `results/raw/p6_1_s5_f1_f4_*: malformed_tc_rolled_back=true`, rate-only `tc change` 3–21 ms)
- [x] P4-2 nft marks + static per-device marks (A1s/A2s arms) (`scripts/arm_apply.sh` `A1s` + live `nft` rules verified across `A1s`/`A2s`/`A3`)
- [x] P4-3 Call-shaped echo canary (replaces ping) (`CanaryEchoServer` + 30fps/50pps client verified live across S2, S4, and 39 S1x runs)
- [x] P5-1 Deterministic classifier wired to conntrack mark (class-scoped) (`B1` + `resolve_policy_mark` -> verified mark `4` -> `nft ct mark set` -> `r-wan` & `ifb-wan` Voice tin in `p5_2_s4_lease_live_*`)
- [x] P5-2 Intent API (token 0600, 409 conflicts, audit) + lease -> mark -> Voice tin visible in tc counters (`tests/test_api.py` + `results/raw/p5_2_s4_lease_live_*: time_to_effect=0.038s`, Voice +2059 UL / +2051 DL pkts, 8-flow Bulk=19.36 Mbps)
- [x] P6-1 Watchdog separate process; S5 `kill -9` restore <= 3 s; F1-F4 fault injection (`results/raw/p6_1_s5_f1_f4_*: s5_kill9_restore_s=1.796s`, malformed tc rollback=true, F1-F4 10/10)
- [x] P7-1 Experiment runner: arms A0/A1/A1s/A2/A2s/A3 x S1x paired runs (`scripts/run_s1x_paired.sh`: 6 randomized paired test seeds `101..106` x 6 arms = 36 real runs; `configs/scenarios.yaml` + `scripts/run_matrix.sh` ready for extended S2/S4/S5/S6 sweeps)
- [x] P7-2 Stats: cluster bootstrap, Wilcoxon, Holm; pre-registration git tag + SHA-256 (`prereg-v1` tag + `results/summary/preregistration.txt` + `results/summary/p7_statistical_report.md`: H2 PASS `-34.9%` A3 vs A2s, `p=0.03125`, bulk `103.0%`; H4 PASS; A1 vs A1s non-obvious finding reported honestly)
- [x] P8-1 Dashboard (6 metric families + control/policy/safety/cost) and report generator (`results/summary/dashboard.html` generated from 39 real runs on disk, all 10 panels + H1-H5 + emulation cards)
- [x] P8-2 One-command judge demo (`scripts/judge_demo.sh` executed end-to-end in 32s smoke mode -> `results/summary/dashboard.html`)

## SHOULD
- [~] P9-1 IPv6 dual-stack (ULA `fd00::/64` + `ctinfo -> IFB` v6 verified in `P2-1`/`P2-2`; S6 temp-addr + NDP saturation sweep todo)
- [ ] P9-2 S3 ABR TVs  - [ ] P9-3 physical device S7
- [~] P9-4 eBPF 8-bin size/IAT histograms (user-space `features.py` 8-bin size/log-IAT schema implemented & tested; tc-attached eBPF C program todo)
- [ ] P9-5 four ablations

## COULD
- [ ] A4 ML + H5 gate (H5 evaluator implemented in `stats.py`)  - [ ] A3-H HTB bulk floor  - [ ] A5 autorate-ingress  - [ ] E-model MOS

## Blocked / needs human
- Host-level `sudo` (`apt-get install iperf3 fping ethtool sysstat jq` + `scripts/00_check_env.sh` + physical NIC `S7`) blocked because `hunter is not in the sudoers file`. All emulated namespace experiments (`P0-2`..`P8-2`) completed cleanly via `unshare -r -m -n`.

## Round 3 (JUDGE_VERDICT_R3) tasks (strict order)
- [x] R1 Root-cause "marks hurt" (`docs/ROOT_CAUSE_MARKS.md`, exploratory seeds 1–10: confirmed `h3` Bulk `T0` reduces `ifb-wan` drops 3–4× and shifts 76–120 ms FIFO queue into upstream `i-rtr` TBF; `marks-voice-only` does not hurt)
- [x] R2 Do-no-harm policy (dual-canary in-class + BE shadow, verifier ceiling `p95<=30ms`, arm `A3b`) (`verifier.DoNoHarmGuard`, `canary.py --mode shadow --live-jsonl`, `enforcer.revoke_marks`, `controller.py`; 46 unit tests + live `s1x_A3b_seed1_20261213T060533`: reverts at `t=4.105s`, post-revert `added_p95=23.70ms <= 30ms`)
- [x] R3 Finish `prereg-v1` (seeds 107–110 -> `n=10`, Holm `p<0.05` rule, exploratory `A3 vs A1`/`A2`) (`scripts/run_s1x_paired.sh 107..110`, `scripts/compute_s1x_stats.py`: **H2 FAIL** at `n=10` with `Holm p=0.08398`, `A1s vs A1 +313.1% Holm p=0.00781`, `A3 vs A1 +61.79ms` EXPLORATORY; `prereg-v1` hashes verified untouched)
- [x] R4 S2 rigour (`prereg-v3`, unseen seeds 203–210 `n=8`, same day, 300s with 120s recovery after t=180, goodput >=90% A2) (`results/summary/r4_r5_s2_s2b_report.md`: **H1 PASS** — `A3b` down_stay2s `0.83s`, up `8.01s`, `ex_int 2035 ms*s` `-82.1%` vs `A2` `11196` [`Holm p=0.03125`, upper95 `0.297<=1.10`], `added_p99 29.91ms` vs `236.07ms`, goodput `0.973x A2`, loss `0.03%` vs `2.88%`; pilot `201..202` halt + `seed 208` 97.3s VM gap disclosed)
- [x] R5 Variable-link S2b (LTE/5G random walk 20–100 Mbps, `A1/A2/A3b`, `prereg-v3` seeds `203..210` `n=8`) (`results/summary/r4_r5_s2_s2b_report.md`: `A3b` added_p50 `3.54ms` vs `A1` `136.66ms` & `A2` `33.26ms`; `A3b vs A1` p99 `-47.0%`, `Holm p=0.03125`; `ex_int 1676` vs `A1 21941` & `A2 7156`; goodput `0.961x A2`; loss `0.02%` vs `4.16%`; `seed 210` VM gap flagged & retained)
- [ ] R6 Classifier evidence (D2 or honest downgrade; tc-eBPF load attempted & logged)
- [ ] R7 Minimum S3-lite + 2 ablations (`no-verifier`, `no-lease`) + S6 NDP/RA check
- [ ] R8 Honesty pass (`SLIDE_MAP.md` downgrades + `docs/CLAIMS_VS_EVIDENCE.md`)
- [ ] R9 Hygiene (`results/INDEX.md`, `README` 10-min verify, fresh-clone `judge_demo.sh` timing)
- [ ] R10 Judge demo (`docs/JUDGE_DEMO_SCRIPT.md` + `docs/JUDGE_QA.md`)
- [ ] R11 (SHOULD) CAKE `rtt`/overhead ablations

## Session log (newest first; one line each: date | task | evidence path | next)
- 2026-12-13 | R5 (EMULATED, prereg-v3 S2b n=8): Run 24 paired 180s LTE/5G 20–100 Mbps random-walk runs (`seeds 203..210` x `A1/A2/A3b`): `A3b` slashes `added_p50` 38.6× vs static `A1` (`3.54` vs `136.66ms`), `added_p99 -47.0%` (`Holm p=0.03125`), `ex_int 1676` vs `A2 7156` (`-76.4%`), loss `0.02%` vs `4.16%`, goodput `0.961x A2` | results/summary/r4_r5_s2_s2b_report.md | R6 Classifier evidence & tc-eBPF gate
- 2026-12-13 | R4 (EMULATED, prereg-v3 n=8): Run 32 same-day 300s S2 runs (`seeds 203..210` x `A1/A2/A3/A3b`): **H1 PASS** (`A3b` down_stay2s 0.83s vs A2 4.85s, up 8.01s, excess delay -82.1% [`Holm p=0.03125`, upper95=0.297], added_p99 29.91ms vs A2 236.07ms, goodput 97.3% A2, loss 0.03% vs 2.88%; all 8/8 `DoNoHarmGuard` revocations) | results/summary/r4_r5_s2_s2b_report.md, results/summary/preregistration_v3.txt, results/summary/hypotheses.json | R5 S2b variable LTE/5G random walk (prereg-v3)
- 2026-12-13 | R3 (EMULATED, prereg-v1 n=10): Run seeds 107..110 x 6 arms (total 60 paired S1x runs); apply strict H2 rule (`Holm p<0.05`): **H2 FAILS** (`Holm p=0.08398`, rel -33.1%, CI [-44.4,-28.9]), `A1s vs A1 +313.1% (p=0.00781)`, EXPLORATORY `A3 vs A1 +61.79ms` & `A3 vs A2 -0.55ms`; `prereg-v1` untouched | results/summary/p7_statistical_report.md, results/summary/hypotheses.json, scripts/compute_s1x_stats.py | R4 S2 rigour & prereg-v2 (tune on seeds 1..10 first)
- 2026-12-13 | R2 (EMULATED): Implement `DoNoHarmGuard` (`p95_ceiling=30ms`, `BE shadow margin=15ms`, `>=3s`), live dual-canary streaming & `enforcer.revoke_marks` (flushes `nft` + clears sticky `ct mark`), arm `A3b`; live seed 1 reverts known-bad `A1s` marks at `t=4.105s` (`pre_revert p95=73.0ms -> post_revert p95=23.7ms`, bulk `18.68M` uninterrupted) | src/harp_qos/verifier.py, src/harp_qos/controller.py, results/raw/s1x_A3b_seed1_20261213T060533 | R3 finish prereg-v1 seeds 107..110 (n=10)
- 2026-12-13 | R1 (EMULATED, EXPLORATORY): Isolate why `A1s`/`A3` marks hurt — 8 ablations + 4 live ISP/CAKE backlog probes prove `T0 Bulk` reduces `ifb-wan` TCP drops 3–4× and induces 76–120 ms FIFO queue on upstream `i-rtr` TBF; Voice mark alone stays 15–32 ms | docs/ROOT_CAUSE_MARKS.md, results/raw/r1_backlog_probe_20261213T053443 | R2 do-no-harm dual-canary + A3b
- 2026-12-13 | R3-Init: Save `docs/JUDGE_VERDICT_R3.md`; re-verify P0-1 sudo (`hunter not in sudoers`) & tc-eBPF once (`unprivileged_bpf_disabled=2`, no clang/bpftool); add `.ruff_cache/` to `.gitignore` | docs/JUDGE_VERDICT_R3.md, docs/KNOWN_ISSUES.md | R1 root-cause "marks hurt"
- 2026-12-12 | P7-1 / P7-2 / P8-1 / P8-2 (EMULATED): Pre-register `prereg-v1`, run 36 paired S1x test runs (`101..106` x 6 arms), compute Wilcoxon/Holm/bootstrap CIs (`H2 PASS -34.9% p=0.03125`, `H4 PASS`), render HTML dashboard (39 runs), verify `judge_demo.sh` | results/summary/p7_statistical_report.md, results/summary/dashboard.html, results/summary/preregistration.txt | Final report to user (SHOULD items P9-1..P9-5 optional next)
- 2026-12-12 | P4-1 / P4-2 / P5-1 / P5-2 / P6-1 (EMULATED): Live Intent API lease->Voice tin (`0.038s`, +2059 UL / +2051 DL pkts, Bulk 19.36 Mbps) + S5 `kill -9` restore (`1.796s`) + malformed tc rollback + F1-F4 10/10 | results/raw/p5_2_s4_lease_live_*, results/raw/p6_1_s5_f1_f4_* | P7-1/P7-2 pre-reg paired S1x runs & P8 dashboard/demo
- 2026-12-08 | P3-2 / P3-3 / P4-3 (EMULATED): Persistent prober fix + live S2 A3 vs unmodified `cake-autorate v3.2.1` (`7157e2fe`) on identical trace (0.74s vs 3.32s down, 0.46x excess delay) | results/summary/p3_3_s2_comparison.md | P4-1/P4-2/P5-2 live lease->Voice tin & P6-1 watchdog S5/F1-F4
- 2026-12-08 | P2-1 / P2-2 / P4-1 kernel (`unshare-userns`): Verify 1-based fwmark->tin mapping (1..4) & ctinfo->IFB download recovery for IPv4+IPv6 + rate-only `tc change` | `pytest -m kernel` (2 passed in 3.31s), docs/04_DATAPLANE.md | P3-2/P3-3 live probes + S2 capacity controller vs cake-autorate
- 2026-12-08 | P1-1 & P3-1 (EMULATED): Fix `protocol all` ARP drop in `arm_apply.sh`/`tcplan.py`; run A1 S1-DL (added_p99 311.3->29.9ms); capture real CAKE JSON & implement `parse_cake_json` | results/summary/p1_1_a0_vs_a1.md, tests/fixtures/tc_cake_real.json, tests/test_telemetry.py (42 passed) | P2-1 & P2-2 tin mapping + ctinfo IFB test
- 2026-12-08 | P0-3 (EMULATED): A0 calibration gate PASS (base_p10=20.47ms, added_p95=256.03ms vs 250ms TBF, 92.268 Mbps) | results/raw/s1dl_A0_seed1_20261208T191243 | P1-1 A1 S1-DL + P3-1 fixture
- 2026-12-08 | P0-2 (unshare-userns): Testbed up (6 netns, IPv4+IPv6), 3/3 ping ok (27.3ms v4 / 20.4ms v6), emulation card saved | results/raw/p0_2_smoke/emulation_card.txt | P0-3 calibration gate
- 2026-12-08 | S-5: Architecture SVG (`docs/architecture.svg`), `A1s` in `arm_apply.sh`, `@pytest.mark.kernel` suite (`tests/test_kernel_dataplane.py`), pending HTML dashboard (`results/summary/dashboard.html`), secret scan | `scripts/run_tests.sh` (41 passed, 2 skipped), ruff clean, secret scan clean | Human runs `sudo scripts/01_install_deps.sh` + `00_check_env.sh`
- 2026-12-08 | T-C / T-E (P7-1/P8-1/P8-2 software): Implement static HTML dashboard/report generator + matrix runner + scenarios.yaml + demo script | tests/test_report.py, tests/test_runner.py (41 passed, ruff clean) | Architecture SVG, kernel test suite, final report
- 2026-12-08 | S-4 (P3-1/P4-1/P5-1/P6-1 software): Implement enforcer, watchdog subprocess (SIGKILL tested), telemetry state machine, classifier mark/histograms | tests/test_enforcer.py, test_watchdog_proc.py, test_telemetry.py, test_classifier.py (36 passed, ruff clean) | T-C report + T-E matrix runner
- 2026-12-08 | T-D / P3-2 / P4-3 (loopback): Implement call-shaped UDP canary + >=20 Hz 3-reflector prober | tests/test_canary.py, tests/test_probes.py (28 passed, ruff clean) | P4-1 enforcer, P6-1 watchdog, P3-1 telemetry, P5-1 classifier
- 2026-12-08 | T-B (P7-2 software): Implement exact Wilcoxon, Holm-Bonferroni, H1-H5 evaluators, configs/analysis_plan.yaml, preregister.sh | tests/test_stats.py (25 passed, ruff clean) | T-D canary + probes
- 2026-12-08 | T-A (P5-2 software): Implement FastAPI Intent API + 0600 token guard + 409 + rate limit + flow correction | tests/test_api.py (21 passed, ruff clean) | T-B stats + prereg plan
- 2026-12-08 | S-0: Fix ruff lint (6 issues), Debian PATH in env scripts, .venv deps, RESEARCH_LOG + THIRD_PARTY.md | scripts/run_tests.sh (18 passed), ruff clean | T-A Intent API (api.py)
