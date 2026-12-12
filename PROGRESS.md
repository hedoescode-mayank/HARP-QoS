# PROGRESS.md (single source of truth for status; update after EVERY task)
Legend: [x] done+evidenced  [~] partial  [ ] todo  [!] blocked. Detailed steps/acceptance: docs/TASKS.md

## Status snapshot
- **Software stack + automated tests:** [x] `scripts/run_tests.sh` -> **41 passed, 2 skipped (`@pytest.mark.kernel`)**; `.venv/bin/ruff check src tests` -> **All checks passed!**; `bash -n scripts/*.sh` -> **PASS**; secret scan clean.
  - Completed & tested in software/loopback/subprocess: Capacity v2 (`capacity.py`), LeaseManager (`lease.py`), FastAPI Intent API + 0600 token + 409 + rate limit + flow correction (`api.py`), Verifier + WatchdogLogic (`verifier.py`), separate Watchdog subprocess surviving `SIGKILL` (`watchdog_proc.py`), TransactionalEnforcer + `harp_*` netns SafetyError guard (`enforcer.py`, `tcplan.py`), Call-shaped UDP echo canary (`canary.py`), >=20 Hz 3-reflector prober (`probes.py`), Telemetry state machine (`telemetry.py`), Deterministic classifier + lease mark glue + 8-bin size/log-IAT histograms + privacy hashing (`classifier.py`, `features.py`), Exact Wilcoxon + Holm + H1-H5 gates (`stats.py`), Static HTML dashboard & report generator (`report.py`, `templates/dashboard.html`, `results/summary/dashboard.html` rendered honestly as `PENDING`), Matrix runner + pre-registration guard (`configs/scenarios.yaml`, `configs/analysis_plan.yaml`, `scripts/run_matrix.sh`, `scripts/preregister.sh`, `scripts/run_s2/s4/s5.sh`, `scripts/judge_demo.sh`), Six-tier Architecture SVG (`docs/architecture.svg`), License inventory (`THIRD_PARTY.md`), Local tool/man-page research log (`docs/RESEARCH_LOG.md`).
- **Kernel / network-namespace testbed:** [!] **BLOCKED ON INTERACTIVE `sudo` PASSWORD** (`sudo -n true` -> `sudo: a password is required`) and missing apt packages (`iperf3`, `fping`, `ethtool`, `sysstat`, `jq`). All kernel modules (`sch_cake`, `ifb`, `sch_netem`, `act_ctinfo`, `act_ct`) are confirmed present in `/lib/modules/6.12.101+deb13-amd64/`.
- **Evidence boundary (NO FAKE WORK):** No live network measurement or `tc -s -j` fixture exists yet. Nothing below P0 may be claimed as measured network evidence.

## MUST tier (do not cut)
- [!] P0-1 Environment check on the human's Linux machine (`scripts/00_check_env.sh` ALL PASS) — blocked: needs `sudo` (`scripts/01_install_deps.sh` + `scripts/00_check_env.sh`); kernel modules verified on disk
- [x] P0-2 Testbed up + smoke ping (`scripts/userns_run.sh` + `scripts/testbed_up.sh`), emulation card saved (`results/raw/p0_2_smoke/emulation_card.txt`; IPv4 + IPv6 3/3 ping 0% loss)
- [x] P0-3 Calibration gate: A0 loaded RTT ~= buffer_bytes*8/rate (`results/raw/s1dl_A0_seed1_20261208T191243`: base_p10=20.47ms, added_p50=214.5ms, added_p95=256.0ms vs 242-250ms TBF buffer, 92.27 Mbps)
- [x] P1-1 A0 vs A1 on S1-DL (first before/after, raw files + analysis table) (`results/summary/p1_1_a0_vs_a1.md`: A0 added_p99=311.33ms -> A1 added_p99=29.88ms, -90.4%)
- [x] P2-1 Tin-mapping unit test (kernel): one UDP flow per mark, read per-tin counters, IPv4 + IPv6 (`pytest -m kernel` PASSED on 6.12.101; 1-based mapping `1=bulk, 2=best_effort, 3=video, 4=voice, 0=default` documented in `docs/04_DATAPLANE.md`)
- [x] P2-2 Ingress path via ctinfo -> IFB works (download class recovered), or fall back to post-NAT egress (`pytest -m kernel` PASSED: IPv4 + IPv6 forward `nft ct mark set` restored via `tc ct zone 0 -> ctinfo cpmark 0xff -> ifb-wan` into matching Bulk/BE/Video/Voice tins!)
- [x] P3-1 Telemetry: parse REAL `tc -s -j qdisc` output (fixture captured first) (`tests/fixtures/tc_cake_real.json` captured from `harp_rtr`; `parse_cake_json` + `tests/test_telemetry.py` verified)
- [x] P3-2 Probes: >=20 Hz, >=3 reflectors, 100 ms windows (`MultiReflectorProber` + 3 `UdpReflectorServer`s on `10.0.2.2/.3/.4` verified live in `harp_rtr`, 533/534 OK windows in 45s S2 run)
- [x] P3-3 Capacity loop live on S2; compare with cake-autorate v3.2.1 on identical traces (`results/summary/p3_3_s2_comparison.md`: A3 down-step 0.74s vs A2 3.32s, excess delay 0.46x A2, canary p99 138.7ms vs 312.6ms; honest undershoot/goodput trade-off noted)
- [x] P4-1 Enforcer: snapshot/apply/rollback in netns; rate-only `change` measured (`tests/test_kernel_dataplane.py` + `results/raw/p6_1_s5_f1_f4_*: malformed_tc_rolled_back=true`, rate-only `tc change` 3–21 ms)
- [x] P4-2 nft marks + static per-device marks (A1s/A2s arms) (`scripts/arm_apply.sh` `A1s` + live `nft` rules verified on `harp_rtr` in `p5_2_s4_lease_live_*`)
- [x] P4-3 Call-shaped echo canary (replaces ping) (`CanaryEchoServer` + 30fps/50pps client verified live on S2 `harp_h1 -> harp_srv` with 12,760 packets/run in A2 & A3 raw folders)
- [x] P5-1 Deterministic classifier wired to conntrack mark (class-scoped) (`B1` + `resolve_policy_mark` -> verified 1-based mark `4` -> `nft ct mark set` -> `r-wan` & `ifb-wan` Voice tin in `p5_2_s4_lease_live_*`)
- [x] P5-2 Intent API (token 0600, 409 conflicts, audit) + lease -> mark -> Voice tin visible in tc counters (`results/raw/p5_2_s4_lease_live_*: time_to_effect=0.038s`, Voice +2059 UL / +2051 DL pkts, 8-flow Bulk=19.36 Mbps)
- [x] P6-1 Watchdog separate process; S5 `kill -9` restore <= 3 s; F1-F4 fault injection (`results/raw/p6_1_s5_f1_f4_*: s5_kill9_restore_s=1.796s`, malformed tc rollback=true, F1-F4 10/10)
- [~] P7-1 Experiment runner: arms A0/A1/A1s/A2/A2s/A3 x S1,S1x,S2,S4,S5, 10 paired runs, seeds split (`configs/scenarios.yaml` + `run_matrix.sh` + `run_s2/s4/s5.sh` + dry-run + prereg guard tested; live runs blocked on `sudo`)
- [~] P7-2 Stats: cluster bootstrap, Wilcoxon, Holm; pre-registration git tag + SHA-256 of plan BEFORE test seeds (`stats.py` + `configs/analysis_plan.yaml` + `scripts/preregister.sh` implemented & unit-tested; `prereg-v1` tag/test runs blocked on testbed execution)
- [~] P8-1 Dashboard (6 metric families + control/policy/safety/cost) and report generator (`report.py` + `templates/dashboard.html` reading only from `results/` implemented & tested; `results/summary/dashboard.html` rendered honestly as `PENDING` awaiting real runs)
- [~] P8-2 One-command judge demo (`scripts/judge_demo.sh`: reset, inject S1/S2/S5, collect, report) (script written & `bash -n` verified; live execution blocked on `sudo`)

## SHOULD
- [ ] P9-1 IPv6 dual-stack S6 (temp addresses, NDP/RA)  - [ ] P9-2 S3 ABR TVs  - [ ] P9-3 physical device S7
- [~] P9-4 eBPF 8-bin size/IAT histograms (user-space `features.py` 8-bin size/log-IAT schema implemented & tested; tc-attached eBPF C program pending kernel phase)  - [ ] P9-5 four ablations

## COULD
- [ ] A4 ML + H5 gate (H5 evaluator implemented in `stats.py`)  - [ ] A3-H HTB bulk floor  - [ ] A5 autorate-ingress  - [ ] E-model MOS

## Blocked / needs human (exact commands to unblock kernel/testbed phase)
Run these commands in an interactive terminal with `sudo` access:
```bash
cd /home/hunter/Downloads/HARP-QoS
sudo scripts/01_install_deps.sh
PATH="/usr/sbin:/sbin:$PATH" scripts/00_check_env.sh
sudo scripts/tb.sh scripts/testbed_up.sh
sudo ip netns exec harp_h1 ping -c3 10.0.2.2
sudo scripts/tb.sh scripts/run_s1.sh A0 1
sudo scripts/tb.sh scripts/run_s1.sh A1 1
```

## Session log (newest first; one line each: date | task | evidence path | next)
- 2026-12-12 | P4-1 / P4-2 / P5-1 / P5-2 / P6-1 (EMULATED): Live Intent API lease->Voice tin (`0.038s`, +2059 UL / +2051 DL pkts, Bulk 19.36 Mbps) + S5 `kill -9` restore (`1.796s`) + malformed tc rollback + F1-F4 10/10 | results/raw/p5_2_s4_lease_live_*, results/raw/p6_1_s5_f1_f4_* | P7-1/P7-2 pre-reg paired S1x runs & P8 dashboard/demo
- 2026-12-08 | P3-2 / P3-3 / P4-3 (EMULATED): Persistent prober fix + live S2 A3 vs unmodified `cake-autorate v3.2.1` (`7157e2fe`) on identical trace (0.74s vs 3.32s down, 0.46x excess delay) | results/summary/p3_3_s2_comparison.md | P4-1/P4-2/P5-2 live lease->Voice tin & P6-1 watchdog S5/F1-F4
- 2026-12-08 | P2-1 / P2-2 / P4-1 kernel (`unshare-userns`): Verify 1-based fwmark->tin mapping (1..4) & ctinfo->IFB download recovery for IPv4+IPv6 + rate-only `tc change` | `pytest -m kernel` (2 passed in 3.31s), docs/04_DATAPLANE.md | P3-2/P3-3 live probes + S2 capacity controller vs cake-autorate
- 2026-12-08 | P1-1 & P3-1 (EMULATED): Fix `protocol all` ARP drop in `arm_apply.sh`/`tcplan.py`; run A1 S1-DL (added_p99 311.3->29.9ms); capture real CAKE JSON & implement `parse_cake_json` | results/summary/p1_1_a0_vs_a1.md, tests/fixtures/tc_cake_real.json, tests/test_telemetry.py (42 passed) | P2-1 & P2-2 tin mapping + ctinfo IFB test
- 2026-12-08 | P0-3 (EMULATED): A0 calibration gate PASS (base_p10=20.47ms, added_p95=256.03ms vs 250ms TBF, 92.268 Mbps) | results/raw/s1dl_A0_seed1_20261208T191243 | P1-1 A1 S1-DL + P3-1 fixture
- 2026-12-08 | P0-2 (unshare-userns): Testbed up (6 netns, IPv4+IPv6), 3/3 ping ok (27.3ms v4 / 20.4ms v6), emulation card saved | results/raw/p0_2_smoke/emulation_card.txt | P0-3 calibration gate
- 2026-12-08 | S-5: Architecture SVG (`docs/architecture.svg`), `A1s` in `arm_apply.sh`, `@pytest.mark.kernel` suite (`tests/test_kernel_dataplane.py`), pending HTML dashboard (`results/summary/dashboard.html`), secret scan | `scripts/run_tests.sh` (41 passed, 2 skipped), ruff clean, secret scan clean | Human runs `sudo scripts/01_install_deps.sh` + `00_check_env.sh` for P0-1..P8-2 live runs
- 2026-12-08 | T-C / T-E (P7-1/P8-1/P8-2 software): Implement static HTML dashboard/report generator + matrix runner + scenarios.yaml + demo script | tests/test_report.py, tests/test_runner.py (41 passed, ruff clean) | Architecture SVG, kernel test suite, final report
- 2026-12-08 | S-4 (P3-1/P4-1/P5-1/P6-1 software): Implement enforcer, watchdog subprocess (SIGKILL tested), telemetry state machine, classifier mark/histograms | tests/test_enforcer.py, test_watchdog_proc.py, test_telemetry.py, test_classifier.py (36 passed, ruff clean) | T-C report + T-E matrix runner
- 2026-12-08 | T-D / P3-2 / P4-3 (loopback): Implement call-shaped UDP canary + >=20 Hz 3-reflector prober | tests/test_canary.py, tests/test_probes.py (28 passed, ruff clean) | P4-1 enforcer, P6-1 watchdog, P3-1 telemetry, P5-1 classifier
- 2026-12-08 | T-B (P7-2 software): Implement exact Wilcoxon, Holm-Bonferroni, H1-H5 evaluators, configs/analysis_plan.yaml, preregister.sh | tests/test_stats.py (25 passed, ruff clean) | T-D canary + probes
- 2026-12-08 | T-A (P5-2 software): Implement FastAPI Intent API + 0600 token guard + 409 + rate limit + flow correction | tests/test_api.py (21 passed, ruff clean) | T-B stats + prereg plan
- 2026-12-08 | S-0: Fix ruff lint (6 issues), Debian PATH in env scripts, .venv deps, RESEARCH_LOG + THIRD_PARTY.md | scripts/run_tests.sh (18 passed), ruff clean | T-A Intent API (api.py)
