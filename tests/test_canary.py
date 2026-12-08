"""Loopback UDP tests for call-shaped echo canary (docs/07, SWARM_PLAN T-D)."""
from __future__ import annotations

import json
from pathlib import Path

from harp_qos.canary import (
    CanaryConfig,
    CanaryEchoServer,
    run_canary,
    summarize_samples,
)


def test_canary_call_shaped_loopback_v4(tmp_path: Path):
    out_jsonl = tmp_path / "canary.jsonl"
    with CanaryEchoServer(("127.0.0.1", 0)) as srv:
        host, port = srv.address
        cfg = CanaryConfig(
            target_host=host,
            target_port=port,
            duration_s=0.5,
            audio_pps=50.0,
            audio_bytes=160,
            video_fps=30.0,
            video_frame_bytes=2500,  # splits into 2x 1250B packets per 30fps frame
            chunk_bytes=1250,
            timeout_s=0.3,
        )
        res = run_canary(cfg, output_jsonl=out_jsonl)

    assert res.tx_packets >= 40  # ~25 audio + ~30 video chunks in 0.5 s
    assert res.rx_packets >= int(0.8 * res.tx_packets)
    assert res.loss_fraction <= 0.2
    assert res.rtt_p50_ms >= 0.0 and res.rtt_p99_ms >= res.rtt_p50_ms
    assert res.jitter_p95_ms >= 0.0
    lines = [json.loads(line) for line in out_jsonl.read_text().splitlines()]
    assert len(lines) == res.tx_packets
    kinds = {row["kind"] for row in lines}
    assert kinds == {"audio", "video"}


def test_canary_loss_burst_and_jitter_math():
    # Pure summary calculation check on explicit sample tuples: (seq, kind, rtt_ms | None)
    samples = [
        (1, "audio", 20.0),
        (2, "audio", None),
        (3, "audio", None),
        (4, "audio", 26.0),
        (5, "audio", 22.0),
    ]
    s = summarize_samples(samples)
    assert s.tx_packets == 5 and s.rx_packets == 3
    assert s.loss_fraction == 0.4
    assert s.max_loss_burst == 2
    assert s.jitter_p95_ms >= 0.0
