"""SYNTHETIC S2 software-in-the-loop model. NOT a measurement: never report as network evidence."""
from __future__ import annotations

from .capacity import CapacityController, Params, Sample

LABEL = "SYNTHETIC (software-in-the-loop, simplified queue model; not a network measurement)"


def simulate_s2(seed_rtt_ms: float = 20.0, dt: float = 0.1, total_s: float = 60.0,
                step_down_s: float = 10.0, step_up_s: float = 40.0,
                c_hi: float = 100.0, c_lo: float = 20.0, buffer_ms: float = 250.0):
    ctl = CapacityController(Params(r_min=2, r_max=200, r_base=50), rate=0.95 * c_hi)
    queue_mbit, rows, t = 0.0, [], 0.0
    while t < total_s:
        cap = c_lo if step_down_s <= t < step_up_s else c_hi
        out = min(ctl.rate, cap)                                   # backlogged sender
        queue_mbit = max(0.0, queue_mbit + (ctl.rate - cap) * dt)
        queue_mbit = min(queue_mbit, cap * buffer_ms / 1000.0)
        rtt = seed_rtt_ms + queue_mbit / cap * 1000.0
        ctl.update(Sample(t=t, rtt_ms=rtt, load_mbps=ctl.rate, goodput_mbps=out))
        rows.append((round(t, 1), cap, round(ctl.rate, 3), round(rtt, 1), ctl.state.value))
        t += dt
    return rows


def convergence(rows, step_t: float, new_cap: float, up: bool, stay_s: float = 2.0):
    """Seconds after step_t until the rate is within 10% of R*=0.95C (down) or >=90% of R* (up)
    AND stays there for stay_s (first entry alone hides undershoot/oscillation)."""
    r_star = 0.95 * new_cap
    def ok(rate):
        return rate >= 0.9 * r_star if up else abs(rate - r_star) / r_star <= 0.10
    for i, (t, _, rate, _, _) in enumerate(rows):
        if t < step_t or not ok(rate):
            continue
        window = [r for tt, _, r, _, _ in rows[i:] if tt <= t + stay_s]
        if all(ok(r) for r in window):
            return round(t - step_t, 1)
    return None
