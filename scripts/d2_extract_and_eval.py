#!/usr/bin/env python3
"""Extract sanitized D2 features from captured session dirs, delete raw PCAPs/sockets, and evaluate B0 vs B1 (and ML gate validity)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from harp_qos.d2_pipeline import (
    evaluate_d2_dataset,
    extract_and_purge_session,
    make_default_salt,
)


def _format_report_md(eval_res: dict[str, Any], summaries: list[dict[str, Any]], label: str) -> str:
    lines = [
        "# HARP-QoS D2 Classifier Evaluation Report",
        "",
        f"- Provenance label: `{label}`",
        f"- Total sanitized flows: `{eval_res['total_sanitized_flows']}`",
        f"- Flows per class: `{json.dumps(eval_res['flows_per_class'])}`",
        f"- Single sessions: `{eval_res['single_sessions']}` | Mixed sessions: `{eval_res['mixed_sessions']}`",
        f"- Ambiguous flows discarded: `{eval_res['ambiguous_flows_discarded']}`",
        f"- Unseen app sessions: `{eval_res['unseen_sessions']}` | Unseen flows: `{eval_res['unseen_flows']}` | B1 UNKNOWN rate on unseen: `{eval_res['unseen_b1_unknown_rate']}`",
        f"- Capture days (`UTC`): `{eval_res['capture_days']}` (2-day holdout satisfied: `{eval_res['two_day_holdout_satisfied']}`)",
        f"- Target >=150 flows/class met: `{eval_res['target_150_per_class_met']}`",
        f"- **ML generalization gate (`ml_gate_valid`)**: `{eval_res['ml_gate_valid']}`",
    ]
    if eval_res["ml_gate_block_reasons"]:
        lines.append("- **Why ML evaluation is not yet valid:**")
        for r in eval_res["ml_gate_block_reasons"]:
            lines.append(f"  - {r}")

    lines.extend([
        "",
        "## B0 (Port Baseline) vs B1 (Metadata-Only Rules)",
        "",
        "| Window | Model | n | Coverage | INTERACTIVE_REALTIME Precision | Macro-F1 | Median Time-to-Decision (s) |",
        "|---|---|---|---|---|---|---|",
    ])
    for name, b0_m, b1_m, ttd in [
        ("Full flow", eval_res["b0_full"], eval_res["b1_full"], "-"),
        *(
            (
                k,
                v["b0"],
                v["b1"],
                v["median_time_to_decision_s"],
            )
            for k, v in eval_res["by_packet_prefix"].items()
        ),
    ]:
        lines.append(f"| {name} | B0 (port) | {b0_m['n']} | {b0_m['coverage']} | {b0_m['interactive_precision']} | {b0_m['macro_f1']} | {ttd} |")
        lines.append(f"| {name} | B1 (metadata) | {b1_m['n']} | {b1_m['coverage']} | {b1_m['interactive_precision']} | {b1_m['macro_f1']} | {ttd} |")

    lines.extend(["", "## Per-Session Extraction & Raw-File Purge Log", ""])
    if not summaries:
        lines.append("- No D2 sessions captured yet (`total_sanitized_flows = 0`).")
    else:
        for s in summaries:
            lines.append(
                f"- `{s['session_hash'][:12]}...` (`{s['session_kind']}`, day `{s['capture_day']}`): "
                f"pkts={s['packets_parsed']}, flows={s['flows_extracted']}, discarded={s['ambiguous_flows_discarded']}, purged={s['purged_raw_files']}"
            )
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser(description="Extract sanitized D2 features, purge raw captures, and evaluate B0 vs B1.")
    ap.add_argument("--sessions-dir", default=".tmp_d2_sessions")
    ap.add_argument("--out-jsonl", default="results/summary/d2_features_sanitized.jsonl")
    ap.add_argument("--out-json", default="results/summary/d2_evaluation.json")
    ap.add_argument("--out-md", default="results/summary/d2_evaluation_report.md")
    ap.add_argument("--keep-raw", action="store_true", help="Do not delete raw PCAP/sockets after verification (NOT recommended)")
    args = ap.parse_args()

    sroot = Path(args.sessions_dir)
    out_jsonl = Path(args.out_jsonl)
    salt = make_default_salt()

    summaries: list[dict[str, Any]] = []
    session_dirs = sorted(p for p in sroot.iterdir() if p.is_dir() and (p / "session_meta.json").is_file()) if sroot.is_dir() else []

    if session_dirs and out_jsonl.exists():
        # Fresh rebuild per run from any unextracted sessions in sessions_dir
        out_jsonl.unlink()

    for sdir in session_dirs:
        has_pcap = (sdir / "packets.pcapng").is_file() or (sdir / "packets.pcap").is_file()
        if not has_pcap:
            continue
        summaries.append(extract_and_purge_session(sdir, out_jsonl, salt=salt, delete_raw=not args.keep_raw))

    eval_res = evaluate_d2_dataset(out_jsonl, session_summaries=summaries)
    eval_res["provenance_label"] = "REAL_CAPTURED_LOCAL_HOST (D2 sanitized metadata only)" if eval_res["total_sanitized_flows"] > 0 else "NO_D2_DATA_COLLECTED"

    Path(args.out_json).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out_json).write_text(json.dumps(eval_res, indent=2) + "\n", encoding="utf-8")
    Path(args.out_md).write_text(_format_report_md(eval_res, summaries, eval_res["provenance_label"]), encoding="utf-8")

    print(json.dumps(eval_res, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
