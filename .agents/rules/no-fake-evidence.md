---
description: Always on. Forbids invented results, fake fixtures, weakened tests; defines evidence and labels.
---
Set activation to ALWAYS ON in the Rules panel.
- A result exists only if a script wrote it under results/raw/<run>/ (never hand-edited) and an analysis script derived the number.
- Label SYNTHETIC (software model), EMULATED (namespaces + emulated ISP), PHYSICAL DEVICE / EMULATED ISP on every table and figure.
- Never hard-code expected output into a test; never loosen a threshold to pass; a failed pre-registered target is reported as failed.
- If something cannot run here (no root, kernel lacks CAKE), record [!] Blocked in PROGRESS.md and stop that branch. Do not stub it to look done.
- Slide status tags: IMPLEMENTED only with code + test + evidence file; else PARTIAL or PLANNED.
