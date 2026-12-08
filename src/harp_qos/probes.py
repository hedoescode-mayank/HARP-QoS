"""NOT IMPLEMENTED. Contract: docs/05_CAPACITY_CONTROLLER.md.

Implement: >=20 probes/s over >=3 reflectors (fping or own UDP/ICMP prober), per-direction RTT/OWD,
100 ms aggregation, validity flags. In the testbed the 'reflectors' are namespaces/hosts in `srv`.
"""


def collect_window(*_a, **_k):
    raise NotImplementedError("see docs/TASKS.md task P3-2")
