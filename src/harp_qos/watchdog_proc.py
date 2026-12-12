"""Separate supervised watchdog process (docs/07_VERIFIER_WATCHDOG.md, P6-1).

Contracts:
- Runs independently of the controller so `kill -9` on the controller triggers FAILSAFE.
- Polls 1 Hz heartbeat file + commit-confirm timer via verifier.WatchdogLogic.
- Logs every transition and action to `events.jsonl` and writes restore/failsafe markers
  (plus optional safe restore script execution inside `harp_*` netns).
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import shlex
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from .verifier import WatchdogLogic

LOG = logging.getLogger(__name__)


@dataclass(frozen=True)
class WatchdogFiles:
    heartbeat: Path
    commit_confirm: Path
    failsafe_marker: Path
    restore_marker: Path
    events_log: Path

    @classmethod
    def in_dir(cls, state_dir: str | Path) -> WatchdogFiles:
        d = Path(state_dir)
        return cls(
            heartbeat=d / "heartbeat.json",
            commit_confirm=d / "commit_confirm.json",
            failsafe_marker=d / "failsafe.json",
            restore_marker=d / "restore.json",
            events_log=d / "events.jsonl",
        )


def write_heartbeat(path: str | Path, pid: int) -> None:
    """Controller calls this at >=1 Hz to signal liveness."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps({"ts": time.time(), "mono": time.monotonic(), "pid": pid}), encoding="utf-8")
    tmp.replace(p)


def arm_commit_confirm(path: str | Path, confirm_s: float = 10.0) -> None:
    """Arm commit-confirm timer before a material dataplane change."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(
        json.dumps({"armed_mono": time.monotonic(), "confirm_s": confirm_s, "confirmed": False}),
        encoding="utf-8",
    )
    tmp.replace(p)


def confirm_commit(path: str | Path) -> None:
    """Confirm pending change before the commit-confirm timer expires."""
    p = Path(path)
    if not p.exists():
        return
    data = json.loads(p.read_text(encoding="utf-8"))
    data["confirmed"] = True
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data), encoding="utf-8")
    tmp.replace(p)


def _heartbeat_is_healthy(hb_path: Path, ttl_s: float, now_wall: float) -> bool:
    if not hb_path.exists():
        return False
    try:
        data = json.loads(hb_path.read_text(encoding="utf-8"))
        age = now_wall - float(data["ts"])
        return 0.0 <= age <= ttl_s or age < 0.0 and abs(age) <= ttl_s
    except (OSError, ValueError, KeyError, TypeError):
        return False


def _sync_commit_confirm(logic: WatchdogLogic, cc_path: Path, now_mono: float, last_armed: float | None) -> float | None:
    if not cc_path.exists():
        return last_armed
    try:
        data = json.loads(cc_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return last_armed
    armed = float(data.get("armed_mono", 0.0))
    confirmed = bool(data.get("confirmed", False))
    if confirmed:
        logic.confirm()
        return armed
    if last_armed != armed:
        logic.confirm_s = float(data.get("confirm_s", logic.confirm_s))
        logic.arm_commit_confirm(now_mono)
        return armed
    return last_armed


def run(
    state_dir: str | Path,
    tick_s: float = 1.0,
    miss_limit: int = 3,
    confirm_s: float = 10.0,
    heartbeat_ttl_s: float = 1.5,
    b_safe_ul: float = 10.0,
    b_safe_dl: float = 50.0,
    restore_cmd: list[str] | None = None,
    max_ticks: int | None = None,
) -> int:
    """Run the watchdog supervision loop until interrupted or `max_ticks` reached."""
    files = WatchdogFiles.in_dir(state_dir)
    files.events_log.parent.mkdir(parents=True, exist_ok=True)
    logic = WatchdogLogic(miss_limit=miss_limit, confirm_s=confirm_s)
    last_armed: float | None = None
    ticks = 0

    while max_ticks is None or ticks < max_ticks:
        now_m = time.monotonic()
        now_w = time.time()
        last_armed = _sync_commit_confirm(logic, files.commit_confirm, now_m, last_armed)
        hb_ok = _heartbeat_is_healthy(files.heartbeat, heartbeat_ttl_s, now_w)
        actions = logic.tick(now_m, hb_ok)

        if actions:
            rec = {
                "ts": now_w,
                "state": logic.state,
                "actions": actions,
                "b_safe_ul": b_safe_ul,
                "b_safe_dl": b_safe_dl,
            }
            with files.events_log.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec) + "\n")
            if "apply_b_safe" in actions:
                files.failsafe_marker.write_text(json.dumps(rec), encoding="utf-8")
            if "restore_snapshot" in actions:
                files.restore_marker.write_text(json.dumps(rec), encoding="utf-8")
            if restore_cmd:
                cmd = restore_cmd
                ndir = os.environ.get("HARP_NETNS_DIR")
                if len(cmd) >= 4 and cmd[:3] == ["ip", "netns", "exec"] and ndir:
                    pid_file = Path(ndir) / f"{cmd[3]}.pid"
                    if pid_file.is_file():
                        cmd = ["nsenter", "-n", "-t", pid_file.read_text(encoding="utf-8").strip(), *cmd[4:]]
                subprocess.run(cmd, check=False)

        ticks += 1
        time.sleep(tick_s)
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="harp_qos.watchdog_proc")
    ap.add_argument("--state-dir", required=True)
    ap.add_argument("--tick-s", type=float, default=1.0)
    ap.add_argument("--miss-limit", type=int, default=3)
    ap.add_argument("--confirm-s", type=float, default=10.0)
    ap.add_argument("--heartbeat-ttl-s", type=float, default=1.5)
    ap.add_argument("--b-safe-ul", type=float, default=10.0)
    ap.add_argument("--b-safe-dl", type=float, default=50.0)
    ap.add_argument("--restore-cmd", help="Safe netns restore command executed on FAILSAFE/restore")
    ap.add_argument("--max-ticks", type=int)
    args = ap.parse_args(argv)
    restore_parts = shlex.split(args.restore_cmd) if args.restore_cmd else None
    return run(
        state_dir=args.state_dir,
        tick_s=args.tick_s,
        miss_limit=args.miss_limit,
        confirm_s=args.confirm_s,
        heartbeat_ttl_s=args.heartbeat_ttl_s,
        b_safe_ul=args.b_safe_ul,
        b_safe_dl=args.b_safe_dl,
        restore_cmd=restore_parts,
        max_ticks=args.max_ticks,
    )


if __name__ == "__main__":
    sys.exit(main())
