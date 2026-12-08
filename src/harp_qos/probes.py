"""Multi-reflector active RTT prober (docs/05_CAPACITY_CONTROLLER.md, P3-2).

Contract:
- Probes >= 20 Hz across >= 3 independent reflectors, aggregated into 100 ms windows.
- Emits ProbeWindow with median RTT and validity flag (`valid=False`, `rtt_ms=None` when
  fewer than `min_valid_reflectors` respond or inter-reflector spread exceeds threshold).
- Probes remain best-effort (no privileged fwmark) to observe true queue delay.
"""
from __future__ import annotations

import ipaddress
import logging
import socket
import statistics
import struct
import threading
import time
from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from typing import Self

LOG = logging.getLogger(__name__)

_PROBE_HDR = struct.Struct("!IQd")  # reflector_idx, seq, tx_mono_s


@dataclass(frozen=True)
class ReflectorTarget:
    host: str
    port: int
    name: str = ""


@dataclass(frozen=True)
class ProbeWindow:
    t: float
    rtt_ms: float | None
    valid: bool
    valid_reflectors: int
    total_reflectors: int
    spread_ms: float | None
    reason: str


def _sock_family(host: str) -> int:
    try:
        return socket.AF_INET6 if ipaddress.ip_address(host).version == 6 else socket.AF_INET
    except ValueError:
        return socket.AF_INET


class UdpReflectorServer:
    """Lightweight UDP reflector server for testbed `harp_srv` reflectors."""

    def __init__(self, bind_addr: tuple[str, int]):
        self._sock = socket.socket(_sock_family(bind_addr[0]), socket.SOCK_DGRAM)
        self._sock.bind(bind_addr)
        self._sock.settimeout(0.1)
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._serve, daemon=True)
        self._thread.start()

    @property
    def address(self) -> tuple[str, int]:
        addr = self._sock.getsockname()
        return (str(addr[0]), int(addr[1]))

    def _serve(self) -> None:
        while not self._stop.is_set():
            try:
                data, peer = self._sock.recvfrom(512)
            except TimeoutError:
                continue
            except OSError:
                break
            try:
                self._sock.sendto(data, peer)
            except OSError as exc:
                LOG.debug("reflector reply error: %s", exc)

    def close(self) -> None:
        self._stop.set()
        self._sock.close()
        self._thread.join(timeout=1.0)

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_args) -> None:
        self.close()


class MultiReflectorProber:
    """Sends >=20 probes/s across >=3 reflectors and aggregates 100 ms ProbeWindows."""

    def __init__(
        self,
        targets: Sequence[ReflectorTarget],
        rate_hz: float = 30.0,
        window_s: float = 0.1,
        min_valid_reflectors: int = 2,
        max_spread_ms: float = 150.0,
        timeout_s: float = 0.08,
    ):
        if len(targets) < 3:
            raise ValueError("at least 3 reflectors required (docs/05_CAPACITY_CONTROLLER.md)")
        if rate_hz < 20.0:
            raise ValueError("probe rate must be >= 20 Hz")
        self.targets = list(targets)
        self.rate_hz = rate_hz
        self.window_s = window_s
        self.min_valid_reflectors = min_valid_reflectors
        self.max_spread_ms = max_spread_ms
        self.timeout_s = timeout_s
        self._seq = 0

    def collect_window(self, now: float | None = None) -> ProbeWindow:
        """Probe reflectors for one window_s interval and return aggregated ProbeWindow."""
        ts = time.monotonic() if now is None else now
        probes_in_win = max(len(self.targets), round(self.rate_hz * self.window_s))
        per_ref: dict[int, list[float]] = {}
        socks: dict[int, socket.socket] = {}

        try:
            for idx, tgt in enumerate(self.targets):
                s = socket.socket(_sock_family(tgt.host), socket.SOCK_DGRAM)
                s.settimeout(0.005)
                socks[idx] = s

            spacing = self.window_s / probes_in_win
            for k in range(probes_in_win):
                idx = k % len(self.targets)
                tgt = self.targets[idx]
                self._seq += 1
                pkt = _PROBE_HDR.pack(idx, self._seq, time.monotonic())
                try:
                    socks[idx].sendto(pkt, (tgt.host, tgt.port))
                except OSError as exc:
                    LOG.debug("probe send failed for %s:%s: %s", tgt.host, tgt.port, exc)
                if k + 1 < probes_in_win:
                    time.sleep(spacing)

            deadline = time.monotonic() + self.timeout_s
            while time.monotonic() < deadline:
                got_any = False
                for idx, s in socks.items():
                    try:
                        data, _ = s.recvfrom(512)
                    except (TimeoutError, OSError):
                        continue
                    if len(data) >= _PROBE_HDR.size:
                        r_idx, _seq, tx_t = _PROBE_HDR.unpack_from(data)
                        per_ref.setdefault(r_idx, []).append((time.monotonic() - tx_t) * 1000.0)
                        got_any = True
                if len(per_ref) == len(self.targets) and sum(len(v) for v in per_ref.values()) >= probes_in_win:
                    break
                if not got_any:
                    time.sleep(0.002)
        finally:
            for s in socks.values():
                s.close()

        ref_medians = [statistics.median(v) for v in per_ref.values() if v]
        n_valid = len(ref_medians)
        if n_valid < self.min_valid_reflectors:
            return ProbeWindow(
                t=ts,
                rtt_ms=None,
                valid=False,
                valid_reflectors=n_valid,
                total_reflectors=len(self.targets),
                spread_ms=None,
                reason=f"only {n_valid}/{len(self.targets)} reflectors responded",
            )
        spread = max(ref_medians) - min(ref_medians)
        if spread > self.max_spread_ms:
            return ProbeWindow(
                t=ts,
                rtt_ms=None,
                valid=False,
                valid_reflectors=n_valid,
                total_reflectors=len(self.targets),
                spread_ms=spread,
                reason=f"reflector disagreement {spread:.1f}ms > {self.max_spread_ms}ms",
            )
        return ProbeWindow(
            t=ts,
            rtt_ms=statistics.median(ref_medians),
            valid=True,
            valid_reflectors=n_valid,
            total_reflectors=len(self.targets),
            spread_ms=spread,
            reason="ok",
        )


def collect_window(targets: Sequence[ReflectorTarget], **kwargs) -> ProbeWindow:
    """Convenience wrapper collecting one 100 ms window across >=3 reflectors."""
    return MultiReflectorProber(targets=targets, **kwargs).collect_window()
