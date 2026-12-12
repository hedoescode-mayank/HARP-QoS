# JUDGE_VERDICT_R3 + AGENT BRIEF
Audience: the implementing agent (Antigravity/Claude Code). Binding. Follow AGENTS.md/RULES.md; this file adds priorities.
Audit basis: project.zip (git HEAD e9328a7). Per-arm medians were RECOMPUTED from `results/raw/s1x_*_seed10[1-6]_*/summary.json` and match `results/summary/p7_statistical_report.md`. Tests, kernel runs and the YouTube/OpenWrt pages were NOT re-run/read by the auditor.

## 1. Verdict (judge, implementation stage)
Score now: ~6.5/10 (plan was 7.0). Engineering breadth and honesty are strong (real kernel evidence, pinned baseline, pre-registration, reversed result reported).
The central product claim is NOT supported against the strongest baseline. Fix J1-J3 and it is a credible 8+.

| Criterion | Now | Why |
|---|---|---|
| Classification accuracy | 2/10 | no D2/D3 accuracy, no eBPF, B1 only unit-tested. First named criterion, no evidence |
| Link estimation / adaptation | 6 | S2 n=1, A2/A3 run on different days, up-step not reached in window, A3 goodput -43% and loss 3x vs A2 |
| Latency reduction | 4 | A3 added-p99 77.5 ms vs plain static CAKE A1 22.3 ms (A3 worse in 6/6 seeds, +29.5..+69.1 ms) |
| Fairness / no starvation | 5 | bulk share ok; S3 (unequal-demand satisfaction-Jain) never run |
| Stability / safety | 8 | watchdog restore 1.796 s, F1-F4, rollback, live lease 0.038 s: genuinely good |
| CPU / reproducibility | 6 | reproducible emulation + prereg; no physical device, no CPU numbers, no ablations |

## 2. Findings (ranked) with required actions
**J1 CRITICAL: central claim reversed vs best baseline.** Medians (added p99 ms, n=6): A0 258.9, A1 22.3, A1s 76.5, A2 79.3, A2s 120.4, A3 77.5. A3 beats A2s only because A2s is handicapped: adding static marks made things worse (A1s +262% vs A1, A2s +51% vs A2). A3 vs A2 is a tie (paired diffs -35.5,-0.9,+21.3,-7.6,+11.3,-2.8). The report's explanation (bulk-tin CoDel target) is an UNTESTED hypothesis. Verifier ACCEPTed a policy whose call p99 was 3.5x worse than doing nothing: guardrail too loose.

**J2 CRITICAL: pre-registered inference does not pass.** n=6 not 10 (prereg seeds 101..110). Exact two-sided Wilcoxon min p at n=6 = 0.03125; Holm x4 = 0.125 > 0.05, so H2 cannot pass under the pre-registered rule at n=6 (structurally impossible). H2 is labelled PASS on CI/effect only. Needs n>=8 (n=10 as planned).

**J3 MAJOR: H1 is one run and hides a cost.** `results/summary/p3_3_s2_comparison.md`: down-step 0.74 s vs 3.32 s and 0.46x excess delay, BUT goodput 28.9 vs 50.7 Mbps (-43%), canary loss 11.4% vs 3.4%, up-step window reached 54.1 Mbps < 85.5 (90% R*) so the up target is unproven, A2 raw folder dated 20261213 vs A3 20261208 (different days/code). Non-inferiority claimed on delay only; utilisation ignored.

**J4 MAJOR: missing evidence for named criteria.** Classifier accuracy (D2/D3), tc-eBPF program, S3, S6 NDP, S7 physical/CPU, ablations (0 of 4), ML gate, LTE random-walk S2b.

**J5 MAJOR: SLIDE_MAP over-claims.** C1 and "Capacity estimator v2" marked IMPLEMENTED but H1 is PARTIAL; "Eval matrix" fine as PARTIAL. The one-page slide still says targets are not yet measured: it has no results.

**J6 MINOR: hygiene.** `results/raw` + `.ruff_cache` + `egg-info` committed (179 MB, 3.6k files); no results index; `olinOne.md` (68 KB) is onboarding, not evidence.

What is GOOD (keep): reversed result reported honestly; pinned cake-autorate 7157e2fe baseline; prereg tag + hashes; real tc JSON fixture; ctinfo->IFB v4+v6 test; unprivileged userns testbed labelled EMULATED.

## 3. Strict task list (do in order; each = test/evidence + doc + PROGRESS + SLIDE_MAP + commit)
Seed discipline: seeds 101..110 belong to `prereg-v1` (101-106 already seen). New hypotheses need `prereg-v2` (new plan file + SHA-256 + git tag) BEFORE running NEW test seeds 201..210. Exploration/tuning uses seeds 1..10 only. Anything not pre-registered is labelled EXPLORATORY.

- **R1 Root-cause "marks hurt"** (seeds 1-10, exploratory). From `tc_stats_end.json` per-tin stats of A1/A1s/A3 find which tin the call canary uses (UL and DL), per-tin pk_delay, drops, backlog. Ablate with real runs: A1-diffserv4 unmarked; besteffort; diffserv3; marks bulk-only; marks voice-only; voice threshold vs call burst (30 fps frames ~10 kB at 25% tin rate); ingress mark restore (ctinfo) correct for the canary DL path. Output `docs/ROOT_CAUSE_MARKS.md`: confirmed cause with evidence paths, or "unexplained" + what was ruled out. No guessing.
- **R2 Do-no-harm policy** (the real product feature). Run two canaries concurrently: in-class (call tin) and best-effort shadow. REVERT/revoke marks if in-class p99 is worse than BE shadow by margin m for >=3 s, and set verifier SLO ceiling to the spec value (call added p95 <= 30 ms ceiling, plus relative rule). Add arm A3b. Unit-test the logic; live-test with the known-bad A1s-style marks that it reverts to ~A1 performance.
- **R3 Finish prereg-v1** exactly as written: run seeds 107..110 for all 6 arms (n=10). Re-run stats. Report Holm-adjusted results as they come. Change H2 wording to: PASS only if Holm p<0.05 AND CI>0 AND effect>=25%. Add a clearly labelled EXPLORATORY row: A3 vs A1 and A3 vs A2 (not just A2s). Do not edit prereg-v1 files.
- **R4 S2 rigour** (`prereg-v2`, seeds 201..210): A1, A2, A3, A3b; SAME DAY, randomized order, same trace; 300 s with >=90 s recovery after t=180; report down time (enter AND stay 2 s), up time to 90% R*, overshoot s, undershoot lost goodput, utilisation, loss, canary p50/p95/p99, integrated excess delay. Non-inferiority must include goodput (>= 90% of A2) not only delay. Tune undershoot/up-ramp on seeds 1-10 first.
- **R5 Variable-link value test (S2b)**: seeded LTE/5G-like random walk 20..100 Mbps (period >= 180 s), arms A1, A2, A3b. This is where static CAKE must fail; it is HARP's honest home turf. Pre-register in `prereg-v2`.
- **R6 Classifier evidence**: collect a SMALL D2 set (consent, metadata only, endpoint ground truth, mixed-role laptop: call + download + stream + update; >=100 flows/class if feasible); evaluate B0 vs B1 with device-ID/port ablation, precision of INTERACTIVE_REALTIME, coverage, confusion matrix, time-to-decision at N=20/50/100. If not feasible, DOWNGRADE the slide claim to "rules-based, unit-tested, no accuracy claim". Implement minimal tc-eBPF 8-bin histogram only if time remains; else slide says PLANNED.
- **R7 Minimum S3 + ablations**: S3-lite (3 ABR-like TCP clients with different demands + 60 pps gamer + updater) with satisfaction-Jain via `analysis.satisfaction_jain`; two ablations on S1x: no-verifier, no-lease. S6: one NDP/RA-under-load check.
- **R8 Honesty pass**: downgrade `SLIDE_MAP` rows (C1, Capacity estimator -> PARTIAL until R4 passes). Produce `docs/CLAIMS_VS_EVIDENCE.md` (claim | file | n | label | status).
- **R9 Hygiene**: `.gitignore` `.ruff_cache`, `*.egg-info`; `results/INDEX.md` mapping each reported number to raw folders; `README` section "Verify in 10 minutes"; fresh-clone reproduction test of `scripts/judge_demo.sh` (record time).
- **R10 Judge demo**: live 5-min script (`docs/JUDGE_DEMO_SCRIPT.md`) + recorded backup video checklist. Must show: A0 vs A1 vs A3b call RTT; S2 drop; lease -> Voice tin counters; kill -9 -> restore; the reversed-result slide.
- **R11 (SHOULD)**: CAKE `rtt`/cake-autortt-style param ablation; link-layer `overhead`; physical device CPU (see section 5).

## 4. Report all new results with: label (EMULATED/PHYSICAL...), n, seeds, raw folders, effect size + bootstrap CI + exact p + Holm p, and the NEGATIVE results too.

## 5. External material the human supplied (evaluated)
- `tc-cake(8)`: ESSENTIAL, already ref [1]. Use for R1/R11: `besteffort`/`diffserv3`/`diffserv4` tin modes, `rtt` (metro/internet), `overhead`/`mpu`, `ack-filter`, `autorate-ingress`, `wash`, `nat`, `ingress`.
- Reddit `r/tmobileisp` post: ANECDOTE, not evidence. Useful for (a) motivation: variable 5G capacity -> S2b; (b) practitioners run SQM `piece_of_cake` with "Squash DSCP / Ignore DSCP", i.e. no tins, consistent with A1 beating A1s/A3; (c) tuned `cake-autorate` values (`owd` thresholds dl 30/ul 20 ms, bufferbloat refractory 250 ms, decay 1500 ms, adjust-down 0.70..0.999) and `cake-autortt`: check A2 in our runs is tuned fairly (equal tuning budget) and consider an A2t arm; (d) CPU: RPS/XPS, IRQ affinity, taskset pinning on RK3576: a model for the S7 CPU method if hardware exists. Do not copy its scripts; cite as context only.
- OpenWrt SQM wiki: background/positioning (SQM scripts, link-layer adaptation, deployability). Use for setup guide + "production boundary" section. Read and log in `RESEARCH_LOG.md` before citing.
- YouTube `LjJW_s5gQ9Y`: could not be opened; unverified: ignore unless title/timestamps supplied.
