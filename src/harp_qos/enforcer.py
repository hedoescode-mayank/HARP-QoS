"""Transactional tc/nft enforcer with netns safety guard (docs/04, docs/07, P4-1).

Contracts:
- Validates that every command operates strictly inside `ip netns exec harp_*` (or `modprobe ifb`).
- Captures tc qdisc/filter and nft ruleset snapshot prior to structural changes.
- Rolls back automatically if any command fails or post-apply verification fails.
- Skips duplicate identical plans idempotently; uses `tc qdisc change` for rate-only updates.
"""
from __future__ import annotations

import logging
import re
import shlex
import subprocess
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Protocol

from . import tcplan

LOG = logging.getLogger(__name__)

_NETNS_RE = re.compile(r"^harp_[A-Za-z0-9_]{1,32}$")
_SHELL_META = re.compile(r"[;&|`$><]")


class SafetyError(RuntimeError):
    """Raised if a command targets a host interface or non-testbed namespace."""


@dataclass(frozen=True)
class CmdOutput:
    returncode: int
    stdout: str
    stderr: str


class CommandRunner(Protocol):
    def run(self, cmd: str) -> CmdOutput: ...


def validate_command(cmd: str, expected_netns: str) -> list[str]:
    """Ensure command runs strictly inside `ip netns exec <harp_*>` (or `modprobe ifb`)."""
    if not _NETNS_RE.match(expected_netns):
        raise SafetyError(f"invalid testbed namespace {expected_netns!r}; must match harp_*")
    if _SHELL_META.search(cmd):
        raise SafetyError(f"refusing shell metacharacters in command: {cmd!r}")
    parts = shlex.split(cmd)
    if parts == ["modprobe", "ifb"]:
        return parts
    if len(parts) < 5 or parts[:3] != ["ip", "netns", "exec"] or parts[3] != expected_netns:
        raise SafetyError(
            f"command must begin with 'ip netns exec {expected_netns} ...', got {cmd!r}"
        )
    return parts


class SubprocessRunner:
    """Executes validated commands without shell=True."""

    def __init__(self, expected_netns: str):
        self.expected_netns = expected_netns

    def run(self, cmd: str) -> CmdOutput:
        parts = validate_command(cmd, self.expected_netns)
        proc = subprocess.run(parts, capture_output=True, text=True, check=False)
        return CmdOutput(proc.returncode, proc.stdout, proc.stderr)


@dataclass(frozen=True)
class Snapshot:
    netns: str
    tc_qdisc: str
    tc_filter: str
    nft_ruleset: str
    captured_at: float


@dataclass(frozen=True)
class ApplyResult:
    ok: bool
    rolled_back: bool
    skipped_idempotent: bool
    duration_ms: float
    error: str = ""


class TransactionalEnforcer:
    """Snapshot -> apply -> verify -> rollback enforcer scoped to one harp_* netns."""

    def __init__(
        self,
        netns: str,
        runner: CommandRunner | None = None,
        verify_fn: Callable[[], bool] | None = None,
    ):
        if not _NETNS_RE.match(netns):
            raise SafetyError(f"refusing non-testbed namespace {netns!r}")
        self.netns = netns
        self.runner: CommandRunner = runner or SubprocessRunner(netns)
        self.verify_fn = verify_fn
        self.last_plan: tuple[str, ...] | None = None
        self.last_snapshot: Snapshot | None = None

    def _exec(self, cmd: str) -> CmdOutput:
        validate_command(cmd, self.netns)
        return self.runner.run(cmd)

    def snapshot(self) -> Snapshot:
        """Capture current tc qdisc, tc filter, and nft ruleset in `self.netns`."""
        q = self._exec(f"ip netns exec {self.netns} tc qdisc show")
        f = self._exec(f"ip netns exec {self.netns} tc filter show")
        n = self._exec(f"ip netns exec {self.netns} nft list ruleset")
        snap = Snapshot(
            netns=self.netns,
            tc_qdisc=q.stdout,
            tc_filter=f.stdout,
            nft_ruleset=n.stdout,
            captured_at=time.monotonic(),
        )
        self.last_snapshot = snap
        return snap

    def restore(self, snap: Snapshot) -> bool:
        """Best-effort restore of root qdiscs captured in `snap`."""
        ok = True
        for line in snap.tc_qdisc.splitlines():
            parts = line.split()
            if "dev" in parts and "root" in parts:
                dev = parts[parts.index("dev") + 1]
                kind = parts[1]
                if kind == "pfifo":
                    limit = parts[parts.index("limit") + 1] if "limit" in parts else "1000p"
                    cmd = f"ip netns exec {self.netns} tc qdisc replace dev {dev} root pfifo limit {limit}"
                elif kind == "cake":
                    cmd = f"ip netns exec {self.netns} tc qdisc replace dev {dev} root cake"
                else:
                    cmd = f"ip netns exec {self.netns} tc qdisc del dev {dev} root"
                res = self._exec(cmd)
                if res.returncode != 0:
                    ok = False
        self.last_plan = None
        return ok

    def apply_plan(self, commands: Sequence[str], *, force: bool = False) -> ApplyResult:
        """Snapshot, validate, apply `commands`, verify, and rollback on any failure."""
        t0 = time.monotonic()
        plan = tuple(commands)
        for cmd in plan:
            validate_command(cmd, self.netns)
        if not force and self.last_plan == plan:
            return ApplyResult(
                ok=True,
                rolled_back=False,
                skipped_idempotent=True,
                duration_ms=(time.monotonic() - t0) * 1000.0,
            )

        snap = self.snapshot()
        for cmd in plan:
            out = self._exec(cmd)
            if out.returncode != 0:
                LOG.error("enforcer command failed (%s): %s", out.returncode, out.stderr.strip())
                self.restore(snap)
                return ApplyResult(
                    ok=False,
                    rolled_back=True,
                    skipped_idempotent=False,
                    duration_ms=(time.monotonic() - t0) * 1000.0,
                    error=out.stderr.strip() or f"exit {out.returncode}",
                )

        if self.verify_fn is not None and not self.verify_fn():
            LOG.error("post-apply verification failed; rolling back")
            self.restore(snap)
            return ApplyResult(
                ok=False,
                rolled_back=True,
                skipped_idempotent=False,
                duration_ms=(time.monotonic() - t0) * 1000.0,
                error="post-apply verify_fn returned False",
            )

        self.last_plan = plan
        return ApplyResult(
            ok=True,
            rolled_back=False,
            skipped_idempotent=False,
            duration_ms=(time.monotonic() - t0) * 1000.0,
        )

    def apply_rate_only(self, dev: str, mbit: float) -> ApplyResult:
        """Rate-only CAKE update using `tc qdisc change` to preserve queue state."""
        cmd = tcplan.rate_only(dev, mbit, netns=self.netns)
        t0 = time.monotonic()
        out = self._exec(cmd)
        dur = (time.monotonic() - t0) * 1000.0
        if out.returncode != 0:
            LOG.error("rate_only change failed on %s: %s", dev, out.stderr.strip())
            return ApplyResult(False, False, False, dur, out.stderr.strip())
        return ApplyResult(True, False, False, dur)

    def revoke_marks(self, table: str = "harp_marks", chain: str = "forward") -> ApplyResult:
        """Flush nft policy marks and reset conntrack/meta marks to 0 (Best Effort)."""
        if not re.fullmatch(r"[A-Za-z0-9_]{1,32}", table) or not re.fullmatch(r"[A-Za-z0-9_]{1,32}", chain):
            raise ValueError(f"invalid nft table/chain identifier: {table!r}/{chain!r}")
        t0 = time.monotonic()
        cmds = (
            f"ip netns exec {self.netns} nft flush chain inet {table} {chain}",
            f"ip netns exec {self.netns} nft add rule inet {table} {chain} ct mark set 0 meta mark set 0",
        )
        for cmd in cmds:
            out = self._exec(cmd)
            if out.returncode != 0:
                dur = (time.monotonic() - t0) * 1000.0
                LOG.error("revoke_marks failed (%s): %s", cmd, out.stderr.strip())
                return ApplyResult(False, False, False, dur, out.stderr.strip() or f"exit {out.returncode}")
        return ApplyResult(True, False, False, (time.monotonic() - t0) * 1000.0)


def apply_plan(
    netns: str,
    commands: Sequence[str],
    runner: CommandRunner | None = None,
) -> ApplyResult:
    """Apply tc/nft commands transactionally inside `netns`."""
    return TransactionalEnforcer(netns=netns, runner=runner).apply_plan(commands)
