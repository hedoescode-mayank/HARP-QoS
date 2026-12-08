# PROGRESS.md (single source of truth for status; update after EVERY task)
Legend: [x] done+evidenced  [~] partial  [ ] todo  [!] blocked. Detailed steps/acceptance: docs/TASKS.md

## Status snapshot
- **Software stack + automated tests:** [x] `scripts/run_tests.sh` -> **41 passed, 2 skipped (`@pytest.mark.kernel`)**; `.venv/bin/ruff check src tests` -> **All checks passed!**; `bash -n scripts/*.sh` -> **PASS**; secret scan clean.
  - Completed & tested in software/loopback/subprocess: Capacity v2 (`capacity.py`), LeaseManager (`lease.py`), FastAPI Intent API + 0600 token + 409 + rate limit + flow correction (`api.py`), Verifier + WatchdogLogic (`verifier.py`), separate Watchdog subprocess surviving `SIGKILL` (`watchdog_proc.py`), TransactionalEnforcer + `harp_*` netns SafetyError guard (`enforcer.py`, `tcplan.py`), Call-shaped UDP echo canary (`canary.py`), >=20 Hz 3-reflector prober (`probes.py`), Telemetry state machine (`telemetry.py`), Deterministic classifier + lease mark glue + 8-bin size/log-IAT histograms + privacy hashing (`classifier.py`, `features.py`), Exact Wilcoxon + Holm + H1-H5 gates (`stats.py`), Static HTML dashboard & report generator (`report.py`, `templates/dashboard.html`, `results/summary/dashboard.html` rendered honestly as `PENDING`), Matrix runner + pre-registration guard (`configs/scenarios.yaml`, `configs/analysis_plan.yaml`, `scripts/run_matrix.sh`, `scripts/preregister.sh`, `scripts/run_s2/s4/s5.sh`, `scripts/judge_demo.sh`), Six-tier Architecture SVG (`docs/architecture.svg`), License inventory (`THIRD_PARTY.md`), Local tool/man-page research log (`docs/RESEARCH_LOG.md`).
- **Kernel / network-namespace testbed:** [!] **BLOCKED ON INTERACTIVE `sudo` PASSWORD** (`sudo -n true` -> `sudo: a password is required`) and missing apt packages (`iperf3`, `fping`, `ethtool`, `sysstat`, `jq`). All kernel modules (`sch_cake`, `ifb`, `sch_netem`, `act_ctinfo`, `act_ct`) are confirmed present in `/lib/modules/6.12.101+deb13-amd64/`.
- **Evidence boundary (NO FAKE WORK):** No live network measurement or `tc -s -j` fixture exists yet. Nothing below P0 may be claimed as measured network evidence.

## MUST tier (do not cut)
- [!] P0-1 Environment check on the human's Linux machine (`scripts/00_check_env.sh` ALL PASS) — blocked: needs `sudo` (`scripts/01_install_deps.sh` + `scripts/00_check_env.sh`); kernel modules verified on disk
- [!] P0-2 Testbed up + smoke ping (`scripts/testbed_up.sh`), emulation card saved — blocked on P0-1 (`sudo`)
- [!] P0-3 Calibration gate: A0 loaded RTT ~= buffer_bytes*8/rate (few-% tolerance) — blocked on P0-2 (`sudo`)
- [!] P1-1 A0 vs A1 on S1-DL (first before/after, raw files + analysis table) — blocked on P0-3 (`sudo`)
- [!] P2-1 Tin-mapping unit test (kernel): one UDP flow per mark, read per-tin counters, IPv4 + IPv6 (`tests/test_kernel_dataplane.py` written, skipped without root) — blocked on P0-2 (`sudo`)
- [!] P2-2 Ingress path via ctinfo -> IFB works (download class recovered), or fall back to post-NAT egress (`tests/test_kernel_dataplane.py` written, skipped without root) — blocked on P0-2 (`sudo`)
- [~] P3-1 Telemetry: parse REAL `tc -s -j qdisc` output (fixture captured first) (`TelemetryCollector` STALE/PROBE_DEGRADED tested; `parse_cake_json` guarded with `NotImplementedError` until real testbed fixture captured)
- [~] P3-2 Probes: >=20 Hz, >=3 reflectors, 100 ms windows (`MultiReflectorProber` + `UdpReflectorServer` implemented & tested over 3 loopback UDP reflectors including `PROBE_DEGRADED`; `harp_srv` deployment blocked on `sudo`)
- [!] P3-3 Capacity loop live on S2; compare with cake-autorate v3.2.1 on identical traces (tuning seeds only) — blocked on `sudo` / `cake-autorate` checkout on testbed
- [~] P4-1 Enforcer: snapshot/apply/rollback in netns; rate-only `change` measured (`TransactionalEnforcer` + `SafetyError` guard + idempotency + rollback + `rate_only` unit-tested; netns glitch window blocked on `sudo`)
- [~] P4-2 nft marks + static per-device marks (A1s/A2s arms) (`A1s` added to `scripts/arm_apply.sh`, `bash -n` clean; live testbed execution blocked on `sudo`)
- [~] P4-3 Call-shaped echo canary (replaces ping) (`CanaryEchoServer` + 30fps/50pps client + jitter/loss/burst metrics implemented & tested over loopback UDP; testbed run blocked on `sudo`)
- [~] P5-1 Deterministic classifier wired to conntrack mark (class-scoped) (`B1` + `resolve_policy_mark` + 8-bin size/log-IAT histograms + salted privacy hash implemented & tested; conntrack/P2-1 mark confirmation blocked on `sudo`)
- [~] P5-2 Intent API (token 0600, 409 conflicts, audit) + lease -> mark -> Voice tin visible in tc counters (`api.py` HTTP + 0600 + 409 + rate limit + correction + audit tested on loopback; tc Voice tin live check blocked on `sudo`)
- [~] P6-1 Watchdog separate process; S5 `kill -9` restore <= 3 s; F1-F4 fault injection (`watchdog_proc.py` subprocess tested with real `SIGKILL` + commit-confirm timeout <=2 s; netns S5/F1-F4 runs blocked on `sudo`)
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
- 2026-12-08 | S-5: Architecture SVG (`docs/architecture.svg`), `A1s` in `arm_apply.sh`, `@pytest.mark.kernel` suite (`tests/test_kernel_dataplane.py`), pending HTML dashboard (`results/summary/dashboard.html`), secret scan | `scripts/run_tests.sh` (41 passed, 2 skipped), ruff clean, secret scan clean | Human runs `sudo scripts/01_install_deps.sh` + `00_check_env.sh` for P0-1..P8-2 live runs
- 2026-12-08 | T-C / T-E (P7-1/P8-1/P8-2 software): Implement static HTML dashboard/report generator + matrix runner + scenarios.yaml + demo script | tests/test_report.py, tests/test_runner.py (41 passed, ruff clean) | Architecture SVG, kernel test suite, final report
- 2026-12-08 | S-4 (P3-1/P4-1/P5-1/P6-1 software): Implement enforcer, watchdog subprocess (SIGKILL tested), telemetry state machine, classifier mark/histograms | tests/test_enforcer.py, test_watchdog_proc.py, test_telemetry.py, test_classifier.py (36 passed, ruff clean) | T-C report + T-E matrix runner
- 2026-12-08 | T-D / P3-2 / P4-3 (loopback): Implement call-shaped UDP canary + >=20 Hz 3-reflector prober | tests/test_canary.py, tests/test_probes.py (28 passed, ruff clean) | P4-1 enforcer, P6-1 watchdog, P3-1 telemetry, P5-1 classifier
- 2026-12-08 | T-B (P7-2 software): Implement exact Wilcoxon, Holm-Bonferroni, H1-H5 evaluators, configs/analysis_plan.yaml, preregister.sh | tests/test_stats.py (25 passed, ruff clean) | T-D canary + probes
- 2026-12-08 | T-A (P5-2 software): Implement FastAPI Intent API + 0600 token guard + 409 + rate limit + flow correction | tests/test_api.py (21 passed, ruff clean) | T-B stats + prereg plan
- 2026-12-08 | S-0: Fix ruff lint (6 issues), Debian PATH in env scripts, .venv deps, RESEARCH_LOG + THIRD_PARTY.md | scripts/run_tests.sh (18 passed), ruff clean | T-A Intent API (api.py)
