# PROGRESS.md (single source of truth for status; update after EVERY task)
Legend: [x] done+evidenced  [~] partial  [ ] todo  [!] blocked. Detailed steps/acceptance: docs/TASKS.md

## Status snapshot
- Software core with unit tests (capacity, leases, verifier+watchdog logic, tc plan renderer, classifier B1,
  analysis): [x] `scripts/run_tests.sh` -> 18 passed (written without kernel access).
- ALL shell scripts: UNTESTED ON TARGET (written in an environment without namespace/qdisc permission).
  First real run will likely need small fixes: that is expected; log them in docs/KNOWN_ISSUES.md.
- No network measurement exists yet. Nothing below P0 may be claimed.

## MUST tier (do not cut)
- [ ] P0-1 Environment check on the human's Linux machine (`scripts/00_check_env.sh` ALL PASS)
- [ ] P0-2 Testbed up + smoke ping (`scripts/testbed_up.sh`), emulation card saved
- [ ] P0-3 Calibration gate: A0 loaded RTT ~= buffer_bytes*8/rate (few-% tolerance)
- [ ] P1-1 A0 vs A1 on S1-DL (first before/after, raw files + analysis table)
- [ ] P2-1 Tin-mapping unit test (kernel): one UDP flow per mark, read per-tin counters, IPv4 + IPv6
- [ ] P2-2 Ingress path via ctinfo -> IFB works (download class recovered), or fall back to post-NAT egress
- [~] P3-1 Telemetry: parse REAL `tc -s -j qdisc` output (fixture captured first) (TelemetryCollector STALE/PROBE_DEGRADED implemented & tested; `parse_cake_json` guarded with NotImplementedError until real testbed JSON fixture captured)
- [~] P3-2 Probes: >=20 Hz, >=3 reflectors, 100 ms windows (MultiReflectorProber + UdpReflectorServer implemented & tested over 3 loopback UDP reflectors including PROBE_DEGRADED; srv-ns deployment pending sudo)
- [ ] P3-3 Capacity loop live on S2; compare with cake-autorate v3.2.1 on identical traces (tuning seeds only)
- [~] P4-1 Enforcer: snapshot/apply/rollback in netns; rate-only `change` measured (TransactionalEnforcer + SafetyError guard + idempotency + rollback + rate_only implemented & unit-tested; netns glitch window pending sudo)
- [ ] P4-2 nft marks + static per-device marks (A1s/A2s arms)
- [~] P4-3 Call-shaped echo canary (replaces ping) (CanaryEchoServer + 30fps/50pps client + jitter/loss/burst metrics implemented & tested over loopback UDP; testbed run pending sudo)
- [~] P5-1 Deterministic classifier wired to conntrack mark (class-scoped) (B1 + resolve_policy_mark + 8-bin size/log-IAT histograms + salted privacy hash implemented & tested; conntrack/P2-1 mark confirmation pending sudo)
- [~] P5-2 Intent API (token 0600, 409 conflicts, audit) + lease -> mark -> Voice tin visible in tc counters (API HTTP + 0600 + 409 + correction + audit tested on loopback; tc Voice tin live check blocked on sudo/kernel)
- [~] P6-1 Watchdog separate process; S5 `kill -9` restore <= 3 s; F1-F4 fault injection (watchdog_proc.py subprocess tested with real SIGKILL + commit-confirm timeout <=2 s in tmp_path; netns S5/F1-F4 runs pending sudo)
- [~] P7-1 Experiment runner: arms A0/A1/A1s/A2/A2s/A3 x S1,S1x,S2,S4,S5, 10 paired runs, seeds split (configs/scenarios.yaml + run_matrix.sh + run_s2/s4/s5.sh + dry-run + prereg guard tested; live runs pending sudo)
- [~] P7-2 Stats: cluster bootstrap, Wilcoxon, Holm; pre-registration git tag + SHA-256 of plan BEFORE test seeds (stats.py + configs/analysis_plan.yaml + scripts/preregister.sh implemented & unit-tested; prereg-v1 tag/test runs pending testbed)
- [~] P8-1 Dashboard (6 metric families + control/policy/safety/cost) and report generator (report.py + templates/dashboard.html reading only from results/ implemented & tested; awaiting real run files)
- [~] P8-2 One-command judge demo (`scripts/judge_demo.sh`: reset, inject S1/S2/S5, collect, report) (script written & bash -n verified; live execution pending sudo)
## SHOULD
- [ ] P9-1 IPv6 dual-stack S6 (temp addresses, NDP/RA)  - [ ] P9-2 S3 ABR TVs  - [ ] P9-3 physical device S7
- [ ] P9-4 eBPF 8-bin size/IAT histograms (tc-attached)  - [ ] P9-5 four ablations
## COULD
- [ ] A4 ML + H5 gate  - [ ] A3-H HTB bulk floor  - [ ] A5 autorate-ingress  - [ ] E-model MOS

## Blocked / needs human
- P0-1..P8-2 live kernel/testbed runs (`sudo` requires interactive password in this terminal; `iperf3`, `fping`, `ethtool`, `sysstat`, `jq` not yet apt-installed). Software-only modules, loopback UDP/HTTP tests, stats, reporting, configs, and kernel test suite are being completed and verified first.

## Session log (newest first; one line each: date | task | evidence path | next)
- 2026-12-08 | T-C / T-E (P7-1/P8-1/P8-2 software): Implement static HTML dashboard/report generator + matrix runner + scenarios.yaml + demo script | tests/test_report.py, tests/test_runner.py (41 passed, ruff clean) | Architecture SVG, kernel test suite, final report
- 2026-12-08 | S-4 (P3-1/P4-1/P5-1/P6-1 software): Implement enforcer, watchdog subprocess (SIGKILL tested), telemetry state machine, classifier mark/histograms | tests/test_enforcer.py, test_watchdog_proc.py, test_telemetry.py, test_classifier.py (36 passed, ruff clean) | T-C report + T-E matrix runner
- 2026-12-08 | T-D / P3-2 / P4-3 (loopback): Implement call-shaped UDP canary + >=20 Hz 3-reflector prober | tests/test_canary.py, tests/test_probes.py (28 passed, ruff clean) | P4-1 enforcer, P6-1 watchdog, P3-1 telemetry, P5-1 classifier
- 2026-12-08 | T-B (P7-2 software): Implement exact Wilcoxon, Holm-Bonferroni, H1-H5 evaluators, configs/analysis_plan.yaml, preregister.sh | tests/test_stats.py (25 passed, ruff clean) | T-D canary + probes
- 2026-12-08 | T-A (P5-2 software): Implement FastAPI Intent API + 0600 token guard + 409 + rate limit + flow correction | tests/test_api.py (21 passed, ruff clean) | T-B stats + prereg plan
- 2026-12-08 | S-0: Fix ruff lint (6 issues), Debian PATH in env scripts, .venv deps, RESEARCH_LOG + THIRD_PARTY.md | scripts/run_tests.sh (18 passed), ruff clean | T-A Intent API (api.py)
