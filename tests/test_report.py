"""Unit tests for static HTML dashboard & report generator (docs/10, SWARM_PLAN T-C)."""
from __future__ import annotations

import json
from pathlib import Path

from harp_qos.report import build_report_data, render_html


def test_report_empty_results_shows_pending_never_fabricates(tmp_path: Path):
    results_dir = tmp_path / "results"
    (results_dir / "raw").mkdir(parents=True)
    (results_dir / "summary").mkdir(parents=True)

    data = build_report_data(results_dir)
    assert data.run_count == 0
    assert all(h["status"] == "PENDING" for h in data.hypotheses)

    html_out = tmp_path / "dashboard.html"
    render_html(data, html_out)
    text = html_out.read_text(encoding="utf-8")
    assert "PENDING" in text
    assert "NO MEASURED DATA ON DISK" in text
    # All 6 metric families + 4 operational panels present
    for panel in (
        "Latency",
        "Jitter",
        "Loss",
        "Throughput",
        "Queue Depth",
        "Fairness",
        "Control State",
        "Policy / Intent",
        "Safety",
        "Cost",
    ):
        assert panel in text


def test_report_reads_synthetic_fixture_files_only(tmp_path: Path):
    results_dir = tmp_path / "results"
    run_dir = results_dir / "raw" / "synthetic_s1x_A3_seed1"
    summary_dir = results_dir / "summary"
    run_dir.mkdir(parents=True)
    summary_dir.mkdir(parents=True)

    (run_dir / "emulation_card.txt").write_text("label: SYNTHETIC\nDL_MBIT=25 UL_MBIT=10\n")
    (run_dir / "summary.json").write_text(
        json.dumps({
            "label": "SYNTHETIC",
            "scenario": "S1x",
            "arm": "A3",
            "seed": 1,
            "latency": {"added_p50_ms": 2.1, "added_p95_ms": 5.4, "added_p99_ms": 8.2},
            "jitter": {"p95_ms": 1.2, "p99_ms": 2.4},
            "loss": {"probe_loss_frac": 0.0, "max_burst": 0, "tin_drops": 0, "ecn_marks": 1},
            "throughput": {"dl_mbps": 21.5, "ul_mbps": 8.9, "shaper_dl_mbps": 23.75},
            "queue_depth": {"voice_pk_delay_ms": 1.8, "bulk_backlog_bytes": 12400},
            "fairness": {"satisfaction_jain": 0.97, "min_host": 0.91, "bulk_share": 0.18},
            "control_state": {"state": "STEADY", "changes_per_min": 1},
            "policy_intent": {"active_lease": "interactive_realtime", "unknown_frac": 0.02},
            "safety": {"verdict": "ACCEPT", "reverts": 0, "watchdog": "NORMAL"},
            "cost": {"cpu_delta_pct": 0.7, "tc_update_ms": 1.9},
        })
    )

    data = build_report_data(results_dir)
    assert data.run_count == 1
    assert data.runs[0]["label"] == "SYNTHETIC"
    html_out = tmp_path / "dashboard.html"
    render_html(data, html_out)
    text = html_out.read_text(encoding="utf-8")
    assert "SYNTHETIC" in text
    assert "8.2" in text
    assert "0.97" in text
