---
description: Do the next eligible PROGRESS.md task end to end (single agent).
---
1. Read AGENTS.md and PROGRESS.md; run `scripts/run_tests.sh`. Red tests first.
2. Pick the first eligible unchecked task; read only the docs it needs; state a <=8 line plan.
3. Test first, implement, run tests. If kernel is needed: use kernel-operator rules (scripts/tb.sh, human approves sudo).
4. Capture real evidence under results/raw/. Update docs, PROGRESS.md, docs/SLIDE_MAP.md, session log. Commit.
5. Report in <=6 lines. Never fabricate results.
