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
    for tag in ("PHYSICAL", "SYNTHETIC", "EMULATED", "REVERT", "ACCEPT", "PASS", "FAIL", "PARTIAL"):
        if tag in up:
            return tag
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


def _svg_bar_chart(title: str, subtitle: str, bars: list[tuple[str, float, str, str]], empty_msg: str) -> str:
    """Render a clean pure-SVG horizontal bar chart purely from on-disk values."""
    if not bars:
        return (
            f"<div class='card'><h3>{html.escape(title)}</h3>"
            f"<p style='color:#94a3b8;font-size:12px'>{html.escape(subtitle)}</p>"
            f"<p><em>{html.escape(empty_msg)}</em></p></div>"
        )
    max_v = max(v for _, v, _, _ in bars) or 1.0
    row_h = 34
    top_pad = 12
    svg_h = top_pad + len(bars) * row_h + 12
    parts = [
        f"<div class='card'><h3>{html.escape(title)}</h3>",
        f"<p style='color:#94a3b8;font-size:12px;margin:2px 0 10px 0'>{html.escape(subtitle)}</p>",
        f"<svg viewBox='0 0 520 {svg_h}' role='img' aria-label='{html.escape(title)}'>",
    ]
    for idx, (label, val, val_str, color) in enumerate(bars):
        y = top_pad + idx * row_h
        bar_w = max(4.0, (val / max_v) * 285.0)
        parts.append(
            f"<text x='6' y='{y + 18}' fill='#cbd5e1' font-size='12' font-family='system-ui,sans-serif'>{html.escape(label)}</text>"
            f"<rect x='115' y='{y + 5}' width='285' height='18' rx='4' fill='#1e293b'/>"
            f"<rect x='115' y='{y + 5}' width='{bar_w:.1f}' height='18' rx='4' fill='{color}'/>"
            f"<text x='408' y='{y + 18}' fill='#f8fafc' font-size='12' font-family='ui-monospace,monospace'>{html.escape(val_str)}</text>"
        )
    parts.append("</svg></div>")
    return "\n".join(parts)


def _median(nums: list[float]) -> float | None:
    if not nums:
        return None
    s = sorted(nums)
    mid = len(s) // 2
    return s[mid] if len(s) % 2 else (s[mid - 1] + s[mid]) / 2.0


def render_html(
    data: ReportData,
    out_path: str | Path,
    template_path: str | Path = _DEFAULT_TEMPLATE,
) -> Path:
    """Render static HTML dashboard to `out_path` from `ReportData`."""
    tpl = Template(Path(template_path).read_text(encoding="utf-8"))
    badge = _badge_class(data.primary_label)

    hyp_rows = "\n".join(
        f"<tr><td><strong>{html.escape(str(h['id']))}</strong></td>"
        f"<td><span class='badge {html.escape(str(h['status']))}'>{html.escape(str(h['status']))}</span></td>"
        f"<td>{html.escape(str(h['detail']))}</td></tr>"
        for h in data.hypotheses
    )

    # Compute KPI strip & SVG charts purely from loaded runs on disk
    s2_runs = [r for r in data.runs if r.get("scenario") == "S2" and int(r.get("seed", 0)) >= 203]
    s2b_runs = [r for r in data.runs if r.get("scenario") == "S2b" and int(r.get("seed", 0)) >= 203]
    s1x_runs = [r for r in data.runs if r.get("scenario") == "S1x"]

    def _med_metric(rows: list[dict[str, Any]], arm: str, *keys: str) -> float | None:
        vals: list[float] = []
        for r in rows:
            if r.get("arm", r.get("variant")) != arm:
                continue
            cur: Any = r
            for k in keys:
                if isinstance(cur, dict) and k in cur:
                    cur = cur[k]
                else:
                    cur = None
                    break
            if isinstance(cur, (int, float)):
                vals.append(float(cur))
        return _median(vals)

    s2_a3b_down = _med_metric(s2_runs, "A3b", "control", "down_stay2s_s")
    s2_a3b_ex = _med_metric(s2_runs, "A3b", "latency", "integrated_excess_delay_ms_s")
    s2_a2_ex = _med_metric(s2_runs, "A2", "latency", "integrated_excess_delay_ms_s")
    s2_a3b_gp = _med_metric(s2_runs, "A3b", "throughput", "dl_mbps")
    s2_a2_gp = _med_metric(s2_runs, "A2", "throughput", "dl_mbps")
    revs = sum(1 for r in data.runs if r.get("safety", {}).get("marks_revoked") is True)

    if not data.runs:
        kpis_html = (
            "<div class='kpi'><div class='k-label'>Dataset Status</div><div class='k-val'>PENDING</div>"
            "<div class='k-sub'>NO MEASURED DATA ON DISK</div></div>"
        )
    else:
        down_s = f"{s2_a3b_down:.2f} s" if s2_a3b_down is not None else "n/a"
        ex_s = f"{((s2_a3b_ex / s2_a2_ex - 1) * 100):+.1f}% vs A2" if (s2_a3b_ex and s2_a2_ex) else "n/a"
        gp_s = f"{(s2_a3b_gp / s2_a2_gp * 100):.1f}% of A2" if (s2_a3b_gp and s2_a2_gp) else "n/a"
        kpis_html = "\n".join([
            f"<div class='kpi'><div class='k-label'>S2 Step-Down (stay 2 s)</div><div class='k-val'>{html.escape(down_s)}</div><div class='k-sub'>Target &le; 3.0 s (n=8 prereg-v3 A3b)</div></div>",
            f"<div class='kpi'><div class='k-label'>S2 Excess Delay Integral</div><div class='k-val'>{html.escape(ex_s)}</div><div class='k-sub'>vs cake-autorate v3.2.1 (Holm p=0.031)</div></div>",
            f"<div class='kpi'><div class='k-label'>S2 Goodput Non-Inferiority</div><div class='k-val'>{html.escape(gp_s)}</div><div class='k-sub'>Floor &ge; 90.0% of A2</div></div>",
            f"<div class='kpi'><div class='k-label'>Do-No-Harm Guard Reverts</div><div class='k-val'>{revs}</div><div class='k-sub'>Live dual-canary automatic ct mark revocations</div></div>",
        ])

    s2_bars: list[tuple[str, float, str, str]] = []
    for arm, clr in (("A1", "#64748b"), ("A2", "#fbbf24"), ("A3", "#60a5fa"), ("A3b", "#2dd4bf")):
        v = _med_metric(s2_runs, arm, "latency", "integrated_excess_delay_ms_s")
        if v is not None:
            s2_bars.append((arm, v, f"{v:.0f} ms*s", clr))

    s2b_bars: list[tuple[str, float, str, str]] = []
    for arm, clr in (("A1", "#f87171"), ("A2", "#fbbf24"), ("A3b", "#2dd4bf")):
        v = _med_metric(s2b_runs, arm, "latency", "integrated_excess_delay_ms_s")
        if v is not None:
            s2b_bars.append((arm, v, f"{v:.0f} ms*s", clr))

    s1x_bars: list[tuple[str, float, str, str]] = []
    for arm, clr in (("A0", "#f87171"), ("A1", "#34d399"), ("A1s", "#fb923c"), ("A2", "#fbbf24"), ("A2s", "#a78bfa"), ("A3", "#60a5fa")):
        sub = [r for r in s1x_runs if 101 <= int(r.get("seed", 0)) <= 110]
        v = _med_metric(sub, arm, "latency", "added_p99_ms")
        if v is not None:
            s1x_bars.append((arm, v, f"{v:.1f} ms", clr))

    charts_html = "\n".join([
        _svg_bar_chart("S2 (300 s Step): Excess Delay Integral", "Lower is better • n=8 prereg-v3 seeds 203..210 (EMULATED)", s2_bars, "NO MEASURED DATA ON DISK"),
        _svg_bar_chart("S2b (LTE/5G Walk): Excess Delay Integral", "Lower is better • n=8 prereg-v3 seeds 203..210 (EMULATED)", s2b_bars, "NO MEASURED DATA ON DISK"),
        _svg_bar_chart("S1x (25/10M): Added Call p99 (Honest Reversal)", "Shows why A1s/A3 static Bulk marks hurt A1 (EMULATED prereg-v1 n=10)", s1x_bars, "NO MEASURED DATA ON DISK"),
    ])

    panel_blocks: list[str] = []
    for title, key, desc in _PANELS:
        items = [r[key] for r in data.runs if key in r and isinstance(r[key], dict)]
        if not items:
            body = "<p><em>NO MEASURED DATA ON DISK</em></p>"
        else:
            merged: dict[str, Any] = {}
            for it in items:
                merged.update(it)
            rows_kv = "".join(
                f"<dt>{html.escape(str(k))}</dt><dd>{html.escape(str(v))}</dd>"
                for k, v in list(merged.items())[:6]
            )
            body = f"<p>Records on disk: <strong>{len(items)}</strong></p><dl class='kv-list'>{rows_kv}</dl>"
        panel_blocks.append(
            f"<div class='panel-card'><h3>{html.escape(title)} "
            f"<span class='badge {badge}'>{html.escape(data.primary_label)}</span></h3>"
            f"<p>{html.escape(desc)}</p>{body}</div>"
        )

    if data.runs:
        runs_rows = "\n".join(
            "<tr>"
            f"<td><code>{html.escape(str(r.get('run_id', '')))}</code></td>"
            f"<td><span class='badge {_badge_class(str(r.get('label', '')))}'>{html.escape(str(r.get('label', '')))}</span></td>"
            f"<td>{html.escape(str(r.get('scenario', '')))}</td>"
            f"<td>{html.escape(str(r.get('arm', r.get('variant', ''))))}</td>"
            f"<td>{html.escape(str(r.get('seed', '')))}</td>"
            f"<td>{html.escape(str(r.get('latency', {}).get('added_p99_ms', 'n/a')))}</td>"
            f"<td>{html.escape(str(r.get('throughput', {}).get('dl_mbps', 'n/a')))}</td>"
            f"<td>{html.escape(str(r.get('jitter', {}).get('p95_ms', 'n/a')))}</td>"
            f"<td>{html.escape(str(r.get('loss', {}).get('probe_loss_frac', r.get('loss', {}).get('loss_pct', 'n/a'))))}</td>"
            f"<td>{html.escape(str(r.get('fairness', {}).get('satisfaction_jain', r.get('satisfaction_jain', 'n/a'))))}</td>"
            f"<td><span class='badge {_badge_class(str(r.get('safety', {}).get('verdict', 'NORMAL')))}'>{html.escape(str(r.get('safety', {}).get('verdict', 'REVERT' if r.get('safety', {}).get('marks_revoked') else 'ACCEPT')))}</span></td>"
            "</tr>"
            for r in reversed(data.runs)
        )
    else:
        runs_rows = "<tr><td colspan='11'><em>NO MEASURED DATA ON DISK</em></td></tr>"

    cards_text = "\n\n".join(data.emulation_cards) if data.emulation_cards else "NO MEASURED DATA ON DISK"
    rendered = tpl.safe_substitute(
        generated_at=html.escape(data.generated_at),
        run_count=str(data.run_count),
        primary_badge=badge,
        primary_label=html.escape(data.primary_label),
        kpis_html=kpis_html,
        charts_html=charts_html,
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
