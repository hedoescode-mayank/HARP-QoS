"""NOT IMPLEMENTED. Decision logic exists in verifier.WatchdogLogic (tested).

Implement the SEPARATE supervised process: 1 Hz heartbeat file/socket, snapshot restore, B_safe,
commit-confirm timer, event log. Must survive `kill -9` of the controller (scenario S5).
"""


def run(*_a, **_k):
    raise NotImplementedError("see docs/TASKS.md task P6-1")
