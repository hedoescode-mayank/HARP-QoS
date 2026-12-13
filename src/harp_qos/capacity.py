"""Capacity controller v2 (docs/05_CAPACITY_CONTROLLER.md). Pure logic: no I/O, caller supplies samples.

One instance per direction (UL or DL). Each sample is one aggregation window (default 100 ms).
"""
from __future__ import annotations

import enum
from collections import deque
from dataclasses import dataclass, field


class State(str, enum.Enum):
    CALIBRATING = "CALIBRATING"
    STEADY = "STEADY"
    ADAPT = "ADAPT"
    DEGRADED = "DEGRADED"
    RECOVERY = "RECOVERY"


@dataclass(frozen=True)
class Sample:
    t: float                  # seconds, monotonic
    rtt_ms: float | None      # median reflector RTT in the window; None = invalid probes
    load_mbps: float          # offered load into the shaper (qdisc byte counters)
    goodput_mbps: float       # delivered goodput (see docs/05: source differs for UL vs DL)


@dataclass
class Params:
    r_min: float = 2.0
    r_max: float = 1000.0
    r_base: float = 50.0
    e_hi: float = 20.0
    e_lo: float = 8.0
    refractory_s: float = 0.2
    gamma: float = 0.9
    dec_factor: float = 0.95
    dec_floor: float = 0.5
    u0: float = 0.03
    u_max: float = 0.12
    u_double_after: int = 4
    good_ticks: int = 4
    sat_load: float = 0.9
    idle_load: float = 0.5
    steady_after_s: float = 30.0
    steady_cap_per_min: int = 3
    drift_after_s: float = 60.0
    drift_interval_s: float = 20.0
    degraded_after_s: float = 30.0
    baseline_window_s: float = 300.0
    baseline_load: float = 0.2
    min_bloat_load_frac: float = 0.9  # set 0.20 on DL to detect upstream ISP drops < R


def _pct(values, q: float) -> float:
    s = sorted(values)
    if not s:
        raise ValueError("empty")
    k = (len(s) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


@dataclass
class CapacityController:
    params: Params
    rate: float
    state: State = State.CALIBRATING
    log: list = field(default_factory=list)  # (t, old, new, reason)

    def __post_init__(self):
        p = self.params
        self.rate = min(max(self.rate, p.r_min), p.r_max)
        self._low_load: deque = deque()      # (t, rtt) when load < baseline_load
        self._all_rtt: deque = deque(maxlen=50)
        self._rate_win: deque = deque(maxlen=5)
        self._high: deque = deque(maxlen=3)
        self._sat_n = 0
        self._good_n = 0
        self._u = p.u0
        self._succ = 0
        self._last_change = -1e9
        self._changes: deque = deque()
        self._invalid_since: float | None = None
        self._steady_rates: deque = deque(maxlen=60)
        self._last_bloat = 0.0
        self._last_drift = 0.0
        self._stable_since: float | None = None

    # ---- helpers -------------------------------------------------------
    def baseline(self) -> float | None:
        if len(self._low_load) >= 5:
            return _pct([r for _, r in self._low_load], 0.10)
        if len(self._all_rtt) >= 50:
            return _pct(self._all_rtt, 0.10)
        return None

    def b_safe(self) -> float:
        base = _pct(self._steady_rates, 0.10) if self._steady_rates else self.params.r_min
        return max(self.params.r_min, base)

    def _set(self, t: float, new: float, reason: str) -> None:
        p = self.params
        new = min(max(new, p.r_min), p.r_max)
        if abs(new - self.rate) < 1e-9:
            return
        self.log.append((t, self.rate, new, reason))
        self.rate = new
        self._last_change = t
        self._changes.append(t)
        self._stable_since = None

    # ---- main entry ----------------------------------------------------
    def update(self, s: Sample) -> float:
        p = self.params
        load = s.load_mbps / self.rate if self.rate > 0 else 0.0
        saturated = load >= p.sat_load
        while self._changes and s.t - self._changes[0] > 60:
            self._changes.popleft()
        self._rate_win.append(s.goodput_mbps)

        if s.rtt_ms is None:                                   # invalid probes
            if self._invalid_since is None:
                self._invalid_since = s.t
            if saturated and s.t - self._invalid_since >= p.degraded_after_s:
                if self.state != State.DEGRADED:
                    self._set(s.t, self.b_safe(), "probes invalid >= degraded_after_s: B_safe")
                self.state = State.DEGRADED
            return self.rate
        if self.state == State.DEGRADED:
            self.state = State.RECOVERY
        self._invalid_since = None

        self._all_rtt.append(s.rtt_ms)
        if load < p.baseline_load:
            self._low_load.append((s.t, s.rtt_ms))
        while self._low_load and s.t - self._low_load[0][0] > p.baseline_window_s:
            self._low_load.popleft()
        base = self.baseline()
        if base is None:
            self.state = State.CALIBRATING
            return self.rate
        if self.state == State.CALIBRATING:
            self.state = State.ADAPT

        e = s.rtt_ms - base
        # UL sees true offered load (use default min_bloat_load_frac=0.90).
        # DL sits behind the ISP bottleneck so an upstream drop caps arrival rate below R;
        # setting min_bloat_load_frac=0.20 on DL catches upstream drops without blaming idle links.
        active_for_bloat = saturated or (load >= p.min_bloat_load_frac and s.load_mbps >= p.r_min)
        self._high.append(active_for_bloat and e > p.e_hi)
        bloat = sum(self._high) >= 2
        self._sat_n = self._sat_n + 1 if saturated else 0
        self._good_n = self._good_n + 1 if (saturated and e < p.e_lo) else 0
        if bloat:
            self._last_bloat = s.t

        if s.t - self._last_change < p.refractory_s:           # refractory period
            return self.rate

        g90 = _pct(self._rate_win, 0.90)
        ext_cap = (e > p.e_lo) and self._sat_n >= 5 and len(self._rate_win) == 5 and g90 < 0.90 * self.rate
        recent = list(self._rate_win)[-3:]
        # drain guard: if delivered goodput already ~= shaper rate, our rate is not what keeps
        # the queue full (residual queue is draining), so do not decrease again on RTT alone.
        shaper_is_cause = sum(recent) / len(recent) < 0.96 * self.rate
        if (bloat and shaper_is_cause) or ext_cap:                                   # fast decrease (always allowed)
            new = max(p.r_min, max(p.dec_floor * self.rate, min(p.dec_factor * self.rate, p.gamma * g90)))
            self._set(s.t, new, "bloat" if bloat else "goodput below shaper")
            self._u, self._succ, self._good_n = p.u0, 0, 0
            self._high.clear()
            self.state = State.ADAPT
            return self.rate

        steady = self.state == State.STEADY
        if steady and len(self._changes) >= p.steady_cap_per_min:
            return self.rate                                   # STEADY-only change-rate cap
        if self._good_n >= p.good_ticks:                       # slow, accelerating increase
            self._set(s.t, self.rate * (1 + self._u), "increase")
            self._succ += 1
            self._good_n = 0
            if self._succ % p.u_double_after == 0:
                self._u = min(self._u * 2, p.u_max)
            self.state = State.ADAPT
            return self.rate
        if load < p.idle_load and s.t - self._last_bloat >= p.drift_after_s \
                and s.t - self._last_drift >= p.drift_interval_s:   # idle: drift to base
            self._last_drift = s.t
            tgt = self.rate * 1.02 if self.rate < p.r_base else self.rate * 0.98
            if (self.rate < p.r_base) == (tgt <= p.r_base):
                self._set(s.t, tgt, "idle drift")
        # STEADY entry: no change for steady_after_s and delay low
        if self._stable_since is None:
            self._stable_since = s.t
        if e < p.e_lo and s.t - self._stable_since >= p.steady_after_s:
            self.state = State.STEADY
            self._steady_rates.append(self.rate)
        elif self.state == State.RECOVERY:
            self.state = State.ADAPT
        return self.rate
