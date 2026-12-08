# AGENTS.md: HARP-QoS (shared rules for every agent and every tool)
Project: policy/intent/assurance layer around Linux CAKE (TELIPORT S4, Case Study 3). Judges want a WORKING, EVIDENCED
implementation of what the one-page slide claims. Full detail: RULES.md (read sections on demand). Status: PROGRESS.md.

## Start of every session (and every swarm worker)
1. Read PROGRESS.md. 2. Run `scripts/run_tests.sh` (agents may run it without asking). 3. Take ONE eligible task; read only the docs it needs.

## Hard rules (never break)
- NO FAKE WORK: never invent numbers, logs, tc output, fixtures, CSVs or graphs. Claims need a file under results/raw/ made by a script.
  Never edit results/raw/. Never weaken a test or target to pass. Failed target = report it. Synthetic => label SYNTHETIC, namespace => EMULATED.
- Parse tool output only after capturing REAL output into tests/fixtures/. Unit-test data that is synthetic is named synthetic_* and never put in results/.
- No `except: pass`, no silent fallbacks, no TODO without a PROGRESS.md entry. Fail loudly with typed errors + logging.
- Network changes ONLY inside `ip netns exec harp_*`. Never touch the host's real interfaces. Testbed commands go through `scripts/tb.sh` (lock).
- Secrets: tokens in 0600 files outside the repo; docs use EXAMPLE-NOT-A-REAL-TOKEN. Python >=3.10, type hints, docstring contracts, ruff clean.
- Errors: capture stack/stderr verbatim, check docs/11_ERROR_PLAYBOOK.md, ONE hypothesis, max 3 tries, then write docs/KNOWN_ISSUES.md and ask the human.

## Which file when
| Need | Read |
|---|---|
| why/claims/non-claims | docs/00_PROJECT_BRIEF.md |
| judge criteria | docs/02_JUDGE_REQUIREMENTS.md |
| module contracts | docs/01_ARCHITECTURE.md |
| task steps + acceptance | docs/TASKS.md |
| testbed / calibration | docs/03_TESTBED.md |
| tc, CAKE, nft, IFB, ctinfo | docs/04_DATAPLANE.md |
| capacity controller / probes | docs/05_CAPACITY_CONTROLLER.md |
| leases / API | docs/06_LEASES_API.md |
| verifier / watchdog / faults | docs/07_VERIFIER_WATCHDOG.md |
| classifier / eBPF / ML gate | docs/08_CLASSIFIER_EBPF.md |
| experiments / stats | docs/09_EXPERIMENTS.md |
| dashboard / report | docs/10_DASHBOARD_REPORT.md |
| any error | docs/11_ERROR_PLAYBOOK.md |
| external facts | docs/12_RESEARCH_PROTOCOL.md then docs/RESEARCH_LOG.md |
| licences / secrets | docs/13_LICENSES_SECURITY.md |
| multi-agent runs | docs/SWARM_PLAN.md |
| slide <-> code <-> evidence | docs/SLIDE_MAP.md |

## Multi-agent (Antigravity /swarm, Orchestrator)
Read .agents/rules/swarm-protocol.md before any swarm. Short version: workers own disjoint files; ONLY the coordinator edits PROGRESS.md and
docs/SLIDE_MAP.md; ONE kernel-operator agent at a time touches the testbed; @verifier (different model) signs off before merge.

## Commands (agents may run without asking)
`scripts/run_tests.sh` | `PYTHONPATH=src python -m pytest -q` | `ruff check src tests` | `git status/diff/add/commit` | `scripts/00_check_env.sh`
Ask the human before: anything with `sudo`, installing packages, `git push`, deleting files.
