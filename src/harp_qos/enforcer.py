"""NOT IMPLEMENTED. Contract: docs/04_DATAPLANE.md + docs/07_VERIFIER_WATCHDOG.md.

Implement: snapshot (tc/nft state) -> apply tcplan commands inside the testbed netns only ->
verify -> commit-confirm. Idempotent; failed command restores the snapshot. Never touches host NICs.
"""


def apply_plan(*_a, **_k):
    raise NotImplementedError("see docs/TASKS.md task P4-1")
