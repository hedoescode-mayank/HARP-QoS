"""Real kernel socket TCP/UDP multi-stream load generator (fallback when iperf3 is absent)."""
from __future__ import annotations

import argparse
import json
import socket
import sys
import threading
import time
from dataclasses import asdict, dataclass

_CHUNK = b"H" * 32768


@dataclass(frozen=True)
class LoadResult:
    streams: int
    duration_s: float
    reverse: bool
    total_bytes: int
    mbps: float
    per_stream_mbps: list[float]


class TcpLoadServer:
    """Multi-connection TCP sink/source server for testbed bulk traffic."""

    def __init__(self, bind_host: str = "0.0.0.0", port: int = 5201):
        family = socket.AF_INET6 if ":" in bind_host else socket.AF_INET
        self._sock = socket.socket(family, socket.SOCK_STREAM)
        self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._sock.bind((bind_host, port))
        self._sock.listen(64)
        self._sock.settimeout(0.2)
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._accept_loop, daemon=True)
        self._thread.start()

    @property
    def address(self) -> tuple[str, int]:
        addr = self._sock.getsockname()
        return (str(addr[0]), int(addr[1]))

    def _accept_loop(self) -> None:
        while not self._stop.is_set():
            try:
                conn, _ = self._sock.accept()
            except TimeoutError:
                continue
            except OSError:
                break
            threading.Thread(target=self._handle, args=(conn,), daemon=True).start()

    def _handle(self, conn: socket.socket) -> None:
        try:
            conn.settimeout(2.0)
            hdr = conn.recv(2)
            if not hdr:
                return
            if hdr.startswith(b"R"):
                while not self._stop.is_set():
                    try:
                        conn.sendall(_CHUNK)
                    except OSError:
                        break
            else:
                while not self._stop.is_set():
                    try:
                        data = conn.recv(65536)
                        if not data:
                            break
                    except TimeoutError:
                        continue
                    except OSError:
                        break
        finally:
            conn.close()

    def close(self) -> None:
        self._stop.set()
        self._sock.close()
        self._thread.join(timeout=1.0)

    def __enter__(self):
        return self

    def __exit__(self, *_a):
        self.close()


def run_tcp_load(
    host: str,
    port: int = 5201,
    streams: int = 4,
    duration_s: float = 10.0,
    reverse: bool = True,
    fwmark: int | None = None,
    max_mbps: float | None = None,
) -> LoadResult:
    """Run `streams` parallel real TCP flows for `duration_s` and measure kernel goodput."""
    family = socket.AF_INET6 if ":" in host else socket.AF_INET
    counts = [0] * streams
    t0 = time.monotonic()
    deadline = t0 + duration_s
    per_bps = (max_mbps * 1_000_000.0 / (8.0 * max(1, streams))) if max_mbps else None
    recv_sz = 4096 if per_bps is not None else 65536
    send_blk = _CHUNK[:4096] if per_bps is not None else _CHUNK

    def worker(idx: int) -> None:
        s = socket.socket(family, socket.SOCK_STREAM)
        if fwmark is not None and hasattr(socket, "SO_MARK"):
            s.setsockopt(socket.SOL_SOCKET, socket.SO_MARK, fwmark)
        s.settimeout(2.0)
        try:
            s.connect((host, port))
            s.sendall(b"R\n" if reverse else b"U\n")
            while time.monotonic() < deadline:
                try:
                    if reverse:
                        data = s.recv(recv_sz)
                        if not data:
                            break
                        counts[idx] += len(data)
                    else:
                        s.sendall(send_blk)
                        counts[idx] += len(send_blk)
                    if per_bps is not None:
                        target_t = t0 + counts[idx] / per_bps
                        rem = min(deadline, target_t) - time.monotonic()
                        if rem > 0:
                            time.sleep(rem)
                except TimeoutError:
                    continue
                except OSError:
                    break
        finally:
            s.close()

    threads = [threading.Thread(target=worker, args=(i,), daemon=True) for i in range(streams)]
    for th in threads:
        th.start()
    for th in threads:
        th.join(timeout=duration_s + 3.0)

    elapsed = max(1e-3, time.monotonic() - t0)
    total = sum(counts)
    per_mbps = [c * 8.0 / (elapsed * 1_000_000.0) for c in counts]
    return LoadResult(
        streams=streams,
        duration_s=round(elapsed, 3),
        reverse=reverse,
        total_bytes=total,
        mbps=round(total * 8.0 / (elapsed * 1_000_000.0), 3),
        per_stream_mbps=[round(x, 3) for x in per_mbps],
    )


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="harp_qos.loadgen")
    sub = ap.add_subparsers(dest="cmd", required=True)
    srv = sub.add_parser("server")
    srv.add_argument("--bind", default="0.0.0.0")
    srv.add_argument("--port", type=int, default=5201)

    cli = sub.add_parser("client")
    cli.add_argument("--host", required=True)
    cli.add_argument("--port", type=int, default=5201)
    cli.add_argument("--streams", type=int, default=4)
    cli.add_argument("--duration", type=float, default=10.0)
    cli.add_argument("--reverse", action="store_true")
    cli.add_argument("--fwmark", type=int)
    cli.add_argument("--max-mbps", type=float)

    args = ap.parse_args(argv)
    if args.cmd == "server":
        with TcpLoadServer(args.bind, args.port):
            try:
                while True:
                    time.sleep(1.0)
            except KeyboardInterrupt:
                return 0
    res = run_tcp_load(
        host=args.host,
        port=args.port,
        streams=args.streams,
        duration_s=args.duration,
        reverse=args.reverse,
        fwmark=args.fwmark,
        max_mbps=args.max_mbps,
    )
    print(json.dumps(asdict(res)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
