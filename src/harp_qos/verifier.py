"""Verifier v2 + watchdog decision logic (docs/07_VERIFIER_WATCHDOG.md). Pure logic, no I/O.

The verifier answers "are class SLOs still safe?" NOT "did the policy cause the improvement?".
"""
from __future__ import annotations

import enum
from collections import deque
from dataclasses import dataclass


class Verdict(str, enum.Enum):
    PENDING = "PENDING"
    ACCEPT = "ACCEPT"
    INCONCLUSIVE = "INCONCLUSIVE"
    REVERT = "REVERT"
    FREEZE = "FREEZE"


@dataclass(frozen=True)
class Obs:
    t: float
    slo_ok: bool                 # per-class SLO guardrail holds in this tick
    load_change_frac: float = 0.0
    flow_delta: int = 0
    bulk_share: float = 1.0      # fraction of R* going to backlogged bulk
    rate_bound_ok: bool = True


@dataclass(frozen=True)
class Decision:
    verdict: Verdict
    reason: str
    confounded: bool = False


class Verifier:
    def __init__(self, window_s=5.0, ignore_s=1.0, breach_s=3.0, bulk_floor=0.05,
                 bulk_floor_s=1.0, load_frac=0.30, flow_delta=2, max_reverts=2,
                 revert_window_s=600.0, hold_s=30.0):
        self.window_s, self.ignore_s, self.breach_s = window_s, ignore_s, breach_s
        self.bulk_floor, self.bulk_floor_s = bulk_floor, bulk_floor_s
        self.load_frac, self.flow_delta = load_frac, flow_delta
        self.max_reverts, self.revert_window_s, self.hold_s = max_reverts, revert_window_s, hold_s
        self.reverts: deque = deque()
        self.held_until: dict[str, float] = {}
        self.frozen = False
        self._reset()

    def _reset(self):
        self.t0 = None
        self.change_type = ""
        self.deadline = 0.0
        self.extended = False
        self.confounded = False
        self.breach_since = None
        self.bulk_since = None

    def held(self, change_type: str, now: float) -> bool:
        return self.held_until.get(change_type, 0.0) > now

    def begin(self, t: float, change_type: str = "policy") -> None:
        if self.frozen:
            raise RuntimeError("verifier FROZEN: dynamic changes disabled")
        self._reset()
        self.t0, self.change_type, self.deadline = t, change_type, t + self.window_s

    def observe(self, o: Obs) -> Decision:
        if self.frozen:
            return Decision(Verdict.FREEZE, "frozen")
        if self.t0 is None:
            return Decision(Verdict.PENDING, "no change under verification")
        if not o.rate_bound_ok:
            return self._revert(o.t, "rate bound violated")
        if o.t - self.t0 < self.ignore_s:
            return Decision(Verdict.PENDING, "settling (first second ignored)")
        # SLO breach must be sustained for breach_s
        if o.slo_ok:
            self.breach_since = None
        else:
            self.breach_since = self.breach_since if self.breach_since is not None else o.t
            if o.t - self.breach_since >= self.breach_s:
                return self._revert(o.t, f"SLO breached >= {self.breach_s}s")
        # bulk floor: sustained below floor
        if o.bulk_share < self.bulk_floor:
            self.bulk_since = self.bulk_since if self.bulk_since is not None else o.t
            if o.t - self.bulk_since >= self.bulk_floor_s:
                return self._revert(o.t, "bulk floor breached")
        else:
            self.bulk_since = None
        if o.load_change_frac > self.load_frac or o.flow_delta > self.flow_delta:
            self.confounded = True
            if not self.extended:
                self.extended = True
                self.deadline = self.t0 + 2 * self.window_s
        if o.t >= self.deadline:
            if self.confounded and not self.extended_ok():
                return Decision(Verdict.INCONCLUSIVE, "confounder; guardrails not proven", True)
            v = Decision(Verdict.ACCEPT, "guardrails held", self.confounded)
            self.t0 = None
            return v
        if self.confounded:
            return Decision(Verdict.INCONCLUSIVE, "confounder: window extended", True)
        return Decision(Verdict.PENDING, "observing")

    def extended_ok(self) -> bool:
        return self.breach_since is None

    def _revert(self, t: float, reason: str) -> Decision:
        self.reverts.append(t)
        while self.reverts and t - self.reverts[0] > self.revert_window_s:
            self.reverts.popleft()
        self.held_until[self.change_type] = t + self.hold_s
        self.t0 = None
        if len(self.reverts) > self.max_reverts:
            self.frozen = True
            return Decision(Verdict.FREEZE, f"> {self.max_reverts} reverts in window")
        return Decision(Verdict.REVERT, reason)


class WatchdogLogic:
    """Decision logic only. The real separate process lives in watchdog_proc.py (not implemented)."""

    def __init__(self, miss_limit=3, confirm_s=10.0, healthy_for_recovery=5):
        self.miss_limit, self.confirm_s, self.healthy_needed = miss_limit, confirm_s, healthy_for_recovery
        self.state, self.misses, self.healthy = "NORMAL", 0, 0
        self.confirm_deadline: float | None = None

    def arm_commit_confirm(self, now: float) -> None:
        self.confirm_deadline = now + self.confirm_s

    def confirm(self) -> None:
        self.confirm_deadline = None

    def tick(self, now: float, heartbeat_ok: bool) -> list[str]:
        actions: list[str] = []
        if heartbeat_ok:
            self.misses = 0
            if self.state == "FAILSAFE":
                self.state, self.healthy = "RECOVERY", 1
            elif self.state == "RECOVERY":
                self.healthy += 1
                if self.healthy >= self.healthy_needed:
                    self.state = "NORMAL"
            elif self.state == "SUSPECT":
                self.state = "NORMAL"
        else:
            self.misses += 1
            self.healthy = 0
            if self.misses >= self.miss_limit and self.state != "FAILSAFE":
                self.state = "FAILSAFE"
                actions += ["restore_snapshot", "apply_b_safe", "disable_dynamic_policy"]
            elif self.state == "NORMAL":
                self.state = "SUSPECT"
        if self.confirm_deadline is not None and now >= self.confirm_deadline:
            self.confirm_deadline = None
            actions.append("restore_snapshot")
        return actions
