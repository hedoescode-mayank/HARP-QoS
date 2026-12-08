"""Subprocess kill -9 and commit-confirm tests for watchdog_proc (docs/07, P6-1)."""
from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

from harp_qos.watchdog_proc import (
    WatchdogFiles,
    arm_commit_confirm,
    confirm_commit,
    write_heartbeat,
)


def test_watchdog_survives_controller_kill9_and_triggers_failsafe(tmp_path: Path):
    files = WatchdogFiles.in_dir(tmp_path)
    # Launch a dummy controller process we will SIGKILL
    ctrl = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    write_heartbeat(files.heartbeat, pid=ctrl.pid)

    wd = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "harp_qos.watchdog_proc",
            "--state-dir",
            str(tmp_path),
            "--tick-s",
            "0.15",
            "--miss-limit",
            "3",
            "--heartbeat-ttl-s",
            "0.2",
            "--b-safe-ul",
            "12.0",
            "--b-safe-dl",
            "45.0",
            "--max-ticks",
            "30",
        ]
    )
    try:
        time.sleep(0.25)
        os.kill(ctrl.pid, signal.SIGKILL)
        ctrl.wait(timeout=2.0)

        # Wait up to 2.0 s for watchdog to detect dead controller and enter FAILSAFE
        deadline = time.monotonic() + 2.0
        while time.monotonic() < deadline:
            if files.failsafe_marker.exists():
                break
            time.sleep(0.05)

        assert files.failsafe_marker.exists()
        marker = json.loads(files.failsafe_marker.read_text())
        assert marker["state"] == "FAILSAFE"
        assert marker["b_safe_ul"] == 12.0 and marker["b_safe_dl"] == 45.0
        assert "apply_b_safe" in marker["actions"]
    finally:
        wd.terminate()
        wd.wait(timeout=3.0)


def test_commit_confirm_timeout_triggers_restore(tmp_path: Path):
    files = WatchdogFiles.in_dir(tmp_path)
    write_heartbeat(files.heartbeat, pid=os.getpid())
    arm_commit_confirm(files.commit_confirm, confirm_s=0.3)

    wd = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "harp_qos.watchdog_proc",
            "--state-dir",
            str(tmp_path),
            "--tick-s",
            "0.1",
            "--confirm-s",
            "0.3",
            "--heartbeat-ttl-s",
            "5.0",
            "--max-ticks",
            "15",
        ]
    )
    try:
        deadline = time.monotonic() + 2.0
        while time.monotonic() < deadline:
            write_heartbeat(files.heartbeat, pid=os.getpid())
            if files.restore_marker.exists():
                break
            time.sleep(0.08)
        assert files.restore_marker.exists()
    finally:
        wd.terminate()
        wd.wait(timeout=3.0)

    # Confirm helper clears pending commit-confirm
    arm_commit_confirm(files.commit_confirm, confirm_s=1.0)
    confirm_commit(files.commit_confirm)
    assert json.loads(files.commit_confirm.read_text())["confirmed"] is True
