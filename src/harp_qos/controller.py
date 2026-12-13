"""Closed-loop HARP-QoS controller integrating Telemetry, Probes, Capacity v2, Enforcer, and Leases."""
from __future__ import annotations

import argparse
import json
import logging
import os
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .capacity import CapacityController, Params, Sample
from .enforcer import CommandRunner, SubprocessRunner, TransactionalEnforcer
from .lease import LeaseManager
from .probes import MultiReflectorProber, ReflectorTarget
from .telemetry import TelemetryCollector, parse_cake_json
from .verifier import DoNoHarmGuard, Verdict
from .watchdog_proc import WatchdogFiles, write_heartbeat

LOG = logging.getLogger(__name__)


@dataclass(frozen=True)
class ControllerConfig:
    netns: str = "harp_rtr"
    wan_dev: str = "r-wan"
    ifb_dev: str = "ifb-wan"
    ul_init_mbps: float = 19.0
    dl_init_mbps: float = 95.0
    ul_min_mbps: float = 2.0
    ul_max_mbps: float = 50.0
    dl_min_mbps: float = 2.0
    dl_max_mbps: float = 200.0
    tick_s: float = 0.1
    state_dir: Path = Path("/tmp/harp_ctrl")
    do_no_harm: bool = False
    in_class_live: Path | None = None
    be_shadow_live: Path | None = None
    idle_p50_ms: float = 20.0
    p95_ceiling_ms: float = 30.0
    shadow_margin_ms: float = 15.0
    mark_table: str = "harp_marks"


@dataclass(frozen=True)
class ClosedLoopStep:
    t: float
    rtt_ms: float | None
    dl_rx_bytes: int
    dl_tx_bytes: int
    ul_tx_bytes: int
    dt_s: float
    mono_t: float | None = None


@dataclass(frozen=True)
class TickRecord:
    t: float
    rtt_ms: float | None
    dl_load_mbps: float
    dl_goodput_mbps: float
    dl_rate_mbps: float
    dl_state: str
    ul_load_mbps: float
    ul_rate_mbps: float
    ul_state: str
    validity: str
    tc_update_ms: float
    active_leases: int
    marks_revoked: bool = False
    guard_verdict: str = "NONE"
    guard_reason: str = ""


class _JsonlTail:
    """Incrementally read appended JSON objects from a live JSONL file."""

    def __init__(self, path: Path | None):
        self.path = path
        self.offset = 0

    def read_new(self) -> list[dict[str, Any]]:
        if self.path is None or not self.path.is_file():
            return []
        rows: list[dict[str, Any]] = []
        with self.path.open("r", encoding="utf-8") as f:
            f.seek(self.offset)
            for line in f:
                s = line.strip()
                if not s:
                    continue
                try:
                    rows.append(json.loads(s))
                except json.JSONDecodeError:
                    break
            self.offset = f.tell()
        return rows


class HarpController:
    """Runs 100 ms closed-loop capacity & policy updates inside `cfg.netns`."""

    def __init__(
        self,
        cfg: ControllerConfig,
        lease_manager: LeaseManager,
        dl_ctl: CapacityController | None = None,
        ul_ctl: CapacityController | None = None,
        prober: Any = None,
        runner: CommandRunner | None = None,
    ):
        self.cfg = cfg
        self.lease_manager = lease_manager
        self.dl_ctl = dl_ctl or CapacityController(
            Params(
                r_min=cfg.dl_min_mbps,
                r_max=cfg.dl_max_mbps,
                r_base=cfg.dl_init_mbps,
                baseline_load=0.05,
                min_bloat_load_frac=0.05,
            ),
            rate=cfg.dl_init_mbps,
        )
        self.ul_ctl = ul_ctl or CapacityController(
            Params(
                r_min=cfg.ul_min_mbps,
                r_max=cfg.ul_max_mbps,
                r_base=cfg.ul_init_mbps,
                min_bloat_load_frac=0.90,
            ),
            rate=cfg.ul_init_mbps,
        )
        self.prober = prober
        self.enforcer = TransactionalEnforcer(cfg.netns, runner=runner)
        self.dl_telem = TelemetryCollector("dl", cfg.ifb_dev)
        self.ul_telem = TelemetryCollector("ul", cfg.wan_dev)
        self.wd_files = WatchdogFiles.in_dir(cfg.state_dir)
        self._prev_dl_rx: int | None = None
        self._prev_dl_tx: int | None = None
        self._prev_ul_tx: int | None = None
        self._last_applied_dl = cfg.dl_init_mbps
        self._last_applied_ul = cfg.ul_init_mbps
        self._last_hb = -1e9
        self._applied_lease_marks: dict[str, int] = {}
        self.guard: DoNoHarmGuard | None = (
            DoNoHarmGuard(
                idle_p50_ms=cfg.idle_p50_ms,
                p95_ceiling_ms=cfg.p95_ceiling_ms,
                shadow_margin_ms=cfg.shadow_margin_ms,
            )
            if cfg.do_no_harm
            else None
        )
        self._in_tail = _JsonlTail(cfg.in_class_live)
        self._be_tail = _JsonlTail(cfg.be_shadow_live)
        self.marks_revoked = False
        self.guard_verdict = "NONE"
        self.guard_reason = ""

    def step(self, obs: ClosedLoopStep) -> TickRecord:
        if self._prev_dl_rx is None:
            dl_load = 0.0
            dl_good = 0.0
            ul_load = 0.0
        else:
            dt = max(1e-3, obs.dt_s)
            dl_load = max(0, obs.dl_rx_bytes - self._prev_dl_rx) * 8.0 / (dt * 1_000_000.0)
            dl_good = max(0, obs.dl_tx_bytes - self._prev_dl_tx) * 8.0 / (dt * 1_000_000.0)
            ul_load = max(0, obs.ul_tx_bytes - self._prev_ul_tx) * 8.0 / (dt * 1_000_000.0)
        self._prev_dl_rx = obs.dl_rx_bytes
        self._prev_dl_tx = obs.dl_tx_bytes
        self._prev_ul_tx = obs.ul_tx_bytes

        if obs.rtt_ms is not None:
            rtt: float | None = obs.rtt_ms
            valid_str = "OK"
        elif self.prober is not None:
            probe_win = self.prober.collect_window(now=obs.t)
            rtt = probe_win.rtt_ms
            valid_str = "OK" if probe_win.valid else "PROBE_DEGRADED"
        else:
            rtt = None
            valid_str = "PROBE_DEGRADED"

        old_dl = self.dl_ctl.rate
        new_dl = self.dl_ctl.update(
            Sample(t=obs.t, rtt_ms=rtt, load_mbps=dl_load, goodput_mbps=dl_good)
        )
        old_ul = self.ul_ctl.rate
        new_ul = self.ul_ctl.update(
            Sample(t=obs.t, rtt_ms=rtt, load_mbps=ul_load, goodput_mbps=ul_load)
        )

        tc_ms = 0.0
        if abs(new_dl - self._last_applied_dl) >= 0.05 or abs(new_dl - old_dl) >= 0.05:
            res = self.enforcer.apply_rate_only(self.cfg.ifb_dev, round(new_dl, 2))
            tc_ms += res.duration_ms
            if res.ok:
                self._last_applied_dl = new_dl
        if abs(new_ul - self._last_applied_ul) >= 0.05 or abs(new_ul - old_ul) >= 0.05:
            res = self.enforcer.apply_rate_only(self.cfg.wan_dev, round(new_ul, 2))
            tc_ms += res.duration_ms
            if res.ok:
                self._last_applied_ul = new_ul

        if obs.t - self._last_hb >= 0.5:
            write_heartbeat(self.wd_files.heartbeat, pid=os.getpid())
            self._last_hb = obs.t

        if self.guard is not None:
            for row in self._in_tail.read_new():
                if "tx_s" in row:
                    self.guard.add_in_class_sample(float(row["tx_s"]), row.get("rtt_ms"))
            for row in self._be_tail.read_new():
                if "tx_s" in row:
                    self.guard.add_be_shadow_sample(float(row["tx_s"]), row.get("rtt_ms"))
            eval_t = obs.mono_t if obs.mono_t is not None else obs.t
            dec = self.guard.evaluate(eval_t)
            self.guard_verdict = dec.verdict.value
            self.guard_reason = dec.reason
            if dec.verdict == Verdict.REVERT and not self.marks_revoked:
                rev = self.enforcer.revoke_marks(table=self.cfg.mark_table)
                if rev.ok:
                    self.marks_revoked = True
                    LOG.warning("Do-no-harm REVERT executed at t=%.2fs: %s", obs.t, dec.reason)
                else:
                    LOG.error("Do-no-harm REVERT failed at t=%.2fs: %s", obs.t, rev.error)

        active = self.lease_manager.active()
        return TickRecord(
            t=round(obs.t, 3),
            rtt_ms=round(rtt, 3) if rtt is not None else None,
            dl_load_mbps=round(dl_load, 3),
            dl_goodput_mbps=round(dl_good, 3),
            dl_rate_mbps=round(self.dl_ctl.rate, 3),
            dl_state=self.dl_ctl.state.value,
            ul_load_mbps=round(ul_load, 3),
            ul_rate_mbps=round(self.ul_ctl.rate, 3),
            ul_state=self.ul_ctl.state.value,
            validity=valid_str,
            tc_update_ms=round(tc_ms, 3),
            active_leases=len(active),
            marks_revoked=self.marks_revoked,
            guard_verdict=self.guard_verdict,
            guard_reason=self.guard_reason,
        )


def _ns_prefix(netns: str) -> list[str]:
    ndir = os.environ.get("HARP_NETNS_DIR")
    if ndir and (Path(ndir) / f"{netns}.pid").is_file():
        pid = (Path(ndir) / f"{netns}.pid").read_text(encoding="utf-8").strip()
        return ["nsenter", "-n", "-t", pid]
    return ["ip", "netns", "exec", netns]


class NetnsRunner:
    """CommandRunner supporting both `ip netns exec` and `HARP_NETNS_DIR` userns PIDs."""

    def __init__(self, netns: str):
        self.netns = netns
        self._sub = SubprocessRunner(netns)

    def run(self, cmd: str):
        from .enforcer import CmdOutput, validate_command

        parts = validate_command(cmd, self.netns)
        if parts[:3] == ["ip", "netns", "exec"]:
            parts = [*_ns_prefix(self.netns), *parts[4:]]
        proc = subprocess.run(parts, capture_output=True, text=True, check=False)
        return CmdOutput(proc.returncode, proc.stdout, proc.stderr)


def _read_iface_bytes(netns: str, dev: str) -> tuple[int, int]:
    raw = subprocess.check_output(
        [*_ns_prefix(netns), "ip", "-s", "-j", "link", "show", "dev", dev],
        text=True,
    )
    stats = json.loads(raw)[0]["stats64"]
    return int(stats["rx"]["bytes"]), int(stats["tx"]["bytes"])


def _read_cake_sent_bytes(netns: str, dev: str) -> int:
    raw = subprocess.check_output(
        [*_ns_prefix(netns), "tc", "-s", "-j", "qdisc", "show", "dev", dev],
        text=True,
    )
    return sum(t.sent_bytes for t in parse_cake_json(raw, dev=dev))


def run_live(
    duration_s: float,
    out_jsonl: Path,
    reflectors: list[ReflectorTarget],
    cfg: ControllerConfig,
) -> None:
    """Run live 100 ms closed-loop controller in `cfg.netns` for `duration_s`."""
    prober = MultiReflectorProber(reflectors, rate_hz=30.0, window_s=cfg.tick_s, timeout_s=0.6)
    mgr = LeaseManager(devices={"h1": "alice", "h2": "bob", "h3": "carol"})
    ctrl = HarpController(cfg=cfg, lease_manager=mgr, prober=None, runner=NetnsRunner(cfg.netns))

    out_jsonl.parent.mkdir(parents=True, exist_ok=True)
    t_start = time.monotonic()
    prev_t = t_start

    with out_jsonl.open("w", encoding="utf-8") as f:
        while True:
            now = time.monotonic()
            elapsed = now - t_start
            if elapsed >= duration_s:
                break
            win = prober.collect_window(now=elapsed)
            try:
                wan_rx, wan_tx = _read_iface_bytes(cfg.netns, cfg.wan_dev)
                ifb_sent = _read_cake_sent_bytes(cfg.netns, cfg.ifb_dev)
            except (OSError, subprocess.SubprocessError, ValueError) as exc:
                LOG.error("counter read failed: %s", exc)
                break
            dt = max(1e-3, time.monotonic() - prev_t)
            prev_t = time.monotonic()
            rec = ctrl.step(
                ClosedLoopStep(
                    t=elapsed,
                    rtt_ms=win.rtt_ms,
                    dl_rx_bytes=wan_rx,
                    dl_tx_bytes=ifb_sent,
                    ul_tx_bytes=wan_tx,
                    dt_s=dt,
                    mono_t=time.monotonic(),
                )
            )
            f.write(json.dumps(asdict(rec)) + "\n")
            f.flush()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="harp_qos.controller")
    ap.add_argument("--duration", type=float, default=60.0)
    ap.add_argument("--out", required=True)
    ap.add_argument("--state-dir", default="/tmp/harp_ctrl")
    ap.add_argument("--dl-init", type=float, default=95.0)
    ap.add_argument("--ul-init", type=float, default=19.0)
    ap.add_argument("--reflectors", default="10.0.2.2:5601,10.0.2.3:5602,10.0.2.4:5603")
    ap.add_argument("--do-no-harm", action="store_true")
    ap.add_argument("--in-class-live")
    ap.add_argument("--be-shadow-live")
    ap.add_argument("--idle-p50", type=float, default=20.0)
    ap.add_argument("--p95-ceiling", type=float, default=30.0)
    ap.add_argument("--shadow-margin", type=float, default=15.0)
    args = ap.parse_args(argv)
    targets = []
    for i, item in enumerate(args.reflectors.split(",")):
        host, port_s = item.rsplit(":", 1)
        targets.append(ReflectorTarget(host, int(port_s), f"r{i}"))
    cfg = ControllerConfig(
        dl_init_mbps=args.dl_init,
        ul_init_mbps=args.ul_init,
        state_dir=Path(args.state_dir),
        do_no_harm=args.do_no_harm,
        in_class_live=Path(args.in_class_live) if args.in_class_live else None,
        be_shadow_live=Path(args.be_shadow_live) if args.be_shadow_live else None,
        idle_p50_ms=args.idle_p50,
        p95_ceiling_ms=args.p95_ceiling,
        shadow_margin_ms=args.shadow_margin,
    )
    run_live(args.duration, Path(args.out), targets, cfg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
