# SLIDE_MAP: every box on the slide -> code -> evidence -> honest status (update with every task)
Status words: IMPLEMENTED (code+test+evidence) | PARTIAL | PLANNED. Slide must show these tags before final submission.
> **Round-3 Audit Note (R8/R11/v4):** `docs/slide/HARP_QoS_TELIPORT_Submission_2slides.pptx` is the frozen Round-2 planning deck (which still states *"NOT YET MEASURED"*); live measured status lives in `docs/CLAIMS_VS_EVIDENCE.md` and `results/summary/dashboard.html` (203 runs across 224 raw dirs indexed in `results/INDEX.md`).
| Slide box | Code | Evidence file | Status |
|---|---|---|---|
| T1 Dashboard (6 families) | report.py, templates/dashboard.html | results/summary/dashboard.html (203 runs: 202 EMULATED + 1 SYNTHETIC D1) | IMPLEMENTED (EMULATED) |
| T1 Intent API + UI (TTL, 0600) | lease.py, api.py | tests/test_api.py, p5_2_s4_lease_live_* (0.038s effect, Voice +2051 DL pkts) | IMPLEMENTED (EMULATED) |
| T1 Report generator (bootstrap CIs) | analysis.py, stats.py, report.py | p7_statistical_report.md (S1x n=10), r4_r5_s2_s2b_report.md (S2/S2b n=8), h3_s3_multi_report.md (S3-lite n=8), tests/test_stats.py | IMPLEMENTED (EMULATED) |
| T2 Time-series store / audit log / artifacts | lease audit, controller_trace.jsonl, emulation_card.sh | results/raw/*/emulation_card.txt, lease_audit.jsonl | IMPLEMENTED (EMULATED) |
| T3 Telemetry collector / probes | telemetry.py, probes.py (3-reflector >=20Hz) | tests/fixtures/tc_cake_real.json, p3_3_s2_A3 (533/534 OK) | IMPLEMENTED (EMULATED) |
| T3 Capacity estimator v2 | capacity.py, controller.py | results/summary/r4_r5_s2_s2b_report.md (`prereg-v3` n=8 300s S2: down 0.83s, up 8.01s, goodput 97.3% A2) | IMPLEMENTED (EMULATED) |
| T3 Policy & lease engine | lease.py, api.py | tests/test_core.py, p5_2_s4_lease_live_* | IMPLEMENTED (EMULATED) |
| T3 Transactional enforcer | enforcer.py, tcplan.py | tests/test_enforcer.py, p6_1_s5_f1_f4_* (malformed rollback) | IMPLEMENTED (EMULATED) |
| T3 SLO guardrail verifier | verifier.py (`Verifier` + `DoNoHarmGuard`), canary.py (`in-class` + `BE shadow`) | tests/test_core.py (46 passed), p6_1_s5_f1_f4_*, s1x_A3b_seed1_20261213T060533 (auto-revert 4.105s -> 23.7ms p95) | IMPLEMENTED (EMULATED) |
| T3 eBPF classifier (abstains) | classifier.py (`B1`), features.py (user-space 8-bin), d2_pipeline.py | tests/test_core.py, tests/test_classifier.py, tests/test_d2_pipeline.py, docs/CLASSIFIER_EVIDENCE.md, docs/D2_CAPTURE_GUIDE.md | PARTIAL (rules-based B1 + privacy-preserving D2 pipeline unit-tested; 0 live D2 flows yet; tc-eBPF BLOCKED/PLANNED) |
| T4 Watchdog (10 s commit-confirm, B_safe, FREEZE) | verifier.WatchdogLogic, watchdog_proc.py | tests/test_watchdog_proc.py, p6_1_s5_f1_f4_* (1.796s restore) | IMPLEMENTED (EMULATED) |
| T4 Experiment runner | scripts/run_matrix.sh, run_s1..s5.sh, run_s1x_paired.sh, judge_demo.sh | results/summary/p7_statistical_report.md, docs/JUDGE_DEMO_SCRIPT.md, judge_demo.sh (35.96s fresh clone) | IMPLEMENTED (EMULATED) |
| T5 nft+conntrack mark / tc-eBPF histograms | scripts/arm_apply.sh (`A1s`), enforcer.py (`revoke_marks`), features.py (user-space 8-bin) | tests/test_kernel_dataplane.py, p5_2_s4_lease_live_*, docs/KNOWN_ISSUES.md | PARTIAL (nft+ct mark IMPLEMENTED; tc-eBPF PLANNED) |
| T5 Egress CAKE / Ingress ctinfo->IFB CAKE | tcplan.py, scripts/arm_apply.sh (`A0/A1/A1s`) | tests/test_kernel_dataplane.py (`pytest -m kernel` PASSED v4+v6), docs/04_DATAPLANE.md | IMPLEMENTED (EMULATED) |
| T6 Mixed hosts + emulated ISP (TBF+netem) | scripts/testbed_up.sh, scripts/userns_run.sh | results/raw/p0_2_smoke, p1_1 A0 calibration | IMPLEMENTED (EMULATED) |
| C1 capacity v2 | capacity.py, controller.py | results/summary/r4_r5_s2_s2b_report.md (H1 PASS: n=8 300s S2, -82.1% excess delay Holm p=0.031, 97.3% A2 gp) | IMPLEMENTED (EMULATED) |
| C2 pre-NAT ingress + leases | tcplan.py, arm_apply.sh, api.py, enforcer.revoke_marks | tests/test_kernel_dataplane.py, p5_2_s4_lease_live_*, docs/ROOT_CAUSE_MARKS.md (H2 FAIL unless DoNoHarmGuard revokes Bulk marks) | IMPLEMENTED (EMULATED; Bulk marking unsafe without A3b guard) |
| C3 classifier + ML gate | classifier.py (`B1`), stats.evaluate_h5 | tests/test_classifier.py, docs/CLASSIFIER_EVIDENCE.md | PARTIAL (rules-based B1, unit-tested, no D2/D3 accuracy claim; ML gate PLANNED) |
| C4 verifier + F1-F4 | verifier.py (`DoNoHarmGuard` p95<=30ms + BE shadow), watchdog_proc.py | p6_1_s5_f1_f4_* (F1-F4 10/10, 1.796s S5 restore), s1x_A3b_seed1_20261213T060533 | IMPLEMENTED (EMULATED) |
| Eval matrix S1x..S7, H1-H4 | analysis.py, stats.py, scenarios.yaml, run_s1x_paired.sh, run_prereg_v2.sh, run_s3_multi.sh, run_cpu_overhead.sh | p7_statistical_report.md (H2 FAIL), r4_r5_s2_s2b_report.md (H1 PASS, S2b), h3_s3_multi_report.md (H3 PASS fairness n=8), r7_s3_ablations_s6.md (ABL, S6 -> H4 PASS), cpu_overhead_report.md (VM CPU n=5) | PARTIAL (S1x/S2/S2b/S3-lite n=8/S4/S5/S6/VM-CPU DONE; physical S7 blocked on sudo/hardware) |
