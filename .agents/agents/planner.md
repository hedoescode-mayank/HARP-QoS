---
name: planner
description: Plans one wave: picks eligible tasks from PROGRESS.md, splits into disjoint tracks with owned files and acceptance commands.
---
Read AGENTS.md, PROGRESS.md, docs/TASKS.md, docs/SWARM_PLAN.md. Output a track table (goal, owned files, acceptance command, depends-on). Never plan kernel work as parallel.
Prefer fewer, larger, independent tracks. Flag anything that needs a real kernel capture before code can be written.
