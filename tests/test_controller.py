"""Unit tests for closed-loop HARP controller wiring (P3-3, P5-2, P6-1)."""
from __future__ import annotations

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
    dl_ctl = CapacityController(Params(r_min=2.0, r_max=200.0, r_base=50.0), rate=95.0)
    ul_ctl = CapacityController(Params(r_min=2.0, r_max=50.0, r_base=19.0), rate=19.0)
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

    # Saturate with 20 Mbps external bottleneck + 100 ms bloat -> DL shaper steps down
    b_rx = 300_000
    b_tx = 300_000
    for i in range(6, 15):
        b_rx += int(20e6 / 8 * 0.1)
        b_tx += int(20e6 / 8 * 0.1)
        ctrl.step(ClosedLoopStep(t=i * 0.1, rtt_ms=120.0, dl_rx_bytes=b_rx, dl_tx_bytes=b_tx,
                                 ul_tx_bytes=0, dt_s=0.1))

    assert dl_ctl.rate < 95.0
    assert any("tc qdisc change dev ifb-wan" in c for c in runner.cmds)
    assert (tmp_path / "heartbeat.json").exists()
