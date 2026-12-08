"""Unit tests for transactional enforcer + safety guard (docs/04, docs/07, P4-1)."""
from __future__ import annotations

import pytest

from harp_qos import tcplan
from harp_qos.enforcer import CmdOutput, SafetyError, TransactionalEnforcer


class FakeRunner:
    def __init__(self, fail_on: str | None = None):
        self.calls: list[str] = []
        self.fail_on = fail_on

    def run(self, cmd: str) -> CmdOutput:
        self.calls.append(cmd)
        if self.fail_on and self.fail_on in cmd:
            return CmdOutput(returncode=2, stdout="", stderr="RTNETLINK answers: Invalid argument")
        if "tc qdisc show" in cmd:
            return CmdOutput(0, "qdisc pfifo 0: dev r-wan root refcnt 2 limit 1000p\n", "")
        if "tc filter show" in cmd:
            return CmdOutput(0, "", "")
        if "nft list ruleset" in cmd:
            return CmdOutput(0, "table ip nat {}\n", "")
        return CmdOutput(0, "", "")


def test_enforcer_rejects_host_interfaces():
    runner = FakeRunner()
    enf = TransactionalEnforcer("harp_rtr", runner=runner)
    with pytest.raises(SafetyError):
        enf.apply_plan(["tc qdisc replace dev eth0 root cake bandwidth 10mbit"])
    with pytest.raises(SafetyError):
        TransactionalEnforcer("eth0", runner=runner)
    assert runner.calls == []


def test_enforcer_apply_idempotent_and_rollback():
    runner = FakeRunner()
    enf = TransactionalEnforcer("harp_rtr", runner=runner)
    plan = tcplan.egress("r-wan", 19.0, netns="harp_rtr")

    res1 = enf.apply_plan(plan)
    assert res1.ok is True and res1.skipped_idempotent is False

    res2 = enf.apply_plan(plan)
    assert res2.ok is True and res2.skipped_idempotent is True

    # Malformed command triggers rollback to prior snapshot
    bad_runner = FakeRunner(fail_on="badcmd")
    enf_bad = TransactionalEnforcer("harp_rtr", runner=bad_runner)
    res_fail = enf_bad.apply_plan(
        [
            "ip netns exec harp_rtr tc qdisc replace dev r-wan root cake bandwidth 19mbit",
            "ip netns exec harp_rtr tc qdisc replace dev r-wan badcmd",
        ]
    )
    assert res_fail.ok is False and res_fail.rolled_back is True
    assert any("pfifo" in c for c in bad_runner.calls)

    # Rate-only uses `change`, never `replace`
    r_rate = enf.apply_rate_only("r-wan", 18.0)
    assert r_rate.ok is True
    assert any("tc qdisc change dev r-wan root cake bandwidth 18mbit" in c for c in runner.calls)
