---
description: Rules for /swarm and Orchestrator runs: ownership, board posts, verifier sign-off, merge.
---
1. Coordinator (Neon) writes the track list with, per track: goal, OWNED FILES (disjoint), acceptance command, forbidden areas. No overlap.
2. Workers (Hydrogen low/medium) work in isolated worktrees, touch only owned files, never edit PROGRESS.md or docs/SLIDE_MAP.md, never run sudo/testbed.
3. Each worker posts to the board: files changed, tests added, command output (verbatim tail), open questions. Under 15 lines.
4. @verifier (use a different model than the worker) re-runs `scripts/run_tests.sh` and the track's acceptance command, diffs against owned files, checks the
   no-fake-evidence rule, and replies ACCEPT or REJECT with reasons. REJECT sends the track back; no merge.
5. Merger (coordinator) merges accepted tracks, resolves conflicts, then alone updates PROGRESS.md, docs/SLIDE_MAP.md and the session log, commits.
6. Kernel/testbed work is NEVER swarmed: one kernel-operator agent, serial, human approves sudo.
