"""Verifier v2 + watchdog decision logic (docs/07_VERIFIER_WATCHDOG.md). Pure logic, no I/O.

The verifier answers "are class SLOs still safe?" NOT "did the policy cause the improvement?".
"""
from __future__ import annotations

import enum
from collections import deque
from dataclasses import dataclass

from .analysis import percentile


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
    in_class_added_p95_ms: float | None = None
    in_class_p99_ms: float | None = None
    be_shadow_p99_ms: float | None = None


def check_slo_guardrails(
    o: Obs,
    p95_ceiling_ms: float = 30.0,
    shadow_margin_ms: float = 15.0,
) -> tuple[bool, str]:
    """Evaluate boolean SLO, spec added-p95 ceiling, and relative BE shadow rule."""
    if not o.slo_ok:
        return False, "SLO breached"
    if o.in_class_added_p95_ms is not None and o.in_class_added_p95_ms > p95_ceiling_ms:
        return (
            False,
            f"added_p95 {o.in_class_added_p95_ms:.1f}ms > {p95_ceiling_ms:.1f}ms ceiling",
        )
    if (
        o.in_class_p99_ms is not None
        and o.be_shadow_p99_ms is not None
        and (o.in_class_p99_ms - o.be_shadow_p99_ms) > shadow_margin_ms
    ):
        return (
            False,
            f"in_class_p99 {o.in_class_p99_ms:.1f}ms > BE_shadow_p99 {o.be_shadow_p99_ms:.1f}ms + {shadow_margin_ms:.1f}ms",
        )
    return True, "ok"


@dataclass(frozen=True)
class Decision:
    verdict: Verdict
    reason: str
    confounded: bool = False


class Verifier:
    def __init__(self, window_s=5.0, ignore_s=1.0, breach_s=3.0, bulk_floor=0.05,
                 bulk_floor_s=1.0, load_frac=0.30, flow_delta=2, max_reverts=2,
                 revert_window_s=600.0, hold_s=30.0, p95_ceiling_ms=30.0, shadow_margin_ms=15.0):
        self.window_s, self.ignore_s, self.breach_s = window_s, ignore_s, breach_s
        self.bulk_floor, self.bulk_floor_s = bulk_floor, bulk_floor_s
        self.load_frac, self.flow_delta = load_frac, flow_delta
        self.max_reverts, self.revert_window_s, self.hold_s = max_reverts, revert_window_s, hold_s
        self.p95_ceiling_ms, self.shadow_margin_ms = p95_ceiling_ms, shadow_margin_ms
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
        slo_ok, breach_reason = check_slo_guardrails(
            o, p95_ceiling_ms=self.p95_ceiling_ms, shadow_margin_ms=self.shadow_margin_ms
        )
        if slo_ok:
            self.breach_since = None
        else:
            self.breach_since = self.breach_since if self.breach_since is not None else o.t
            if o.t - self.breach_since >= self.breach_s:
                return self._revert(o.t, f"{breach_reason} >= {self.breach_s}s")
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


class DoNoHarmGuard:
    """Continuous dual-canary guard (in-class vs BE shadow + <=30 ms added p95 ceiling).

    Revokes active marks if either in-class added p95 exceeds `p95_ceiling_ms` OR
    in-class p99 exceeds BE shadow p99 by more than `shadow_margin_ms` continuously
    for at least `breach_s` seconds after an initial `ignore_s` settle period.
    """

    def __init__(
        self,
        idle_p50_ms: float = 20.0,
        window_s: float = 5.0,
        ignore_s: float = 1.0,
        breach_s: float = 3.0,
        p95_ceiling_ms: float = 30.0,
        shadow_margin_ms: float = 15.0,
        min_samples: int = 8,
    ):
        self.idle_p50_ms = idle_p50_ms
        self.window_s = window_s
        self.ignore_s = ignore_s
        self.breach_s = breach_s
        self.p95_ceiling_ms = p95_ceiling_ms
        self.shadow_margin_ms = shadow_margin_ms
        self.min_samples = min_samples
        self._t0: float | None = None
        self._in_samples: deque[tuple[float, float]] = deque()
        self._be_samples: deque[tuple[float, float]] = deque()
        self._breach_since: float | None = None
        self.revoked: bool = False
        self.revoke_reason: str = ""
        self.revoked_at: float | None = None

    def add_in_class_sample(self, t: float, rtt_ms: float | None) -> None:
        """Record an in-class canary RTT observation at time `t`."""
        if rtt_ms is not None:
            self._in_samples.append((t, rtt_ms))

    def add_be_shadow_sample(self, t: float, rtt_ms: float | None) -> None:
        """Record a Best-Effort shadow canary RTT observation at time `t`."""
        if rtt_ms is not None:
            self._be_samples.append((t, rtt_ms))

    def _prune(self, buf: deque[tuple[float, float]], cutoff: float) -> list[float]:
        while buf and buf[0][0] < cutoff:
            buf.popleft()
        return [r for _, r in buf]

    def evaluate(self, t: float) -> Decision:
        """Evaluate current dual-canary windows at time `t` and decide whether to revoke marks."""
        if self._t0 is None:
            self._t0 = t
        if self.revoked:
            return Decision(Verdict.REVERT, self.revoke_reason or "marks already revoked")
        cutoff = t - self.window_s
        in_rtts = self._prune(self._in_samples, cutoff)
        be_rtts = self._prune(self._be_samples, cutoff)
        if t - self._t0 < self.ignore_s:
            return Decision(Verdict.PENDING, "settling (first second ignored)")
        if len(in_rtts) < self.min_samples:
            return Decision(Verdict.PENDING, f"warming in-class canary ({len(in_rtts)}/{self.min_samples})")

        in_p95 = percentile(in_rtts, 0.95)
        in_p99 = percentile(in_rtts, 0.99)
        added_p95 = in_p95 - self.idle_p50_ms
        be_p99 = percentile(be_rtts, 0.99) if len(be_rtts) >= self.min_samples else None

        ok, reason = check_slo_guardrails(
            Obs(
                t=t,
                slo_ok=True,
                in_class_added_p95_ms=added_p95,
                in_class_p99_ms=in_p99,
                be_shadow_p99_ms=be_p99,
            ),
            p95_ceiling_ms=self.p95_ceiling_ms,
            shadow_margin_ms=self.shadow_margin_ms,
        )
        if ok:
            self._breach_since = None
            return Decision(Verdict.ACCEPT, "dual canary within SLO ceiling & BE margin")

        if self._breach_since is None:
            self._breach_since = t
        if t - self._breach_since >= self.breach_s:
            self.revoked = True
            self.revoke_reason = f"{reason} >= {self.breach_s:.1f}s"
            self.revoked_at = t
            return Decision(Verdict.REVERT, self.revoke_reason)
        held_s = t - self._breach_since
        return Decision(Verdict.PENDING, f"breach holding ({held_s:.1f}s/{self.breach_s:.1f}s): {reason}")
