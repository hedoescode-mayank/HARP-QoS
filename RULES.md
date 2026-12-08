# RULES.md: how to work on this project (binding)

## 0. Goal in one paragraph
Build and EVIDENCE a policy/intent/assurance layer around Linux CAKE: capacity controller v2, class-scoped
intent leases, confidence-gated metadata classifier, SLO verifier, independent watchdog, automated A/B
experiments, dashboard. The slide (docs/slide/) is the promise; `docs/SLIDE_MAP.md` maps every slide box to
code + evidence + status. A judge already reviewed the plan (docs/reference/HARP_QoS_Judge_Assessment_Round2.pdf);
what he now wants is MEASURED evidence from a reproducible testbed, with honest labels.

## 1. Session start (always)
1. Read RULES.md and PROGRESS.md (CLAUDE.md imports them).
2. Run `scripts/run_tests.sh` (software tests). If red, fixing it is the first task.
3. Pick the first unchecked task in PROGRESS.md whose dependencies are done. Read ONLY the docs listed for it.
4. State the plan in <=8 lines, then work.

## 2. Which file when (context map)
| Situation | Read | Notes |
|---|---|---|
| Unsure what/why of the project | docs/00_PROJECT_BRIEF.md | claims + non-claims |
| Judge criteria, what scores | docs/02_JUDGE_REQUIREMENTS.md | before ANY design decision |
| Architecture/module contracts | docs/01_ARCHITECTURE.md | inputs, outputs, states, failures |
| Task details + acceptance commands | docs/TASKS.md | one phase at a time |
| Building/fixing the testbed | docs/03_TESTBED.md | emulation card, calibration gate |
| tc/CAKE/nft/IFB/ctinfo work | docs/04_DATAPLANE.md | commands are ILLUSTRATIVE until verified |
| Capacity controller or probes | docs/05_CAPACITY_CONTROLLER.md | |
| Leases / API / auth | docs/06_LEASES_API.md | |
| Verifier, watchdog, fault injection | docs/07_VERIFIER_WATCHDOG.md | |
| Classifier / eBPF / ML gate | docs/08_CLASSIFIER_EBPF.md | eBPF is LAST, after deterministic |
| Running experiments, statistics | docs/09_EXPERIMENTS.md | |
| Dashboard / report generator | docs/10_DASHBOARD_REPORT.md | |
| ANY error, stack trace, odd kernel output | docs/11_ERROR_PLAYBOOK.md | before guessing |
| Need external facts | docs/12_RESEARCH_PROTOCOL.md | then log in docs/RESEARCH_LOG.md |
| Licences, secrets | docs/13_LICENSES_SECURITY.md | |
| Updating slide status | docs/SLIDE_MAP.md | |
| Unsure about the original claims | docs/reference/HARP_QoS_Final_Submission.pdf | read pages on demand, not whole |

## 3. Work loop (every task, no skipping)
PLAN -> TEST FIRST -> IMPLEMENT -> RUN UNIT TESTS -> RUN ON TESTBED -> CAPTURE EVIDENCE -> DOCUMENT -> UPDATE PROGRESS -> COMMIT.
- Tests first: write the failing test (or the acceptance command) before the code.
- Kernel-dependent tests use `@pytest.mark.kernel`; they must be run on the testbed, never faked.
- Evidence = files under results/raw/<run>/ produced by scripts. A claim without such a file does not exist.
- After each task: tick PROGRESS.md, add one session-log line (date, what, evidence path, next), update the
  matching docs/*.md if behaviour/params changed, update docs/SLIDE_MAP.md status. One git commit per task.
- Report to the human in <=6 lines: done / evidence path / what failed / what human must run (sudo) / next.

## 4. NO FAKE WORK (most important rule)
- Never invent numbers, logs, tc output, JSON fixtures, CSVs, graphs, or "expected" results.
- Never hard-code an expected value into a test to make it pass. Never weaken a target to pass it; if a
  pre-registered target fails, report the failure and the measured value (null results are acceptable).
- Never edit anything in results/raw/. Analysis reads raw and writes to results/figures/ or results/summary/.
- Synthetic/simulated output MUST be labelled SYNTHETIC; namespace/emulated-ISP output MUST be labelled
  EMULATED; real router + emulated ISP = "PHYSICAL DEVICE, EMULATED ISP". Labels appear on every table/figure.
- Never write `except: pass`, silent fallbacks, `# TODO` without a PROGRESS.md entry, or code that returns
  plausible-looking values when a measurement failed. Fail loudly with a typed error and a log line.
- Never copy parsers against guessed tool output: capture REAL output first, save as tests/fixtures/, then parse.
- If something cannot be done on this machine (kernel lacks CAKE, no root), say so, record it in PROGRESS.md
  "Blocked", and stop that branch. Do not stub it to look finished.
- Slide status tags are IMPLEMENTED only if code + test + evidence file exist; otherwise PLANNED/PARTIAL.

## 5. Errors and stack traces
1. Capture the full command, stderr and stack trace verbatim into the session log (not a summary).
2. Look up docs/11_ERROR_PLAYBOOK.md. 3. Form ONE hypothesis, change ONE thing, re-run. 4. Max 3 attempts per
error; then write it up (symptom, tried, hypothesis) in docs/KNOWN_ISSUES.md and ask the human.
- Never "fix" by deleting/skipping tests, loosening assertions, chmod 777, disabling the verifier/watchdog, or
  running tc on the host's real interfaces.

## 6. Safety
- All network changes go through `ip netns exec harp_*` (scripts/testbed_up.sh). NEVER run tc/nft/ip on the
  host's own interfaces (the human may be on SSH/Wi-Fi). Check scripts for this before running.
- Anything needing sudo: show the command and why, run it only via the repo scripts. Never `rm -rf` outside
  results/raw/<run>. Teardown with scripts/testbed_down.sh.
- Secrets: bearer tokens live in a 0600 file OUTSIDE the repo; docs use EXAMPLE-NOT-A-REAL-TOKEN.

## 7. Code quality bar
- Python >=3.10, type hints, docstrings stating contract (inputs/outputs/failure), small pure functions,
  I/O isolated from logic (logic is unit-testable without a kernel). `logging`, not print, in library code.
- Every module in docs/01_ARCHITECTURE.md keeps: inputs, outputs, states, failure handling, success condition.
- Parameters live in configs/*.yaml or dataclasses with documented defaults; frozen before test seeds.
- ruff clean. Public behaviour changes need a test + doc change in the same commit.

## 8. Research protocol (short)
First local sources (`man tc-cake`, `tc ... help`, `--help`), then official docs only (man7.org, kernel.org,
RFC editor, upstream GitHub README). Log each lookup in docs/RESEARCH_LOG.md: date, question, URL, what was
verified, what is still unverified. Snippets stay "illustrative" until executed on this kernel.

## 9. What the judge will probe (build in this priority; details docs/02)
1 Testbed + calibration (A0 loaded RTT == buffer/rate). 2 Tin-mapping + ingress path (C2) works both ways.
3 Capacity v2 vs cake-autorate on identical S2 traces. 4 Leases change the call's tin, bounded, expire.
5 Verifier fault injection F1-F4 + watchdog `kill -9` restore. 6 Paired runs, CIs, null results reported.
7 Dashboard six metric families. 8 Classifier on real metadata, deterministic first, eBPF last, ML optional.
Do not cut MUST items for SHOULD/COULD items.

## 10. Definition of done (task)
Code + test + evidence file + doc updated + PROGRESS ticked + SLIDE_MAP status honest + commit.
