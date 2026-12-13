import pytest

from harp_qos import analysis, synthetic, tcplan
from harp_qos.capacity import CapacityController, Params, Sample, State
from harp_qos.classifier import Flow, classify
from harp_qos.lease import AuthError, ConflictError, FakeClock, LeaseManager
from harp_qos.verifier import DoNoHarmGuard, Obs, Verdict, Verifier, WatchdogLogic


# ---------------- capacity (SYNTHETIC model: logic checks only, not network evidence) -------------
def test_s2_synthetic_targets():
    rows = synthetic.simulate_s2()
    assert synthetic.convergence(rows, 10, 20, False) <= 3.0
    assert synthetic.convergence(rows, 40, 100, True) <= 30.0


def test_decrease_is_bounded_per_step():
    c = CapacityController(Params(r_min=2, r_max=200), rate=100)
    for i in range(60):   # calibrate baseline at 20 ms, saturated
        c.update(Sample(i * 0.1, 20.0, 100, 100))
    before = c.rate
    t = 6.0
    while c.rate == before and t < 8:
        c.update(Sample(t, 300.0, 100, 20)); t += 0.1
    assert c.rate >= 0.5 * before - 1e-6


def test_invalid_probes_hold_then_bsafe():
    c = CapacityController(Params(r_min=2, r_max=200), rate=50)
    for i in range(60):
        c.update(Sample(i * 0.1, 20.0, 50, 50))
    r0 = c.rate
    for k in range(100):           # 10 s invalid: hold
        c.update(Sample(6 + k * 0.1, None, 50, 50))
    assert c.rate == r0
    for k in range(100, 400):      # >30 s saturated, still invalid
        c.update(Sample(6 + k * 0.1, None, 50, 50))
    assert c.state == State.DEGRADED and c.rate >= 2


def test_idle_low_goodput_is_not_low_capacity():
    c = CapacityController(Params(r_min=2, r_max=200), rate=50)
    for i in range(300):
        c.update(Sample(i * 0.1, 20.0, 1.0, 1.0))   # nearly idle
    assert c.rate >= 50 * 0.97


# ---------------- leases -----------------
def mgr(**k):
    return LeaseManager(FakeClock(), devices={"laptop": "alice", "tv": "bob"}, boot_id="b1", **k)


def test_lease_roles_and_ttl():
    m = mgr()
    with pytest.raises(AuthError):
        m.create("guest1", "guest", "laptop", "interactive_realtime")
    with pytest.raises(AuthError):
        m.create("bob", "member", "laptop", "interactive_realtime")
    ls = m.create("alice", "member", "laptop", "interactive_realtime", ttl=60)
    assert ls.tin == "voice" and ls.threshold_pct == 25.0
    m.clock.advance(59.0); assert len(m.active()) == 1
    m.clock.advance(1.5); assert m.active() == []
    with pytest.raises(ValueError):
        m.create("alice", "member", "laptop", "interactive_realtime", ttl=10)


def test_lease_quota_and_conflict():
    m = mgr()
    m.create("alice", "member", "laptop", "interactive_realtime")
    with pytest.raises(ConflictError):
        m.create("alice", "member", "laptop", "background")
    m.create("alice", "member", "laptop", "interactive_realtime")
    with pytest.raises(ConflictError) as e:
        m.create("alice", "member", "laptop", "interactive_realtime")
    assert len(e.value.holders) == 2


def test_lease_restart_and_clock_step(tmp_path):
    f = str(tmp_path / "state.json")
    m = LeaseManager(FakeClock(), {"laptop": "alice"}, f, boot_id="b1")
    m.create("alice", "member", "laptop", "interactive_realtime", ttl=120)
    # same boot, wall clock jumps forward 1 h: privilege must NOT be extended or cut by the step
    m.clock.step_wall(3600)
    m2 = LeaseManager(m.clock, {"laptop": "alice"}, f, boot_id="b1")
    assert len(m2.active()) == 1
    # reboot with wall-clock stepped backwards: expire conservatively
    m3 = LeaseManager(FakeClock(mono=5.0, wall=1_600_000_000.0), {"laptop": "alice"}, f, boot_id="b2")
    assert m3.active() == []


# ---------------- verifier / watchdog -----------------
def run(v, start, secs, **kw):
    out = None
    for i in range(int(secs * 10)):
        out = v.observe(Obs(t=start + i * 0.1, **kw))
        if out.verdict not in (Verdict.PENDING, Verdict.INCONCLUSIVE):
            return out
    return out


def test_accept_clean():
    v = Verifier(); v.begin(0.0)
    assert run(v, 0.0, 6, slo_ok=True).verdict == Verdict.ACCEPT


def test_revert_on_sustained_breach_not_blip():
    v = Verifier(); v.begin(0.0)
    assert run(v, 0.0, 2, slo_ok=False).verdict != Verdict.REVERT   # <3 s
    v2 = Verifier(); v2.begin(0.0)
    assert run(v2, 0.0, 6, slo_ok=False).verdict == Verdict.REVERT


def test_confounder_is_inconclusive_not_revert_f3():
    v = Verifier(); v.begin(0.0)
    d = run(v, 0.0, 4, slo_ok=True, load_change_frac=0.5)
    assert d.verdict == Verdict.INCONCLUSIVE and d.confounded


def test_freeze_after_repeated_reverts_f4():
    v = Verifier(); t = 0.0
    last = None
    for _ in range(3):
        v.begin(t); last = run(v, t, 8, slo_ok=False); t += 10
    assert last.verdict == Verdict.FREEZE and v.frozen
    with pytest.raises(RuntimeError):
        v.begin(t)


def test_bulk_floor_breach_reverts():
    v = Verifier(); v.begin(0.0)
    assert run(v, 0.0, 6, slo_ok=True, bulk_share=0.01).verdict == Verdict.REVERT


def test_verifier_spec_p95_ceiling_and_shadow_rule():
    v = Verifier()  # spec defaults: p95_ceiling_ms=30.0, shadow_margin_ms=15.0
    v.begin(0.0)
    assert run(v, 0.0, 6, slo_ok=True, in_class_added_p95_ms=45.0).verdict == Verdict.REVERT

    v2 = Verifier()
    v2.begin(0.0)
    # Within 30ms added p95, but in-class p99 exceeds BE shadow p99 by 20ms (> 15ms margin)
    d = run(v2, 0.0, 6, slo_ok=True, in_class_added_p95_ms=20.0, in_class_p99_ms=55.0, be_shadow_p99_ms=35.0)
    assert d.verdict == Verdict.REVERT


def test_do_no_harm_guard_dual_canary_blip_vs_sustained():
    g = DoNoHarmGuard(idle_p50_ms=20.0, window_s=5.0, breach_s=3.0, p95_ceiling_ms=30.0, shadow_margin_ms=15.0)
    # Settle first second + build clean 5s baseline window
    for i in range(50):
        t = i * 0.1
        g.add_in_class_sample(t, 25.0)
        g.add_be_shadow_sample(t, 28.0)
        assert g.evaluate(t).verdict in (Verdict.PENDING, Verdict.ACCEPT)

    # Brief 0.2 s spike (> 30ms ceiling) < 5% of 5s window must NOT revoke
    for i in range(50, 52):
        t = i * 0.1
        g.add_in_class_sample(t, 75.0)
        g.add_be_shadow_sample(t, 75.0)
        assert g.evaluate(t).verdict != Verdict.REVERT
    for i in range(52, 90):
        t = i * 0.1
        g.add_in_class_sample(t, 24.0)
        g.add_be_shadow_sample(t, 26.0)
        assert g.evaluate(t).verdict != Verdict.REVERT

    # Sustained >=3.0 s degradation relative to BE shadow triggers REVERT
    rev = None
    for i in range(90, 150):
        t = i * 0.1
        g.add_in_class_sample(t, 48.0)
        g.add_be_shadow_sample(t, 25.0)
        rev = g.evaluate(t)
        if rev.verdict == Verdict.REVERT:
            break
    assert rev is not None and rev.verdict == Verdict.REVERT and g.revoked


def test_watchdog_failsafe_and_commit_confirm():
    w = WatchdogLogic()
    assert w.tick(0, True) == []
    assert w.tick(1, False) == [] and w.state == "SUSPECT"
    w.tick(2, False)
    acts = w.tick(3, False)
    assert w.state == "FAILSAFE" and "apply_b_safe" in acts
    w2 = WatchdogLogic(); w2.arm_commit_confirm(0.0)
    assert w2.tick(9.0, True) == [] and w2.tick(10.0, True) == ["restore_snapshot"]
    w3 = WatchdogLogic(); w3.arm_commit_confirm(0.0); w3.confirm()
    assert w3.tick(11.0, True) == []


# ---------------- tcplan / classifier / analysis -----------------
def test_tcplan_order_and_validation():
    cmds = tcplan.ingress("wan0", "ifb-wan", 90, zone=1)
    f = next(c for c in cmds if "matchall" in c)
    assert f.index("action ct") < f.index("ctinfo cpmark") < f.index("mirred")
    assert "dual-dsthost nat ingress" in cmds[-1]
    for bad in (("wan0; rm -rf /", 10), ("wan0", 0)):
        with pytest.raises(ValueError):
            tcplan.egress(*bad)


def test_classifier_abstains_and_ignores_identity():
    assert classify(Flow("udp", 5, 1, 100, 50, 0.1, 1)).label == "UNKNOWN"
    assert classify(Flow("udp", 500, 10, 120, 60, 0.06, 1)).label == "INTERACTIVE_REALTIME"
    assert classify(Flow("tcp", 9000, 60, 1400, 900, 40, 50)).label == "BULK"
    assert classify(Flow("tcp", 100, 2, 600, 30, 0.2, 1)).label == "UNKNOWN"


def test_ping_parse_and_percentile():
    txt = ("[1700000000.100000] 64 bytes from 10.0.2.2: icmp_seq=1 ttl=63 time=20.5 ms\n"
           "[1700000000.150000] 64 bytes from 10.0.2.2: icmp_seq=3 ttl=63 time=22.0 ms\n")
    rows = analysis.parse_ping(txt)
    assert [r[1] for r in rows] == [1, 3] and rows[0][2] == 20.5
    assert analysis.loss_fraction(rows) == pytest.approx(1 / 3)
    assert analysis.percentile([1, 2, 3, 4, 5], 0.5) == 3


def test_jain_catches_starvation_that_raw_jain_hides():
    # judge's example: 8 equal hosts, one fully starved -> Jain 0.875 passes a 0.85 target
    g = [10.0] * 7 + [0.0]
    assert analysis.jain(g) == pytest.approx(0.875)
    s = analysis.satisfaction(g, [10.0] * 8, 80.0)
    assert min(s) == 0.0 and analysis.satisfaction_jain(g, [10.0] * 8, 80.0) == pytest.approx(0.875)
    assert analysis.max_min_fair([1, 10, 10], 21) == [1, 10, 10]
    assert analysis.max_min_fair([1, 20, 20], 21) == [1, 10, 10]


def test_bootstrap_is_deterministic():
    d = [-5, -6, -4, -7, -5, -6, -3, -5, -6, -4]
    m, lo, hi = analysis.bootstrap_median_ci(d, n=2000, seed=1)
    assert lo <= m <= hi < 0
    assert analysis.bootstrap_median_ci(d, n=2000, seed=1) == (m, lo, hi)
