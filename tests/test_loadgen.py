"""Loopback TCP multi-stream loadgen tests."""
from __future__ import annotations

from harp_qos.loadgen import TcpLoadServer, run_tcp_load


def test_tcp_loadgen_reverse_and_upload_loopback():
    with TcpLoadServer("127.0.0.1", 0) as srv:
        host, port = srv.address
        dl = run_tcp_load(host, port, streams=2, duration_s=0.3, reverse=True)
        ul = run_tcp_load(host, port, streams=2, duration_s=0.3, reverse=False)
    assert dl.total_bytes > 0 and dl.mbps > 0
    assert ul.total_bytes > 0 and ul.mbps > 0
    assert len(dl.per_stream_mbps) == 2


def test_tcp_loadgen_rate_cap_loopback():
    with TcpLoadServer("127.0.0.1", 0) as srv:
        host, port = srv.address
        capped = run_tcp_load(host, port, streams=1, duration_s=0.4, reverse=True, max_mbps=4.0)
    assert 0.5 < capped.mbps <= 6.5
