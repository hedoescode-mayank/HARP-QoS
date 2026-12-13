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
    # Empty experiments must still stay NO MEASURED DATA ON DISK (no leaked real-run claims)
    assert "Holm p=0.031" not in text
    assert "1.796" not in text


def test_extractors_and_ten_panels_from_disk_only(tmp_path: Path):
    results_dir = tmp_path / "results"
    raw = results_dir / "raw"
    summary_dir = results_dir / "summary"
    raw.mkdir(parents=True)
    summary_dir.mkdir(parents=True)

    # 1. Synthetic S2 run with controller_trace + canary_h1 + trace_schedule
    s2_dir = raw / "s2_A3b_seed203_test"
    s2_dir.mkdir()
    (s2_dir / "summary.json").write_text(
        json.dumps({
            "label": "SYNTHETIC",
            "scenario": "S2",
            "arm": "A3b",
            "seed": 203,
            "duration_s": 10,
            "latency": {
                "base_p50_ms": 20.0,
                "added_p50_ms": 4.0,
                "added_p95_ms": 18.0,
                "added_p99_ms": 25.0,
                "integrated_excess_delay_ms_s": 120.0,
            },
            "throughput": {"dl_mbps": 58.0, "utilisation": 0.87},
            "loss": {"loss_pct": 0.02, "max_burst": 1},
            "control": {
                "down_enter_s": 0.8,
                "down_stay2s_s": 0.8,
                "up_to_90pct_r_star_s": 6.0,
                "overshoot_s": 2.0,
                "undershoot_lost_goodput_mbit_s": 10.0,
            },
            "safety": {"marks_revoked": True, "revert_time_s": 4.2, "verdict": "REVERT"},
        }),
        encoding="utf-8",
    )
    (s2_dir / "trace_schedule.jsonl").write_text(
        '{"t": 0.0, "dl_mbit": 100.0, "ul_mbit": 20.0}\n'
        '{"t": 4.0, "dl_mbit": 20.0, "ul_mbit": 10.0}\n',
        encoding="utf-8",
    )
    (s2_dir / "controller_trace.jsonl").write_text(
        json.dumps({
            "t": 0.5,
            "rtt_ms": 24.0,
            "dl_load_mbps": 90.0,
            "dl_goodput_mbps": 90.0,
            "dl_rate_mbps": 95.0,
            "dl_state": "STEADY",
            "marks_revoked": False,
            "guard_verdict": "ACCEPT",
        })
        + "\n"
        + json.dumps({
            "t": 4.5,
            "rtt_ms": 31.0,
            "dl_load_mbps": 19.0,
            "dl_goodput_mbps": 18.5,
            "dl_rate_mbps": 19.0,
            "dl_state": "ADAPT",
            "marks_revoked": True,
            "guard_verdict": "REVERT",
        })
        + "\n",
        encoding="utf-8",
    )
    (s2_dir / "canary_h1.jsonl").write_text(
        '{"seq": 0, "kind": "audio", "tx_s": 100.0, "rtt_ms": 23.0}\n'
        '{"seq": 1, "kind": "audio", "tx_s": 104.5, "rtt_ms": 32.0}\n',
        encoding="utf-8",
    )

    # 2. Synthetic R2 Do-No-Harm Guard run
    r2_dir = raw / "s1x_A3b_seed1_test"
    r2_dir.mkdir()
    (r2_dir / "summary.json").write_text(
        json.dumps({
            "label": "SYNTHETIC",
            "scenario": "S1x",
            "arm": "A3b",
            "seed": 1,
            "latency": {
                "base_p50_ms": 20.0,
                "added_p50_ms": 3.0,
                "added_p95_ms": 24.0,
                "added_p99_ms": 48.0,
                "pre_revert_added_p95_ms": 72.0,
                "post_revert_added_p95_ms": 22.0,
            },
            "throughput": {"dl_mbps": 18.9, "shaper_dl_mbps": 23.75},
            "safety": {
                "verdict": "REVERT",
                "marks_revoked": True,
                "revert_time_s": 4.105,
                "guard_reason": "test ceiling",
            },
        }),
        encoding="utf-8",
    )
    (r2_dir / "controller_trace.jsonl").write_text(
        json.dumps({
            "t": 0.2,
            "rtt_ms": 25.0,
            "dl_goodput_mbps": 19.0,
            "dl_rate_mbps": 23.75,
            "marks_revoked": False,
            "guard_verdict": "PENDING",
        })
        + "\n"
        + json.dumps({
            "t": 4.105,
            "rtt_ms": 24.0,
            "dl_goodput_mbps": 18.8,
            "dl_rate_mbps": 23.75,
            "marks_revoked": True,
            "guard_verdict": "REVERT",
        })
        + "\n",
        encoding="utf-8",
    )
    (r2_dir / "in_class.live.jsonl").write_text(
        '{"seq": 0, "tx_s": 10.0, "rtt_ms": 92.0}\n'
        '{"seq": 1, "tx_s": 14.5, "rtt_ms": 42.0}\n',
        encoding="utf-8",
    )
    (r2_dir / "be_shadow.live.jsonl").write_text(
        '{"seq": 0, "tx_s": 10.0, "rtt_ms": 44.0}\n'
        '{"seq": 1, "tx_s": 14.5, "rtt_ms": 43.0}\n',
        encoding="utf-8",
    )

    # 3. Synthetic S3-lite run
    s3_dir = raw / "r7_s3lite_A3b_seed301_test"
    s3_dir.mkdir()
    (s3_dir / "summary.json").write_text(
        json.dumps({
            "label": "SYNTHETIC",
            "scenario": "S3-lite",
            "variant": "A3b",
            "seed": 301,
            "demands_mbps": [3.0, 6.0, 12.0, 25.0],
            "goodputs_mbps": [3.0, 5.9, 7.1, 6.4],
            "max_min_fair_mbps": [3.0, 6.0, 7.375, 7.375],
            "satisfaction_jain": 0.995,
            "min_satisfaction": 0.868,
            "gamer": {"added_p95_ms": 50.0, "added_p99_ms": 82.0, "loss_pct": 0.0},
        }),
        encoding="utf-8",
    )

    # 4. Synthetic S5 fault results
    s5_dir = raw / "p6_1_s5_f1_f4_test"
    s5_dir.mkdir()
    (s5_dir / "fault_results.json").write_text(
        json.dumps({
            "s5_kill9_restore_s": 1.65,
            "malformed_tc_rolled_back": True,
            "f1_detected": 10,
            "f2_detected": 10,
            "f3_inconclusive": 10,
            "f4_freeze": 10,
            "total_seeds": 10,
        }),
        encoding="utf-8",
    )

    data = build_report_data(results_dir)
    assert data.run_count == 3
    assert data.extras["s2"]["seeds"] == [203]
    assert data.extras["r2_guard"]["revert_time_s"] == 4.105
    assert data.extras["s3_fairness"]["runs_count"] == 1
    assert data.extras["safety_s6"]["fault_results"]["s5_kill9_restore_s"] == 1.65

    html_out = tmp_path / "dashboard.html"
    render_html(data, html_out)
    text = html_out.read_text(encoding="utf-8")
    assert "4.105" in text
    assert "0.995" in text
    assert "1.65" in text
    assert "NO MEASURED DATA ON DISK" in text  # e.g. for missing R1/R11/D1/CPU panels
    assert 'id="sec-architecture"' in text
    assert "Stage 1" in text and "Stage 7" in text
    assert "data:image/webp;base64," in text
