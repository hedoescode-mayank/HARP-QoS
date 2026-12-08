# SWARM_PLAN (Antigravity /swarm + Orchestrator). Verified against public Antigravity docs/news as of Dec 2026; check the model selector, names change.
**Seats:** Orchestrator = Gemini 4 Neon (plans, merges; High). Workers = Gemini 4 Hydrogen (low/medium) for narrow scoped edits and tests.
Verifier = a DIFFERENT model than the author (e.g. Neon High verifies Hydrogen work, or Claude Sonnet 5.5/Opus 5.5 if offered). Avoid Carbon for routine work (burns far more quota).
**Why waves:** workers get isolated git worktrees, but all share ONE machine and one set of `harp_*` namespaces. Kernel work cannot be parallel.
| Wave | Kind | Who | Content | Exit |
|---|---|---|---|---|
| 1 | KERNEL, serial | 1 kernel-operator (human approves sudo) | P0-1..P0-3, P1-1: env check, testbed up, calibration, first A0 vs A1 | evidence in results/raw/, script bugs fixed |
| 2 | SOFTWARE-ONLY, /swarm | Neon + Hydrogen workers + verifier | tracks below | verifier ACCEPT per track, merged, tests green |
| 3 | KERNEL, serial | kernel-operator | P2 tin mapping + ingress, P3 telemetry (capture fixtures first), P3-3 capacity live, P4 enforcer/marks | evidence per task |
| 4 | SOFTWARE-ONLY, /swarm | workers | wire real fixtures: telemetry parser, enforcer logic tests, classifier->mark glue, dashboard on real data | verifier ACCEPT |
| 5 | KERNEL, serial | kernel-operator | P5-2 lease->Voice tin live, P6 watchdog + F1-F4, P7 matrix runs, P8 demo | evidence |
**Wave 2 tracks (software-only, no sudo, disjoint files):**
| Track | Owned files | Acceptance |
|---|---|---|
| T-A Intent API | src/harp_qos/api.py, tests/test_api.py | HTTP create/list/delete/409/auth/token-0600 via test client on loopback; LeaseManager unchanged |
| T-B Stats | src/harp_qos/stats.py, tests/test_stats.py | paired Wilcoxon (exact n=10), Holm, effect size; tests use hand-computable cases |
| T-C Report + dashboard | src/harp_qos/report.py, templates/, tests/test_report.py, docs/10 | static HTML from files under results/ only; tests use synthetic_* fixtures; every figure labelled |
| T-D Call canary | src/harp_qos/canary.py, tests/test_canary.py | call-shaped UDP echo (30 fps bursts + 50 pps audio) over loopback; RTT/jitter/loss output |
| T-E Runner | scripts/run_matrix.sh, configs/scenarios.yaml | `bash -n` + dry-run mode printing the planned (arm,scenario,seed) order; no execution of tc |
**Wave 2 prompt (paste after typing /swarm and pressing Tab):**
```
/swarm Wave 2 of HARP-QoS, SOFTWARE-ONLY (no sudo, no testbed, no kernel). Read AGENTS.md, .agents/rules/swarm-protocol.md and docs/SWARM_PLAN.md.
Coordinator Gemini 4 Neon High; five Hydrogen workers (low/medium), one per track T-A..T-E, each in its own worktree, touching ONLY its owned files, never PROGRESS.md.
Each worker: tests first, run scripts/run_tests.sh, post the board summary (<=15 lines, verbatim test tail).
@verifier on a different model than the worker re-runs tests and the acceptance command, rejects any invented fixture/number or weakened test.
Coordinator merges ACCEPTED tracks only, then updates PROGRESS.md, docs/SLIDE_MAP.md and the session log, and commits.
```
**Wave 4 note:** parsers must be written against fixtures captured in Wave 3, never invented JSON.
**Cost sanity:** one 5-worker wave is a few cents to low dollars of API-equivalent tokens; Pro-plan quota refreshes every 5 h. Keep worker context small (owned files + 1-2 docs).
