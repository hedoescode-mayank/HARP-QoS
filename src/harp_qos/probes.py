"""Multi-reflector active RTT prober (docs/05_CAPACITY_CONTROLLER.md, P3-2).

Contract:
- Probes >= 20 Hz across >= 3 independent reflectors, aggregated into 100 ms windows.
- Uses persistent non-blocking UDP sockets so delayed replies (e.g. 250 ms bufferbloat RTT)
  are measured accurately across window boundaries rather than falsely timing out.
- Emits ProbeWindow with median RTT and validity flag (`valid=False`, `rtt_ms=None` when
  fewer than `min_valid_reflectors` have answered within `stale_window_s` or spread > max).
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
        timeout_s: float = 0.5,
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
        self._socks: dict[int, socket.socket] = {}
        self._inflight: dict[int, tuple[int, float]] = {}

    def _ensure_socks(self) -> None:
        if not self._socks:
            for idx, tgt in enumerate(self.targets):
                s = socket.socket(_sock_family(tgt.host), socket.SOCK_DGRAM)
                s.setblocking(False)
                self._socks[idx] = s

    def close(self) -> None:
        for s in self._socks.values():
            s.close()
        self._socks.clear()
        self._inflight.clear()

    def _drain(self, per_ref: dict[int, list[float]]) -> None:
        for s in self._socks.values():
            while True:
                try:
                    data, _ = s.recvfrom(512)
                except (BlockingIOError, TimeoutError, OSError):
                    break
                if len(data) >= _PROBE_HDR.size:
                    r_idx, seq, tx_t = _PROBE_HDR.unpack_from(data)
                    self._inflight.pop(seq, None)
                    per_ref.setdefault(r_idx, []).append((time.monotonic() - tx_t) * 1000.0)

    def collect_window(self, now: float | None = None) -> ProbeWindow:
        """Probe reflectors for one `window_s` interval and aggregate arrived RTT samples."""
        self._ensure_socks()
        ts = time.monotonic() if now is None else now
        probes_in_win = max(len(self.targets), round(self.rate_hz * self.window_s))
        per_ref: dict[int, list[float]] = {}

        spacing = self.window_s / probes_in_win
        for k in range(probes_in_win):
            idx = k % len(self.targets)
            tgt = self.targets[idx]
            self._seq += 1
            tx_now = time.monotonic()
            pkt = _PROBE_HDR.pack(idx, self._seq, tx_now)
            self._inflight[self._seq] = (idx, tx_now)
            try:
                self._socks[idx].sendto(pkt, (tgt.host, tgt.port))
            except OSError as exc:
                LOG.debug("probe send failed for %s:%s: %s", tgt.host, tgt.port, exc)
            self._drain(per_ref)
            if k + 1 < probes_in_win:
                time.sleep(spacing)

        # Wait briefly if fewer than all targets have replied in this window yet
        if len(per_ref) < len(self.targets):
            end_wait = time.monotonic() + min(0.02, self.window_s * 0.25)
            while time.monotonic() < end_wait and len(per_ref) < len(self.targets):
                self._drain(per_ref)
                if len(per_ref) >= len(self.targets):
                    break
                time.sleep(0.002)

        # Prune expired inflight entries older than max(0.5, timeout_s)
        cutoff = time.monotonic() - max(0.5, self.timeout_s)
        stale_seqs = [seq for seq, (_idx, tx_t) in self._inflight.items() if tx_t < cutoff]
        for seq in stale_seqs:
            del self._inflight[seq]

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
    prober = MultiReflectorProber(targets=targets, **kwargs)
    try:
        return prober.collect_window()
    finally:
        prober.close()
