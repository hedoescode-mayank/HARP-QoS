"""Call-shaped UDP echo canary (docs/07_VERIFIER_WATCHDOG.md, docs/09_EXPERIMENTS.md, P4-3).

Generates call-shaped traffic (30 fps video frame bursts + 64 kbps / 50 pps audio) or gamer
traffic (60 pps / 120 B) over UDP, echoes from an endpoint in the target namespace, and reports
per-packet RTT, consecutive-RTT jitter, loss fraction, and loss burst length.
"""
from __future__ import annotations

import argparse
import ipaddress
import json
import logging
import socket
import struct
import sys
import threading
import time
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from .analysis import percentile

if TYPE_CHECKING:
    from typing import Self

LOG = logging.getLogger(__name__)

_HDR = struct.Struct("!BQd")  # kind (0=audio, 1=video, 2=gamer), seq, tx_mono_s
_KIND_CODE = {"audio": 0, "video": 1, "gamer": 2}
_CODE_KIND = {v: k for k, v in _KIND_CODE.items()}


@dataclass(frozen=True)
class CanaryConfig:
    target_host: str
    target_port: int
    duration_s: float = 10.0
    audio_pps: float = 50.0
    audio_bytes: int = 160
    video_fps: float = 30.0
    video_frame_bytes: int = 10000    # ~2.4 Mbps at 30 fps; total call ~2.5 Mbps
    chunk_bytes: int = 1250
    gamer_pps: float = 0.0            # set >0 (e.g. 60.0) for gamer mode
    gamer_bytes: int = 120
    timeout_s: float = 0.5
    fwmark: int | None = None


@dataclass(frozen=True)
class CanarySummary:
    tx_packets: int
    rx_packets: int
    loss_fraction: float
    max_loss_burst: int
    rtt_p50_ms: float | None
    rtt_p95_ms: float | None
    rtt_p99_ms: float | None
    jitter_p95_ms: float | None
    jitter_p99_ms: float | None


def _sock_family(host: str) -> int:
    try:
        return socket.AF_INET6 if ipaddress.ip_address(host).version == 6 else socket.AF_INET
    except ValueError:
        return socket.AF_INET


class CanaryEchoServer:
    """Threaded UDP echo server reflecting canary packets untouched."""

    def __init__(self, bind_addr: tuple[str, int]):
        family = _sock_family(bind_addr[0])
        self._sock = socket.socket(family, socket.SOCK_DGRAM)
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
                data, peer = self._sock.recvfrom(4096)
            except TimeoutError:
                continue
            except OSError:
                break
            try:
                self._sock.sendto(data, peer)
            except OSError as exc:
                LOG.debug("echo sendto failed: %s", exc)

    def close(self) -> None:
        self._stop.set()
        self._sock.close()
        self._thread.join(timeout=1.0)

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_args) -> None:
        self.close()


def _build_schedule(cfg: CanaryConfig) -> list[tuple[float, str, int]]:
    events: list[tuple[float, str, int]] = []
    if cfg.audio_pps > 0:
        dt = 1.0 / cfg.audio_pps
        t = 0.0
        while t < cfg.duration_s:
            events.append((t, "audio", max(_HDR.size, cfg.audio_bytes)))
            t += dt
    if cfg.video_fps > 0 and cfg.video_frame_bytes > 0:
        dt = 1.0 / cfg.video_fps
        t = 0.0
        while t < cfg.duration_s:
            rem = cfg.video_frame_bytes
            while rem > 0:
                sz = min(cfg.chunk_bytes, rem)
                events.append((t, "video", max(_HDR.size, sz)))
                rem -= sz
            t += dt
    if cfg.gamer_pps > 0:
        dt = 1.0 / cfg.gamer_pps
        t = 0.0
        while t < cfg.duration_s:
            events.append((t, "gamer", max(_HDR.size, cfg.gamer_bytes)))
            t += dt
    events.sort(key=lambda item: item[0])
    return events


def summarize_samples(samples: Sequence[tuple[int, str, float | None]]) -> CanarySummary:
    """Compute latency, consecutive-RTT jitter, loss fraction, and max loss burst."""
    tx = len(samples)
    rtts = [r for _, _, r in samples if r is not None]
    rx = len(rtts)
    max_burst = 0
    cur_burst = 0
    for _, _, r in samples:
        if r is None:
            cur_burst += 1
            max_burst = max(max_burst, cur_burst)
        else:
            cur_burst = 0
    jitters = [abs(rtts[i] - rtts[i - 1]) for i in range(1, len(rtts))]
    return CanarySummary(
        tx_packets=tx,
        rx_packets=rx,
        loss_fraction=(1.0 - rx / tx) if tx else 0.0,
        max_loss_burst=max_burst,
        rtt_p50_ms=percentile(rtts, 0.50) if rtts else None,
        rtt_p95_ms=percentile(rtts, 0.95) if rtts else None,
        rtt_p99_ms=percentile(rtts, 0.99) if rtts else None,
        jitter_p95_ms=percentile(jitters, 0.95) if jitters else (0.0 if rtts else None),
        jitter_p99_ms=percentile(jitters, 0.99) if jitters else (0.0 if rtts else None),
    )


def run_canary(
    cfg: CanaryConfig,
    output_jsonl: str | Path | None = None,
    live_jsonl: str | Path | None = None,
) -> CanarySummary:
    """Run the scheduled UDP canary against target_host:target_port and return summary."""
    events = _build_schedule(cfg)
    family = _sock_family(cfg.target_host)
    sock = socket.socket(family, socket.SOCK_DGRAM)
    if cfg.fwmark is not None and hasattr(socket, "SO_MARK"):
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_MARK, cfg.fwmark)
    sock.setblocking(False)

    sent_meta: list[tuple[int, str, float]] = []
    sent_tx: dict[int, float] = {}
    rtts: dict[int, float] = {}
    t0 = time.monotonic()

    live_f = None
    if live_jsonl:
        lp = Path(live_jsonl)
        lp.parent.mkdir(parents=True, exist_ok=True)
        live_f = lp.open("w", encoding="utf-8")

    try:
        for seq, (offset_s, kind, pkt_bytes) in enumerate(events):
            target_t = t0 + offset_s
            while True:
                now = time.monotonic()
                if now >= target_t:
                    break
                _drain_replies(sock, rtts, sent_tx=sent_tx, live_f=live_f)
                time.sleep(min(0.005, max(0.0, target_t - now)))
            tx_t = time.monotonic()
            hdr = _HDR.pack(_KIND_CODE[kind], seq, tx_t)
            payload = hdr + b"\x00" * max(0, pkt_bytes - _HDR.size)
            sock.sendto(payload, (cfg.target_host, cfg.target_port))
            sent_meta.append((seq, kind, tx_t))
            sent_tx[seq] = tx_t
            _drain_replies(sock, rtts, sent_tx=sent_tx, live_f=live_f)

        deadline = time.monotonic() + cfg.timeout_s
        while time.monotonic() < deadline and len(rtts) < len(sent_meta):
            _drain_replies(sock, rtts, sent_tx=sent_tx, live_f=live_f)
            time.sleep(0.002)
    finally:
        if live_f is not None:
            live_f.close()
        sock.close()

    rows = [(seq, kind, rtts.get(seq)) for seq, kind, _ in sent_meta]
    if output_jsonl:
        p = Path(output_jsonl)
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("w", encoding="utf-8") as f:
            for (seq, kind, tx_t), (_, _, rtt) in zip(sent_meta, rows):
                f.write(json.dumps({"seq": seq, "kind": kind, "tx_s": tx_t, "rtt_ms": rtt}) + "\n")
    return summarize_samples(rows)


def _drain_replies(
    sock: socket.socket,
    rtts: dict[int, float],
    sent_tx: dict[int, float] | None = None,
    live_f=None,
) -> None:
    while True:
        try:
            data, _ = sock.recvfrom(4096)
        except (TimeoutError, BlockingIOError):
            break
        except OSError:
            break
        if len(data) >= _HDR.size:
            kind_code, seq, tx_t = _HDR.unpack_from(data)
            if seq not in rtts:
                rtt = (time.monotonic() - tx_t) * 1000.0
                rtts[seq] = rtt
                if live_f is not None:
                    live_f.write(
                        json.dumps({
                            "seq": seq,
                            "kind": _CODE_KIND.get(kind_code, "audio"),
                            "tx_s": sent_tx.get(seq, tx_t) if sent_tx else tx_t,
                            "rtt_ms": rtt,
                        }) + "\n"
                    )
                    live_f.flush()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="harp_qos.canary")
    sub = ap.add_subparsers(dest="cmd", required=True)
    srv = sub.add_parser("server")
    srv.add_argument("--bind", default="0.0.0.0")
    srv.add_argument("--port", type=int, default=5500)

    cli = sub.add_parser("client")
    cli.add_argument("--host", required=True)
    cli.add_argument("--port", type=int, default=5500)
    cli.add_argument("--duration", type=float, default=10.0)
    cli.add_argument("--mode", choices=("call", "gamer", "shadow"), default="call")
    cli.add_argument("--fwmark", type=int)
    cli.add_argument("--out", help="Output JSONL path")
    cli.add_argument("--live-jsonl", help="Incremental flushed JSONL stream for closed-loop guardrails")

    args = ap.parse_args(argv)
    if args.cmd == "server":
        with CanaryEchoServer((args.bind, args.port)):
            try:
                while True:
                    time.sleep(1.0)
            except KeyboardInterrupt:
                return 0
    if args.mode == "gamer":
        cfg = CanaryConfig(
            target_host=args.host,
            target_port=args.port,
            duration_s=args.duration,
            audio_pps=0.0,
            video_fps=0.0,
            gamer_pps=60.0,
            gamer_bytes=120,
            fwmark=args.fwmark,
        )
    elif args.mode == "shadow":
        cfg = CanaryConfig(
            target_host=args.host,
            target_port=args.port,
            duration_s=args.duration,
            audio_pps=20.0,
            audio_bytes=160,
            video_fps=0.0,
            video_frame_bytes=0,
            fwmark=args.fwmark,
        )
    else:
        cfg = CanaryConfig(
            target_host=args.host,
            target_port=args.port,
            duration_s=args.duration,
            fwmark=args.fwmark,
        )
    summary = run_canary(cfg, output_jsonl=args.out, live_jsonl=args.live_jsonl)
    print(json.dumps(asdict(summary)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
