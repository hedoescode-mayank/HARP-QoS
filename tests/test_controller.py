"""Unit tests for closed-loop HARP controller wiring (P3-3, P5-2, P6-1)."""
from __future__ import annotations

import json
from pathlib import Path

from harp_qos.capacity import CapacityController, Params
from harp_qos.controller import ClosedLoopStep, ControllerConfig, HarpController
from harp_qos.enforcer import CmdOutput
from harp_qos.lease import FakeClock, LeaseManager
from harp_qos.probes import ProbeWindow


class _DummyRunner:
    def __init__(self):
        self.cmds: list[str] = []

    def run(self, cmd: str) -> CmdOutput:
        self.cmds.append(cmd)
        return CmdOutput(0, "[]", "")


class _StaticProber:
    def __init__(self, rtt_ms: float | None = 20.0):
        self.rtt_ms = rtt_ms

    def collect_window(self, now: float | None = None) -> ProbeWindow:
        return ProbeWindow(
            t=now or 0.0,
            rtt_ms=self.rtt_ms,
            valid=self.rtt_ms is not None,
            valid_reflectors=3 if self.rtt_ms is not None else 0,
            total_reflectors=3,
            spread_ms=0.5 if self.rtt_ms is not None else None,
            reason="ok" if self.rtt_ms is not None else "down",
        )


def test_controller_step_updates_shaper_on_bloat_and_writes_heartbeat(tmp_path: Path):
    runner = _DummyRunner()
    cfg = ControllerConfig(
        netns="harp_rtr",
        wan_dev="r-wan",
        ifb_dev="ifb-wan",
        ul_init_mbps=19.0,
        dl_init_mbps=95.0,
        state_dir=tmp_path,
    )
    mgr = LeaseManager(FakeClock(), devices={"h1": "alice"})
    dl_ctl = CapacityController(
        Params(r_min=2.0, r_max=200.0, r_base=50.0, min_bloat_load_frac=0.20),
        rate=95.0,
    )
    ul_ctl = CapacityController(
        Params(r_min=2.0, r_max=50.0, r_base=19.0, min_bloat_load_frac=0.90),
        rate=19.0,
    )
    ctrl = HarpController(
        cfg=cfg,
        lease_manager=mgr,
        dl_ctl=dl_ctl,
        ul_ctl=ul_ctl,
        prober=_StaticProber(20.0),
        runner=runner,
    )

    # Calibrate baseline at low load (<20% of 95 Mbps)
    for i in range(6):
        ctrl.step(ClosedLoopStep(t=i * 0.1, rtt_ms=20.0, dl_rx_bytes=i * 50_000, dl_tx_bytes=i * 50_000,
                                 ul_tx_bytes=i * 10_000, dt_s=0.1))

    # Saturate DL with 20 Mbps external bottleneck + 100 ms bloat, while UL only sends 2.5 Mbps call
    b_rx = 300_000
    b_tx = 300_000
    u_tx = 60_000
    for i in range(6, 15):
        b_rx += int(20e6 / 8 * 0.1)
        b_tx += int(20e6 / 8 * 0.1)
        u_tx += int(2.5e6 / 8 * 0.1)
        ctrl.step(ClosedLoopStep(t=i * 0.1, rtt_ms=120.0, dl_rx_bytes=b_rx, dl_tx_bytes=b_tx,
                                 ul_tx_bytes=u_tx, dt_s=0.1))

    assert dl_ctl.rate < 95.0
    assert ul_ctl.rate == 19.0  # UL must NOT cut rate due to DL bloat when UL load is only 2.5/19!
    assert any("tc qdisc change dev ifb-wan" in c for c in runner.cmds)
    assert (tmp_path / "heartbeat.json").exists()


def test_controller_do_no_harm_revokes_marks_from_live_jsonl(tmp_path: Path):
    runner = _DummyRunner()
    in_live = tmp_path / "in.live.jsonl"
    be_live = tmp_path / "be.live.jsonl"
    in_live.write_text("", encoding="utf-8")
    be_live.write_text("", encoding="utf-8")
    cfg = ControllerConfig(
        netns="harp_rtr",
        ul_init_mbps=9.5,
        dl_init_mbps=23.75,
        state_dir=tmp_path,
        do_no_harm=True,
        in_class_live=in_live,
        be_shadow_live=be_live,
        idle_p50_ms=25.0,
        p95_ceiling_ms=30.0,
        shadow_margin_ms=15.0,
    )
    ctrl = HarpController(
        cfg=cfg,
        lease_manager=LeaseManager(FakeClock(), devices={"h1": "alice"}),
        prober=_StaticProber(20.0),
        runner=runner,
    )
    recs = []
    with in_live.open("a", encoding="utf-8") as fin, be_live.open("a", encoding="utf-8") as fbe:
        for i in range(60):
            t = i * 0.1
            for k in range(3):
                fin.write(json.dumps({"seq": i * 3 + k, "tx_s": t, "rtt_ms": 95.0}) + "\n")
                fbe.write(json.dumps({"seq": i * 3 + k, "tx_s": t, "rtt_ms": 90.0}) + "\n")
            fin.flush()
            fbe.flush()
            recs.append(
                ctrl.step(ClosedLoopStep(t=t, rtt_ms=20.0, dl_rx_bytes=i * 1000, dl_tx_bytes=i * 1000, ul_tx_bytes=i * 500, dt_s=0.1))
            )
    assert ctrl.marks_revoked is True
    assert any(r.guard_verdict == "REVERT" and r.marks_revoked for r in recs)
    assert any("nft flush chain inet harp_marks forward" in c for c in runner.cmds)
    assert any("nft add rule inet harp_marks forward ct mark set 0 meta mark set 0" in c for c in runner.cmds)


def test_dl_controller_catches_20m_drop_above_100m_rate(tmp_path: Path):
    """Regression test for R4 Seed 202 bug: 19.6/102.5=0.191 must still trigger bloat reduction."""
    runner = _DummyRunner()
    cfg = ControllerConfig(netns="harp_rtr", dl_init_mbps=102.5, ul_init_mbps=19.0, state_dir=tmp_path)
    ctrl = HarpController(cfg=cfg, lease_manager=LeaseManager(FakeClock(), devices={"h1": "alice"}),
                          prober=_StaticProber(20.0), runner=runner)
    for i in range(6):
        ctrl.step(ClosedLoopStep(t=i * 0.1, rtt_ms=20.0, dl_rx_bytes=i * 25_000, dl_tx_bytes=i * 25_000,
                                 ul_tx_bytes=i * 10_000, dt_s=0.1))
    rx = tx = 200_000
    for i in range(6, 20):
        rx += int(19.6e6 / 8 * 0.1)
        tx += int(19.6e6 / 8 * 0.1)
        ctrl.step(ClosedLoopStep(t=i * 0.1, rtt_ms=200.0, dl_rx_bytes=rx, dl_tx_bytes=tx,
                                 ul_tx_bytes=100_000, dt_s=0.1))
    assert ctrl.dl_ctl.rate < 25.0
