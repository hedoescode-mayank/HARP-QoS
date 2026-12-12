# SLIDE_MAP: every box on the slide -> code -> evidence -> honest status (update with every task)
Status words: IMPLEMENTED (code+test+evidence) | PARTIAL | PLANNED. Slide must show these tags before final submission.
| Slide box | Code | Evidence file | Status |
|---|---|---|---|
| T1 Dashboard (6 families) | report.py, templates/dashboard.html | tests/test_report.py (synthetic_* fixtures) | PARTIAL (live results pending) |
| T1 Intent API + UI (TTL, 0600) | lease.py, api.py | tests/test_api.py, p5_2_s4_lease_live_* (0.038s effect, Voice +2051 DL pkts) | IMPLEMENTED (EMULATED) |
| T1 Report generator (bootstrap CIs) | analysis.py, stats.py, report.py | tests/test_core.py, test_stats.py, test_report.py | PARTIAL (live runs pending) |
| T2 Time-series store / audit log / artifacts | lease audit; scripts/emulation_card.sh | | PARTIAL |
| T3 Telemetry collector / probes | telemetry.py, probes.py (3-reflector >=20Hz) | tests/fixtures/tc_cake_real.json, p3_3_s2_A3 (533/534 OK) | IMPLEMENTED (EMULATED) |
| T3 Capacity estimator v2 | capacity.py, controller.py | results/summary/p3_3_s2_comparison.md (live S2 vs A2) | IMPLEMENTED (EMULATED) |
| T3 Policy & lease engine | lease.py, api.py | tests/test_core.py, p5_2_s4_lease_live_* | IMPLEMENTED (EMULATED) |
| T3 Transactional enforcer | enforcer.py, tcplan.py | tests/test_enforcer.py, p6_1_s5_f1_f4_* (malformed rollback) | IMPLEMENTED (EMULATED) |
| T3 SLO guardrail verifier | verifier.py, canary.py | tests/test_core.py, p6_1_s5_f1_f4_* (F1-F4 10/10) | IMPLEMENTED (EMULATED) |
| T3 eBPF classifier (abstains) | classifier.py, features.py (8-bin size/IAT) | tests/test_core.py, tests/test_classifier.py | PARTIAL (tc-eBPF attach pending) |
| T4 Watchdog (10 s commit-confirm, B_safe, FREEZE) | verifier.WatchdogLogic, watchdog_proc.py | tests/test_watchdog_proc.py, p6_1_s5_f1_f4_* (1.796s restore) | IMPLEMENTED (EMULATED) |
| T4 Experiment runner | scripts/run_matrix.sh, run_s1..s5.sh, judge_demo.sh | tests/test_runner.py (dry-run + bash -n) | PARTIAL (live runs pending) |
| T5 nft+conntrack mark / tc-eBPF histograms | scripts/arm_apply.sh (`A1s`), features.py (user-space 8-bin) | tests/test_classifier.py, tests/test_kernel_dataplane.py (skip w/o root) | PARTIAL (kernel attach pending) |
| T5 Egress CAKE / Ingress ctinfo->IFB CAKE | tcplan.py, scripts/arm_apply.sh (`A0/A1/A1s`) | tests/test_kernel_dataplane.py (`pytest -m kernel` PASSED v4+v6), docs/04_DATAPLANE.md | IMPLEMENTED (EMULATED) |
| T6 Mixed hosts + emulated ISP (TBF+netem) | scripts/testbed_up.sh, scripts/userns_run.sh | results/raw/p0_2_smoke, p1_1 A0 calibration | IMPLEMENTED (EMULATED) |
| C1 capacity v2 | capacity.py, controller.py | results/summary/p3_3_s2_comparison.md (0.74s down, 0.46x A2 delay) | IMPLEMENTED (EMULATED) |
| C2 pre-NAT ingress + leases | tcplan.py, arm_apply.sh, api.py | tests/test_kernel_dataplane.py, p5_2_s4_lease_live_* | IMPLEMENTED (EMULATED) |
| C3 classifier + ML gate | classifier.py | | PARTIAL (B1 only) |
| C4 verifier + F1-F4 | verifier.py, watchdog_proc.py | p6_1_s5_f1_f4_* (F1-F4 10/10, 1.796s S5 restore) | IMPLEMENTED (EMULATED) |
| Eval matrix S1x..S7, H1-H4 | analysis.py, stats.py, configs/scenarios.yaml, run_matrix.sh | tests/test_stats.py, tests/test_runner.py | PARTIAL (live runs pending) |
