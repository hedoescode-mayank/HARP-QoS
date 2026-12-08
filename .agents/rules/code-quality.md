---
description: Python code and test quality bar for src/ and tests/.
---
- Pure logic separated from I/O so it is unit-testable without a kernel. Typed, documented contracts (inputs, outputs, failure).
- Tests first. Kernel-dependent tests use @pytest.mark.kernel and run only on the testbed.
- Logging not print in library code. Parameters in dataclasses/configs with documented defaults. ruff clean.
- Behaviour change => test + doc change in the same commit. One commit per task.
