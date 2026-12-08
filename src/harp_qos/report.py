"""Static HTML dashboard & report generator (docs/10_DASHBOARD_REPORT.md, SWARM_PLAN T-C).

Contracts:
- Reads ONLY files present under `results_dir` (`raw/` and `summary/`).
- Never fabricates, extrapolates, or displays data not read from disk.
- Every table and panel displays its provenance label (EMULATED / PHYSICAL DEVICE, EMULATED ISP / SYNTHETIC / PENDING).
"""
from __future__ import annotations

import argparse
import html
import json
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from string import Template
from typing import Any

_DEFAULT_TEMPLATE = Path(__file__).resolve().parents[2] / "templates" / "dashboard.html"

_PANELS = (
    ("Latency", "latency", "Baseline/loaded/added RTT p50/p95/p99 per class"),
    ("Jitter", "jitter", "Consecutive-RTT difference p95/p99 per class"),
    ("Loss", "loss", "Probe/canary loss, max burst, CAKE per-tin drops and ECN marks"),
    ("Throughput", "throughput", "Per-direction/device/class goodput vs shaper rate"),
    ("Queue Depth", "queue_depth", "CAKE per-tin backlog bytes and pk/av/sp delay"),
    ("Fairness", "fairness", "Satisfaction-Jain, min/max host satisfaction, bulk share during lease"),
    ("Control State", "control_state", "CALIBRATING/STEADY/ADAPT/DEGRADED/RECOVERY, changes/min"),
    ("Policy / Intent", "policy_intent", "Active lease, tin, threshold, classifier confidence, UNKNOWN rate"),
    ("Safety", "safety", "Verifier verdict, revert count, watchdog state, B_safe"),
    ("Cost", "cost", "Controller/CAKE CPU delta, memory, tc update duration"),
)

_DEFAULT_HYPOTHESES = (
    ("H1", "PENDING", "Awaiting measured S2 runs vs cake-autorate v3.2.1"),
    ("H2", "PENDING", "Awaiting measured S1x/S4 paired runs (A3 vs A2s)"),
    ("H3", "PENDING", "Awaiting measured S3/S4 fairness + 5% bulk floor runs"),
    ("H4", "PENDING", "Awaiting measured S5/S6 watchdog + F1-F4 fault runs"),
    ("H5", "PENDING", "Optional ML gate; deterministic B1 ships unless H5 passes"),
)


@dataclass
class ReportData:
    generated_at: str
    run_count: int
    primary_label: str
    runs: list[dict[str, Any]]
    hypotheses: list[dict[str, str]]
    emulation_cards: list[str]


def _badge_class(label: str) -> str:
    up = label.upper()
    if "PHYSICAL" in up:
        return "PHYSICAL"
    if "SYNTHETIC" in up:
        return "SYNTHETIC"
    if "EMULATED" in up:
        return "EMULATED"
    return "PENDING"


def build_report_data(results_dir: str | Path) -> ReportData:
    """Load run summaries, hypothesis summaries, and emulation cards strictly from `results_dir`."""
    root = Path(results_dir)
    raw_dir = root / "raw"
    summary_dir = root / "summary"

    runs: list[dict[str, Any]] = []
    cards: list[str] = []
    if raw_dir.is_dir():
        for run_path in sorted(p for p in raw_dir.iterdir() if p.is_dir()):
            card_file = run_path / "emulation_card.txt"
            if card_file.is_file():
                cards.append(f"=== {run_path.name} ===\n{card_file.read_text(encoding='utf-8').strip()}")
            sum_file = run_path / "summary.json"
            if sum_file.is_file():
                rec = json.loads(sum_file.read_text(encoding="utf-8"))
                rec.setdefault("run_id", run_path.name)
                rec.setdefault("label", "EMULATED")
                runs.append(rec)

    hyp_file = summary_dir / "hypotheses.json"
    if hyp_file.is_file():
        hyps = json.loads(hyp_file.read_text(encoding="utf-8"))
    else:
        hyps = [{"id": hid, "status": st, "detail": det} for hid, st, det in _DEFAULT_HYPOTHESES]

    labels = {str(r.get("label", "EMULATED")) for r in runs}
    if not runs:
        primary_label = "PENDING (NO MEASURED DATA ON DISK)"
    elif len(labels) == 1:
        primary_label = next(iter(labels))
    else:
        primary_label = "MIXED (" + ", ".join(sorted(labels)) + ")"

    return ReportData(
        generated_at=datetime.now(tz=timezone.utc).isoformat(),
        run_count=len(runs),
        primary_label=primary_label,
        runs=runs,
        hypotheses=hyps,
        emulation_cards=cards,
    )


def render_html(
    data: ReportData,
    out_path: str | Path,
    template_path: str | Path = _DEFAULT_TEMPLATE,
) -> Path:
    """Render static HTML dashboard to `out_path` from `ReportData`."""
    tpl = Template(Path(template_path).read_text(encoding="utf-8"))
    badge = _badge_class(data.primary_label)

    hyp_rows = "\n".join(
        f"<tr><td>{html.escape(str(h['id']))}</td>"
        f"<td><span class='badge {html.escape(str(h['status']))}'>{html.escape(str(h['status']))}</span></td>"
        f"<td>{html.escape(str(h['detail']))}</td></tr>"
        for h in data.hypotheses
    )

    panel_blocks: list[str] = []
    for title, key, desc in _PANELS:
        items = [r[key] for r in data.runs if key in r]
        if not items:
            body = "<p><em>NO MEASURED DATA ON DISK</em></p>"
        else:
            latest = html.escape(json.dumps(items[-1], sort_keys=True))
            body = f"<p>Samples on disk: {len(items)}</p><pre>{latest}</pre>"
        panel_blocks.append(
            f"<div class='card'><h3>{html.escape(title)} "
            f"<span class='badge {badge}'>{html.escape(data.primary_label)}</span></h3>"
            f"<p>{html.escape(desc)}</p>{body}</div>"
        )

    if data.runs:
        runs_rows = "\n".join(
            "<tr>"
            f"<td>{html.escape(str(r.get('run_id', '')))}</td>"
            f"<td><span class='badge {_badge_class(str(r.get('label', '')))}'>{html.escape(str(r.get('label', '')))}</span></td>"
            f"<td>{html.escape(str(r.get('scenario', '')))}</td>"
            f"<td>{html.escape(str(r.get('arm', '')))}</td>"
            f"<td>{html.escape(str(r.get('seed', '')))}</td>"
            f"<td>{html.escape(str(r.get('latency', {}).get('added_p99_ms', 'n/a')))}</td>"
            f"<td>{html.escape(str(r.get('jitter', {}).get('p95_ms', 'n/a')))}</td>"
            f"<td>{html.escape(str(r.get('loss', {}).get('probe_loss_frac', 'n/a')))}</td>"
            f"<td>{html.escape(str(r.get('fairness', {}).get('satisfaction_jain', 'n/a')))}</td>"
            f"<td>{html.escape(str(r.get('safety', {}).get('verdict', 'n/a')))}</td>"
            "</tr>"
            for r in data.runs
        )
    else:
        runs_rows = "<tr><td colspan='10'><em>NO MEASURED DATA ON DISK</em></td></tr>"

    cards_text = "\n\n".join(data.emulation_cards) if data.emulation_cards else "NO MEASURED DATA ON DISK"
    rendered = tpl.safe_substitute(
        generated_at=html.escape(data.generated_at),
        run_count=str(data.run_count),
        primary_badge=badge,
        primary_label=html.escape(data.primary_label),
        hypotheses_rows=hyp_rows,
        panels_html="\n".join(panel_blocks),
        runs_rows=runs_rows,
        emulation_cards=html.escape(cards_text),
    )
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(rendered, encoding="utf-8")
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="harp_qos.report")
    ap.add_argument("--results-dir", default="results")
    ap.add_argument("--out", default="results/summary/dashboard.html")
    args = ap.parse_args(argv)
    data = build_report_data(args.results_dir)
    out = render_html(data, args.out)
    print(f"wrote {out} ({data.run_count} runs, label={data.primary_label})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
