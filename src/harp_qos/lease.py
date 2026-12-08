"""Intent lease manager (docs/06_LEASES_API.md). Pure logic with an injectable clock."""
from __future__ import annotations

import json
import time
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path

PROFILES = {  # profile -> (CAKE diffserv4 tin, tin threshold %). Threshold is NOT a reservation.
    "interactive_realtime": ("voice", 25.0),
    "streaming_priority": ("video", 50.0),
    "background": ("bulk", 6.25),
}
TTL_MIN, TTL_MAX, TTL_DEFAULT, MAX_PER_DEVICE = 60, 3600, 900, 2


class LeaseError(Exception):
    pass


class AuthError(LeaseError):
    pass


class ConflictError(LeaseError):
    def __init__(self, msg: str, holders: list[str]):
        super().__init__(msg)
        self.holders = holders


class SystemClock:
    def monotonic(self) -> float:
        return time.monotonic()

    def wall(self) -> float:
        return time.time()


class FakeClock:
    def __init__(self, mono: float = 1000.0, wall: float = 1_700_000_000.0):
        self.m, self.w = mono, wall

    def monotonic(self) -> float:
        return self.m

    def wall(self) -> float:
        return self.w

    def advance(self, s: float) -> None:
        self.m += s
        self.w += s

    def step_wall(self, s: float) -> None:  # NTP/step: wall moves, monotonic does not
        self.w += s


@dataclass
class Lease:
    lease_id: str
    device_id: str
    profile: str
    scope: str
    owner: str
    created_wall: float
    expires_wall: float
    deadline_mono: float
    boot_id: str

    @property
    def tin(self) -> str:
        return PROFILES[self.profile][0]

    @property
    def threshold_pct(self) -> float:
        return PROFILES[self.profile][1]


class LeaseManager:
    def __init__(self, clock=None, devices: dict[str, str] | None = None,
                 state_file: str | None = None, boot_id: str | None = None,
                 audit_file: str | None = None):
        self.clock = clock or SystemClock()
        self.devices = devices or {}          # device_id -> owner caller_id
        self.boot_id = boot_id or self._read_boot_id()
        self.state_file = Path(state_file) if state_file else None
        self.audit_file = Path(audit_file) if audit_file else None
        self.leases: dict[str, Lease] = {}
        self.audit: list[dict] = []
        if self.state_file and self.state_file.exists():
            self._restore()

    @staticmethod
    def _read_boot_id() -> str:
        try:
            return Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        except OSError:
            return "no-boot-id"

    def _log(self, event: str, **kw) -> None:
        rec = {"ts": self.clock.wall(), "event": event, **kw}
        self.audit.append(rec)
        if self.audit_file:
            with self.audit_file.open("a") as f:
                f.write(json.dumps(rec) + "\n")

    def _persist(self) -> None:
        if self.state_file:
            self.state_file.write_text(json.dumps([asdict(v) for v in self.leases.values()]))

    def _restore(self) -> None:
        now_m, now_w = self.clock.monotonic(), self.clock.wall()
        for d in json.loads(self.state_file.read_text()):
            ls = Lease(**d)
            if ls.boot_id == self.boot_id:
                # same boot: trust monotonic deadline; a wall-clock step must not extend privilege
                remaining = ls.deadline_mono - now_m
            else:
                # after reboot: conservative wall-clock remainder; invalid/backward time -> expire
                remaining = ls.expires_wall - now_w
                if now_w < ls.created_wall:
                    remaining = 0
            if remaining > 0:
                ls.deadline_mono, ls.boot_id = now_m + remaining, self.boot_id
                self.leases[ls.lease_id] = ls
        self._persist()

    def expire(self) -> list[str]:
        now = self.clock.monotonic()
        gone = [k for k, v in self.leases.items() if v.deadline_mono <= now]
        for k in gone:
            self._log("expire", lease_id=k)
            del self.leases[k]
        if gone:
            self._persist()
        return gone

    def active(self, device_id: str | None = None) -> list[Lease]:
        self.expire()
        return [v for v in self.leases.values() if device_id in (None, v.device_id)]

    def create(self, caller: str, role: str, device_id: str, profile: str,
               scope: str = "class", ttl: int = TTL_DEFAULT) -> Lease:
        self.expire()
        if role not in ("admin", "member", "guest"):
            raise AuthError(f"unknown role {role!r}")
        if role == "guest":
            raise AuthError("guests cannot create leases")
        if device_id not in self.devices:
            raise AuthError(f"device {device_id!r} is not enrolled")
        if role == "member" and self.devices[device_id] != caller:
            raise AuthError("members may lease only their own devices")
        if profile not in PROFILES or scope not in ("class", "device"):
            raise ValueError("bad profile or scope")
        if not TTL_MIN <= ttl <= TTL_MAX:
            raise ValueError(f"ttl must be {TTL_MIN}..{TTL_MAX} s")
        cur = self.active(device_id)
        if len(cur) >= MAX_PER_DEVICE:
            raise ConflictError("max concurrent leases reached", [c.lease_id for c in cur])
        if any(c.profile != profile for c in cur):
            raise ConflictError("conflicting class on device", [c.lease_id for c in cur])
        now_m, now_w = self.clock.monotonic(), self.clock.wall()
        ls = Lease(uuid.uuid4().hex[:12], device_id, profile, scope, caller,
                   now_w, now_w + ttl, now_m + ttl, self.boot_id)
        self.leases[ls.lease_id] = ls
        self._log("create", lease_id=ls.lease_id, caller=caller, device=device_id,
                  profile=profile, scope=scope, ttl=ttl)
        self._persist()
        return ls

    def cancel(self, lease_id: str, caller: str, role: str) -> None:
        self.expire()
        ls = self.leases.get(lease_id)
        if ls is None:
            raise KeyError(lease_id)
        if role != "admin" and ls.owner != caller:
            raise AuthError("only owner or admin may cancel")
        del self.leases[lease_id]
        self._log("cancel", lease_id=lease_id, caller=caller)
        self._persist()
