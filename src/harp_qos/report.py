"""Static HTML dashboard & report generator (docs/10_DASHBOARD_REPORT.md, SWARM_PLAN T-C).

Contracts:
- Reads ONLY files present under `results_dir` (`raw/` and `summary/`).
- Never fabricates, extrapolates, or displays data not read from disk.
- Every table and panel displays its provenance label
  (EMULATED / PHYSICAL DEVICE, EMULATED ISP / SYNTHETIC / PENDING).
"""
from __future__ import annotations

import argparse
import base64
import html
import json
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from string import Template
from typing import Any

from .report_extractors import aggregate_ten_panels, build_extras

_DEFAULT_TEMPLATE = Path(__file__).resolve().parents[2] / "templates" / "dashboard.html"
_ASSETS_DIR = _DEFAULT_TEMPLATE.parent / "assets"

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
    extras: dict[str, Any] = field(default_factory=dict)


def _badge_class(label: str) -> str:
    up = label.upper()
    for tag in ("PHYSICAL", "SYNTHETIC", "EMULATED", "REVERT", "ACCEPT", "PASS", "FAIL", "PARTIAL"):
        if tag in up:
            return tag
    return "PENDING"


def build_report_data(results_dir: str | Path) -> ReportData:
    """Load run summaries, hypotheses, cards, and raw traces strictly from `results_dir`."""
    root = Path(results_dir)
    raw_dir = root / "raw"
    summary_dir = root / "summary"

    runs: list[dict[str, Any]] = []
    cards: list[str] = []
    if raw_dir.is_dir():
        for run_path in sorted(p for p in raw_dir.iterdir() if p.is_dir()):
            card_file = run_path / "emulation_card.txt"
            if card_file.is_file():
                cards.append(
                    f"=== {run_path.name} ===\n{card_file.read_text(encoding='utf-8').strip()}"
                )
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

    labels = {
        "SYNTHETIC D1"
        if str(r.get("label", "")).startswith("SYNTHETIC (")
        else str(r.get("label", "EMULATED"))
        for r in runs
    }
    if not runs:
        primary_label = "PENDING (NO MEASURED DATA ON DISK)"
    elif len(labels) == 1:
        primary_label = next(iter(labels))
    else:
        primary_label = "MIXED (" + ", ".join(sorted(labels)) + ")"

    extras = build_extras(root, runs)
    return ReportData(
        generated_at=datetime.now(tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        run_count=len(runs),
        primary_label=primary_label,
        runs=runs,
        hypotheses=hyps,
        emulation_cards=cards,
        extras=extras,
    )


def _build_kpis_html(data: ReportData, extras: dict[str, Any]) -> str:
    """Render dynamic executive KPI cards strictly from on-disk data."""
    if not data.runs:
        return (
            "<div class='kpi'><div class='k-label'>Dataset Status</div>"
            "<div class='k-val k-muted'>PENDING</div>"
            "<div class='k-sub'>NO MEASURED DATA ON DISK</div></div>"
        )

    def _kpi_card(label: str, val: str, sub: str, tone: str = "accent", tag: str = "") -> str:
        tag_html = f"<span class='kpi-tag {tone}'>{html.escape(tag)}</span>" if tag else ""
        return (
            f"<div class='kpi'>"
            f"<div class='kpi-head'><span class='k-label'>{html.escape(label)}</span>"
            f"{tag_html}</div>"
            f"<div class='k-val tone-{tone}'>{html.escape(val)}</div>"
            f"<div class='k-sub'>{html.escape(sub)}</div>"
            f"</div>"
        )

    s2 = extras.get("s2") or {}
    sc_map = {row["arm"]: row for row in s2.get("scorecard", [])}
    forest = (extras.get("s1x_stats") or {}).get("forest") or []

    # 1. S2 step-down convergence
    a3b_sc = sc_map.get("A3b", {})
    a2_sc = sc_map.get("A2", {})
    if a3b_sc.get("down_stay2s_s") is not None:
        a2_dn = (
            f" vs A2 {a2_sc['down_stay2s_s']:.2f}s"
            if a2_sc.get("down_stay2s_s") is not None
            else ""
        )
        k1 = _kpi_card(
            "S2 Step-Down (stay 2s)",
            f"{a3b_sc['down_stay2s_s']:.2f} s",
            f"Target <= 3.0 s{a2_dn} (n={a3b_sc.get('n', 0)})",
            tone="good" if a3b_sc["down_stay2s_s"] <= 3.0 else "warn",
            tag=f"{s2.get('label', 'EMULATED')}",
        )
    else:
        k1 = _kpi_card("S2 Step-Down", "n/a", "NO MEASURED DATA ON DISK", tone="muted")

    # 2. S2 excess delay + goodput
    a3b_ex = a3b_sc.get("ex_int_ms_s")
    a2_ex = a2_sc.get("ex_int_ms_s")
    a3b_gp = a3b_sc.get("dl_mbps")
    a2_gp = a2_sc.get("dl_mbps")
    s2_f = next(
        (f for f in forest if "S2" in f["group"] and "A3b vs A2 (Excess" in f["contrast"]),
        None,
    )
    if a3b_ex and a2_ex:
        pct = float(s2_f["pct_change"]) if s2_f else (a3b_ex / a2_ex - 1.0) * 100.0
        gp_txt = f"{(a3b_gp / a2_gp * 100):.1f}% A2 goodput" if (a3b_gp and a2_gp) else ""
        hp_txt = f"Holm p={s2_f['holm_p']:.4f}" if s2_f else ""
        sub = " · ".join(x for x in (gp_txt, hp_txt) if x) or "vs cake-autorate v3.2.1"
        k2 = _kpi_card("S2 Excess Delay", f"{pct:+.1f}% vs A2", sub, tone="orange", tag="H1")
    else:
        k2 = _kpi_card("S2 Excess Delay", "n/a", "NO MEASURED DATA ON DISK", tone="muted")

    # 3. Do-No-Harm Guard & R2
    revs = sum(1 for r in data.runs if r.get("safety", {}).get("marks_revoked") is True)
    r2 = extras.get("r2_guard") or {}
    if r2.get("revert_time_s") is not None:
        sub = (
            f"R2 trace: {r2.get('pre_p95_ms', 'n/a')} -> {r2.get('post_p95_ms', 'n/a')} ms "
            f"@{r2['revert_time_s']:.2f}s"
        )
        k3 = _kpi_card("Do-No-Harm Revokes", f"{revs} runs", sub, tone="good", tag="A3b Guard")
    elif revs > 0:
        k3 = _kpi_card("Do-No-Harm Revokes", f"{revs} runs", "ct mark revocations", tone="good")
    else:
        k3 = _kpi_card("Do-No-Harm Revokes", "0", "No live revocation runs on disk", tone="muted")

    # 4. S3-lite Fairness
    s3 = extras.get("s3_fairness") or {}
    s3_arms = {r["arm"]: r for r in s3.get("per_arm", [])}
    s3_a3b = s3_arms.get("A3b")
    s3_a1s = s3_arms.get("A1s")
    if s3_a3b and s3_a3b.get("sat_jain_med") is not None:
        rescue = (
            f"vs A1s {s3_a1s['sat_jain_med']:.4f} | min_sat={s3_a3b.get('min_sat_med', 'n/a')}"
            if s3_a1s and s3_a1s.get("sat_jain_med") is not None
            else f"min_sat={s3_a3b.get('min_sat_med', 'n/a')}"
        )
        k4 = _kpi_card(
            "S3-Lite Sat-Jain (A3b)",
            f"{s3_a3b['sat_jain_med']:.4f}",
            f"{rescue} (n={s3_a3b.get('n', 0)})",
            tone="good" if s3_a3b["sat_jain_med"] >= 0.95 else "warn",
            tag="H3",
        )
    else:
        k4 = _kpi_card("S3-Lite Fairness", "n/a", "NO MEASURED DATA ON DISK", tone="muted")

    # 5. Watchdog & Fault / S6 / D2 gate
    fr = (extras.get("safety_s6") or {}).get("fault_results") or {}
    d2 = extras.get("d2") or {}
    if fr.get("s5_kill9_restore_s") is not None:
        d2_flows = d2.get("total_sanitized_flows", 0)
        d2_note = f"D2 flows={d2_flows}" if d2 else "D2 pending"
        k5 = _kpi_card(
            "S5 kill-9 Restore",
            f"{fr['s5_kill9_restore_s']:.3f} s",
            f"Limit <= 3.0s · F1-F4 {fr.get('f1_detected', 0)}/10 · {d2_note}",
            tone="good" if fr["s5_kill9_restore_s"] <= 3.0 else "bad",
            tag="H4",
        )
    else:
        k5 = _kpi_card(
            "Artifacts on Disk",
            f"{data.run_count}",
            f"Primary label: {data.primary_label}",
            tone="accent",
        )

    return "\n".join([k1, k2, k3, k4, k5])


def _load_asset_data_uris(assets_dir: Path = _ASSETS_DIR) -> dict[str, str]:
    """Load local WebP assets as data URIs so rendered HTML remains standalone."""
    names = {
        "asset_arch_hero": "arch_pipeline_hero.webp",
        "asset_icon_dataplane": "icon_dataplane_cake.webp",
        "asset_icon_capacity": "icon_capacity_probe.webp",
        "asset_icon_guard": "icon_guard_revert.webp",
        "asset_icon_intent": "icon_intent_classifier.webp",
        "asset_icon_watchdog": "icon_watchdog_safety.webp",
    }
    out: dict[str, str] = {}
    for key, fname in names.items():
        p = assets_dir / fname
        if p.is_file():
            b64 = base64.b64encode(p.read_bytes()).decode("ascii")
            out[key] = f"data:image/webp;base64,{b64}"
        else:
            out[key] = ""
    return out


def _fmt_num(val: Any, nd: int = 2) -> tuple[str, str]:
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        return f"{float(val):.{nd}f}", str(float(val))
    return "n/a", ""


def render_html(
    data: ReportData,
    out_path: str | Path,
    template_path: str | Path = _DEFAULT_TEMPLATE,
) -> Path:
    """Render static HTML dashboard to `out_path` from `ReportData`."""
    tpl = Template(Path(template_path).read_text(encoding="utf-8"))
    badge = _badge_class(data.primary_label)
    extras = data.extras or {}

    hyp_rows = "\n".join(
        f"<tr><td><strong>{html.escape(str(h['id']))}</strong></td>"
        f"<td><span class='badge {_badge_class(str(h['status']))}'>"
        f"{html.escape(str(h['status']))}</span></td>"
        f"<td>{html.escape(str(h['detail']))}</td></tr>"
        for h in data.hypotheses
    )

    kpis_html = _build_kpis_html(data, extras)

    panels = extras.get("ten_panels") or aggregate_ten_panels(data.runs, extras)
    panel_badge = (
        "MIXED (EMUL+D1)"
        if data.primary_label.startswith("MIXED (")
        else data.primary_label
    )
    panel_blocks: list[str] = []
    for p in panels:
        metrics = p.get("metrics") or []
        if not metrics:
            body = "<p class='empty-state'><em>NO MEASURED DATA ON DISK</em></p>"
        else:
            rows_kv = "".join(
                f"<dt>{html.escape(str(m['k']))}</dt><dd>{html.escape(str(m['v']))}</dd>"
                for m in metrics
            )
            n_val = int(p.get("n", 0))
            body = (
                f"<div class='panel-meta'>Records on disk: <strong>{n_val}</strong></div>"
                f"<dl class='kv-list'>{rows_kv}</dl>"
            )
        panel_blocks.append(
            f"<div class='panel-card' data-panel='{html.escape(str(p['key']))}'>"
            f"<div class='panel-top'><h3>{html.escape(str(p['title']))}</h3>"
            f"<span class='badge {badge}' title='{html.escape(data.primary_label)}'>"
            f"{html.escape(panel_badge)}</span></div>"
            f"<p>{html.escape(str(p['desc']))}</p>{body}</div>"
        )

    if data.runs:
        rows_list: list[str] = []
        for r in reversed(data.runs):
            arm = str(r.get("arm", r.get("variant", "")))
            scen = str(r.get("scenario", ""))
            lbl = str(r.get("label", "EMULATED"))
            p99_s, p99_k = _fmt_num(
                r.get("latency", {}).get("added_p99_ms")
                or r.get("added_p99_ms")
                or r.get("gamer", {}).get("added_p99_ms")
                or r.get("p95_ms"),
                2,
            )
            dl_s, dl_k = _fmt_num(
                r.get("throughput", {}).get("dl_mbps")
                or r.get("bulk_dl_mbps")
                or r.get("v6_dl_mbps"),
                2,
            )
            jit_s, jit_k = _fmt_num(r.get("jitter", {}).get("p95_ms"), 2)
            loss_raw = r.get("loss", {}).get("probe_loss_frac")
            if isinstance(loss_raw, (int, float)):
                pct_val = float(loss_raw) * 100.0
                loss_s, loss_k = f"{pct_val:.3f}%", str(pct_val)
            else:
                lp = r.get("loss", {}).get("loss_pct", r.get("loss_pct"))
                if isinstance(lp, (int, float)):
                    loss_s, loss_k = f"{float(lp):.3f}%", str(float(lp))
                else:
                    loss_s, loss_k = "n/a", ""
            jain_raw = r.get("fairness", {}).get("satisfaction_jain", r.get("satisfaction_jain"))
            jain_s, jain_k = _fmt_num(jain_raw, 4)
            rev_flag = r.get("safety", {}).get("marks_revoked") or r.get("marks_revoked")
            verdict = str(r.get("safety", {}).get("verdict", "REVERT" if rev_flag else "ACCEPT"))
            seed_val = str(r.get("seed", ""))
            run_id_esc = html.escape(str(r.get("run_id", "")))
            v_badge = _badge_class(verdict)
            rows_list.append(
                "<tr>"
                f"<td title='{run_id_esc}'><code>{run_id_esc}</code></td>"
                f"<td><span class='badge {_badge_class(lbl)}'>{html.escape(lbl)}</span></td>"
                f"<td>{html.escape(scen)}</td>"
                f"<td><span class='arm-pill arm-{html.escape(arm)}'>{html.escape(arm)}</span></td>"
                f"<td data-sort='{html.escape(seed_val)}'>{html.escape(seed_val)}</td>"
                f"<td class='num' data-sort='{html.escape(p99_k)}'>{html.escape(p99_s)}</td>"
                f"<td class='num' data-sort='{html.escape(dl_k)}'>{html.escape(dl_s)}</td>"
                f"<td class='num' data-sort='{html.escape(jit_k)}'>{html.escape(jit_s)}</td>"
                f"<td class='num' data-sort='{html.escape(loss_k)}'>{html.escape(loss_s)}</td>"
                f"<td class='num' data-sort='{html.escape(jain_k)}'>{html.escape(jain_s)}</td>"
                f"<td><span class='badge {v_badge}'>{html.escape(verdict)}</span></td>"
                "</tr>"
            )
        runs_rows = "\n".join(rows_list)
    else:
        runs_rows = "<tr><td colspan='11'><em>NO MEASURED DATA ON DISK</em></td></tr>"

    payload = {
        "run_count": data.run_count,
        "primary_label": data.primary_label,
        "primary_badge": badge,
        "s2": extras.get("s2") or {},
        "s2b": extras.get("s2b") or {},
        "r1_backlog": extras.get("r1_backlog") or {},
        "r2_guard": extras.get("r2_guard") or {},
        "s1x_stats": extras.get("s1x_stats") or {},
        "s3_fairness": extras.get("s3_fairness") or {},
        "s4_lease": extras.get("s4_lease") or {},
        "safety_s6": extras.get("safety_s6") or {},
        "r11": extras.get("r11") or [],
        "cpu_cost": extras.get("cpu_cost") or [],
        "d1": extras.get("d1"),
        "d2": extras.get("d2"),
    }
    payload_json = json.dumps(payload, separators=(",", ":")).replace("</", "<\\/")

    cards_text = (
        "\n\n".join(data.emulation_cards) if data.emulation_cards else "NO MEASURED DATA ON DISK"
    )
    assets = _load_asset_data_uris()
    rendered = tpl.safe_substitute(
        generated_at=html.escape(data.generated_at),
        run_count=str(data.run_count),
        primary_badge=badge,
        primary_label=html.escape(data.primary_label),
        kpis_html=kpis_html,
        hypotheses_rows=hyp_rows,
        panels_html="\n".join(panel_blocks),
        runs_rows=runs_rows,
        emulation_cards=html.escape(cards_text),
        payload_json=payload_json,
        **assets,
    )
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(rendered, encoding="utf-8")
    return out


def main(argv: list[str] | None = None) -> int:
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
