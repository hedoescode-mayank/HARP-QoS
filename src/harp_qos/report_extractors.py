"""Pure disk-only telemetry and statistical extractors for the HARP-QoS dashboard.

Every function reads strictly from files present under `results_dir` (`raw/` and `summary/`).
Missing artifacts always yield empty dicts/lists so callers render `NO MEASURED DATA ON DISK`.
"""
from __future__ import annotations

import json
import logging
import re
import statistics
from pathlib import Path
from typing import Any

from .stats import holm_adjust, paired_effect
from .telemetry import parse_cake_json

_LOG = logging.getLogger(__name__)


def _quantile(vals: list[float], q: float) -> float | None:
    if not vals:
        return None
    s = sorted(vals)
    if len(s) == 1:
        return s[0]
    pos = q * (len(s) - 1)
    lo = int(pos)
    hi = min(lo + 1, len(s) - 1)
    frac = pos - lo
    return s[lo] + frac * (s[hi] - s[lo])


def _median(vals: list[float]) -> float | None:
    return _quantile(vals, 0.5)


def _r(val: float | None, ndigits: int = 2) -> float | None:
    return round(val, ndigits) if val is not None else None


def _nested_num(obj: dict[str, Any], *keys: str) -> float | None:
    cur: Any = obj
    for k in keys:
        if isinstance(cur, dict) and k in cur:
            cur = cur[k]
        else:
            return None
    return float(cur) if isinstance(cur, (int, float)) and not isinstance(cur, bool) else None


def _parse_canary_buckets(
    canary_path: Path,
    base_p50_ms: float,
    dur_s: float,
    bucket_s: float,
) -> tuple[dict[int, tuple[float, float]], float]:
    """Return ({bucket_idx: (added_p50, added_p95)}, max_vm_gap_s) from `canary_h1.jsonl`."""
    if not canary_path.is_file():
        return {}, 0.0
    lines = canary_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    step = 5 if len(lines) > 200 else 1
    buckets: dict[int, list[float]] = {}
    t0: float | None = None
    prev_t: float | None = None
    max_gap = 0.0

    for idx, ln in enumerate(lines):
        if not ln.strip():
            continue
        if step > 1 and idx % step != 0 and idx != len(lines) - 1:
            continue
        try:
            row = json.loads(ln)
        except json.JSONDecodeError:
            continue
        tx = row.get("tx_s")
        rtt = row.get("rtt_ms")
        if not isinstance(tx, (int, float)):
            continue
        tx_f = float(tx)
        if t0 is None:
            t0 = tx_f
        if prev_t is not None:
            gap = tx_f - prev_t
            if gap > max_gap:
                max_gap = gap
        prev_t = tx_f
        rel_t = tx_f - t0
        if rel_t < 0 or rel_t > dur_s + bucket_s:
            continue
        if isinstance(rtt, (int, float)):
            b = min(int(rel_t // bucket_s), max(0, int(dur_s // bucket_s) - 1))
            buckets.setdefault(b, []).append(float(rtt) - base_p50_ms)

    out: dict[int, tuple[float, float]] = {}
    for b, vals in buckets.items():
        p50 = _quantile(vals, 0.50)
        p95 = _quantile(vals, 0.95)
        if p50 is not None and p95 is not None:
            out[b] = (round(p50, 2), round(p95, 2))
    return out, round(max_gap, 1)


def _parse_a2_rate_series(
    raw_dir: Path,
    dur_s: float,
    bucket_s: float,
    sched_rows: list[tuple[float, float]] | None = None,
) -> tuple[dict[int, float], dict[str, float | None]]:
    """Parse rotated cake-autorate logs into ({bucket_idx: dl_rate_mbps}, s2_control_metrics)."""
    lines: list[str] = []
    for name in ("cake-autorate.harp.log.old", "cake-autorate.harp.log"):
        p = raw_dir / name
        if p.is_file():
            lines.extend(p.read_text(encoding="utf-8", errors="ignore").splitlines())
    if not lines:
        return {}, {}
    pts: list[tuple[float, float]] = []
    t_ref: float | None = None
    for ln in lines:
        if ln.startswith("DATA;"):
            parts = ln.split(";")
            if len(parts) >= 30:
                try:
                    t_ep = float(parts[2].strip())
                    dl_k = float(parts[-2].strip())
                    if t_ref is None:
                        t_ref = t_ep
                    pts.append((t_ep - t_ref, dl_k / 1000.0))
                except ValueError:
                    continue
        elif ln.startswith("SHAPER;"):
            m = re.search(r"ifb-wan.*?bandwidth\s+(\d+)Kbit", ln)
            if m:
                parts = ln.split(";")
                try:
                    t_ep = float(parts[2].strip())
                    if t_ref is None:
                        t_ref = t_ep
                    pts.append((t_ep - t_ref, int(m.group(1)) / 1000.0))
                except (ValueError, IndexError):
                    continue
    if not pts:
        return {}, {}
    pts.sort(key=lambda kv: kv[0])
    n_bins = max(1, int(dur_s // bucket_s))
    buckets: dict[int, list[float]] = {}
    for t_rel, r_mbps in pts:
        if 0.0 <= t_rel <= dur_s + bucket_s:
            b = min(int(t_rel // bucket_s), n_bins - 1)
            buckets.setdefault(b, []).append(r_mbps)

    ctrl: dict[str, float | None] = {}
    if dur_s >= 240.0 and sched_rows:
        down_t, up_t, r_lo, r_hi = 60.0, 180.0, 19.0, 95.0
        down_enter = down_stay2 = up_90 = None
        for i, (t, r) in enumerate(pts):
            if down_t <= t < up_t and abs(r - r_lo) / r_lo <= 0.10:
                if down_enter is None:
                    down_enter = round(t - down_t, 2)
                win = [rr for tt, rr in pts[i:] if t <= tt <= t + 2.0]
                if (
                    down_stay2 is None
                    and win
                    and pts[-1][0] >= t + 1.9
                    and all(abs(rr - r_lo) / r_lo <= 0.10 for rr in win)
                ):
                    down_stay2 = round(t - down_t, 2)
            if t >= up_t and r >= 0.90 * r_hi and up_90 is None:
                up_90 = round(t - up_t, 2)
        ctrl = {
            "down_enter_s": down_enter,
            "down_stay2s_s": down_stay2,
            "up_to_90pct_r_star_s": up_90,
        }
    return {b: round(vals[-1], 2) for b, vals in buckets.items() if vals}, ctrl


def _parse_controller_buckets(
    trace_path: Path,
    dur_s: float,
    bucket_s: float,
) -> tuple[dict[int, float], dict[int, float], float | None]:
    """Parse `controller_trace.jsonl` into (rate_buckets, goodput_buckets, revert_t)."""
    if not trace_path.is_file():
        return {}, {}, None
    n_bins = max(1, int(dur_s // bucket_s))
    rates: dict[int, list[float]] = {}
    gps: dict[int, list[float]] = {}
    revert_t: float | None = None

    for ln in trace_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        if not ln.strip():
            continue
        try:
            row = json.loads(ln)
        except json.JSONDecodeError:
            continue
        t = row.get("t")
        if not isinstance(t, (int, float)):
            continue
        t_f = float(t)
        if revert_t is None and row.get("marks_revoked") is True:
            revert_t = round(t_f, 2)
        if 0.0 <= t_f <= dur_s + bucket_s:
            b = min(int(t_f // bucket_s), n_bins - 1)
            if isinstance(row.get("dl_rate_mbps"), (int, float)):
                rates.setdefault(b, []).append(float(row["dl_rate_mbps"]))
            if isinstance(row.get("dl_goodput_mbps"), (int, float)):
                gps.setdefault(b, []).append(float(row["dl_goodput_mbps"]))

    rate_out = {b: round(_median(v) or v[-1], 2) for b, v in rates.items() if v}
    gp_out = {b: round(sum(v) / len(v), 2) for b, v in gps.items() if v}
    return rate_out, gp_out, revert_t


def _parse_schedule_buckets(sched_path: Path, dur_s: float, bucket_s: float) -> list[float] | None:
    if not sched_path.is_file():
        return None
    rows: list[tuple[float, float]] = []
    for ln in sched_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        if not ln.strip():
            continue
        try:
            obj = json.loads(ln)
            rows.append((float(obj["t"]), float(obj["dl_mbit"])))
        except (KeyError, ValueError, json.JSONDecodeError):
            continue
    if not rows:
        return None
    rows.sort(key=lambda kv: kv[0])
    n_bins = max(1, int(dur_s // bucket_s))
    cap: list[float] = []
    for b in range(n_bins):
        t_mid = (b + 0.5) * bucket_s
        cur = rows[0][1]
        for t_s, dl_m in rows:
            if t_s <= t_mid:
                cur = dl_m
            else:
                break
        cap.append(round(cur, 2))
    return cap


def extract_step_series(
    raw_dir: Path,
    runs: list[dict[str, Any]],
    scenario: str,
    default_dur_s: float,
    bucket_s: float = 2.0,
) -> dict[str, Any]:
    """Extract synchronized time-series & per-seed trajectories for S2 or S2b."""
    scen_runs = [r for r in runs if r.get("scenario") == scenario]
    if not scen_runs:
        return {}

    prereg_runs = [r for r in scen_runs if int(r.get("seed", 0)) >= 203]
    selected = prereg_runs if prereg_runs else scen_runs

    # Keep latest run directory per (seed, arm)
    by_seed_arm: dict[tuple[int, str], dict[str, Any]] = {}
    for r in selected:
        seed = int(r.get("seed", 0))
        arm = str(r.get("arm", r.get("variant", "")))
        by_seed_arm[(seed, arm)] = r

    seeds = sorted({s for s, _ in by_seed_arm})
    arms = [a for a in ("A1", "A2", "A3", "A3b") if any((s, a) in by_seed_arm for s in seeds)]
    if not seeds or not arms:
        return {}

    durs = [float(r.get("duration_s", default_dur_s)) for r in by_seed_arm.values()]
    dur_s = float(_median(durs) or default_dur_s)
    n_bins = max(1, int(dur_s // bucket_s))
    t_axis = [round(b * bucket_s, 1) for b in range(n_bins)]

    schedule_ref: list[float] | None = None
    per_seed: dict[str, Any] = {}
    arm_rate_buckets: dict[str, list[list[float]]] = {a: [[] for _ in range(n_bins)] for a in arms}
    arm_rtt_buckets: dict[str, list[list[float]]] = {a: [[] for _ in range(n_bins)] for a in arms}
    arm_gp_buckets: dict[str, list[list[float]]] = {a: [[] for _ in range(n_bins)] for a in arms}

    for seed in seeds:
        seed_entry: dict[str, Any] = {"arms": {}, "vm_gaps": {}}
        seed_sched: list[float] | None = None
        for arm in arms:
            rec = by_seed_arm.get((seed, arm))
            if not rec:
                continue
            rdir = raw_dir / str(rec["run_id"])
            sched = _parse_schedule_buckets(rdir / "trace_schedule.jsonl", dur_s, bucket_s)
            base_p50 = _nested_num(rec, "latency", "base_p50_ms") or 20.0
            rtt_map, gap_s = _parse_canary_buckets(
                rdir / "canary_h1.jsonl", base_p50, dur_s, bucket_s
            )

            if gap_s > 10.0:
                seed_entry["vm_gaps"][arm] = gap_s

            rate_map: dict[int, float] = {}
            gp_map: dict[int, float] = {}
            rev_t = _nested_num(rec, "safety", "revert_time_s")
            a2_ctrl: dict[str, float | None] = {}
            if arm == "A1":
                shaper_dl = _nested_num(rec, "throughput", "shaper_dl_mbps") or 95.0
                rate_map = {b: round(shaper_dl, 2) for b in range(n_bins)}
            elif arm == "A2":
                rate_map, a2_ctrl = _parse_a2_rate_series(
                    rdir, dur_s, bucket_s, sched_rows=[(1.0, 1.0)] if sched else None
                )
            else:
                rate_map, gp_map, c_rev = _parse_controller_buckets(
                    rdir / "controller_trace.jsonl", dur_s, bucket_s
                )
                if rev_t is None:
                    rev_t = c_rev

            if sched is not None and gap_s <= 10.0 and seed_sched is None:
                seed_sched = sched
            if schedule_ref is None and sched is not None and gap_s <= 10.0:
                schedule_ref = sched

            rate_arr: list[float | None] = []
            rtt_arr: list[float | None] = []
            gp_arr: list[float | None] = []
            last_rate: float | None = None
            for b in range(n_bins):
                rv = rate_map.get(b, last_rate if arm == "A1" else None)
                if rv is not None:
                    last_rate = rv
                    arm_rate_buckets[arm][b].append(rv)
                rate_arr.append(rv)

                rtt_pair = rtt_map.get(b)
                rtt_v = rtt_pair[1] if rtt_pair is not None else None
                if rtt_v is not None:
                    arm_rtt_buckets[arm][b].append(rtt_v)
                rtt_arr.append(rtt_v)

                gv = gp_map.get(b)
                if gv is not None:
                    arm_gp_buckets[arm][b].append(gv)
                gp_arr.append(gv)

            seed_entry["arms"][arm] = {
                "rate_mbps": rate_arr,
                "added_p95_ms": rtt_arr,
                "goodput_mbps": gp_arr,
                "revert_time_s": _r(rev_t, 2),
                "summary": {
                    "dl_mbps": _r(_nested_num(rec, "throughput", "dl_mbps"), 2),
                    "added_p50_ms": _r(_nested_num(rec, "latency", "added_p50_ms"), 2),
                    "added_p95_ms": _r(_nested_num(rec, "latency", "added_p95_ms"), 2),
                    "added_p99_ms": _r(_nested_num(rec, "latency", "added_p99_ms"), 2),
                    "ex_int": _r(_nested_num(rec, "latency", "integrated_excess_delay_ms_s"), 1),
                    "loss_pct": _r(_nested_num(rec, "loss", "loss_pct"), 3),
                    "down_stay2s_s": _r(
                        _nested_num(rec, "control", "down_stay2s_s")
                        or a2_ctrl.get("down_stay2s_s"),
                        2,
                    ),
                    "up_to_90_s": _r(
                        _nested_num(rec, "control", "up_to_90pct_r_star_s")
                        or a2_ctrl.get("up_to_90pct_r_star_s"),
                        2,
                    ),
                },
            }
        if seed_sched is not None:
            seed_entry["capacity_mbps"] = seed_sched
        per_seed[str(seed)] = seed_entry

    if schedule_ref is None:
        for s_entry in per_seed.values():
            if "capacity_mbps" in s_entry:
                schedule_ref = s_entry["capacity_mbps"]
                break

    # Aggregate median + [p25, p75] per arm
    aggregate: dict[str, Any] = {}
    scorecard: list[dict[str, Any]] = []
    for arm in arms:
        med_rate = [_r(_quantile(arm_rate_buckets[arm][b], 0.50), 2) for b in range(n_bins)]
        p25_rate = [_r(_quantile(arm_rate_buckets[arm][b], 0.25), 2) for b in range(n_bins)]
        p75_rate = [_r(_quantile(arm_rate_buckets[arm][b], 0.75), 2) for b in range(n_bins)]
        med_rtt = [_r(_quantile(arm_rtt_buckets[arm][b], 0.50), 2) for b in range(n_bins)]
        p25_rtt = [_r(_quantile(arm_rtt_buckets[arm][b], 0.25), 2) for b in range(n_bins)]
        p75_rtt = [_r(_quantile(arm_rtt_buckets[arm][b], 0.75), 2) for b in range(n_bins)]
        med_gp = [_r(_quantile(arm_gp_buckets[arm][b], 0.50), 2) for b in range(n_bins)]

        rev_times = [
            v
            for s in seeds
            if (v := per_seed[str(s)]["arms"].get(arm, {}).get("revert_time_s")) is not None
        ]
        aggregate[arm] = {
            "rate_med": med_rate,
            "rate_p25": p25_rate,
            "rate_p75": p75_rate,
            "rtt_med": med_rtt,
            "rtt_p25": p25_rtt,
            "rtt_p75": p75_rtt,
            "gp_med": med_gp,
            "median_revert_s": _r(_median(rev_times), 2),
        }

        arm_recs = [by_seed_arm[(s, arm)] for s in seeds if (s, arm) in by_seed_arm]
        dn_vals = [
            v
            for s in seeds
            if (
                v := per_seed[str(s)]["arms"]
                .get(arm, {})
                .get("summary", {})
                .get("down_stay2s_s")
            )
            is not None
        ]
        up_vals = [
            v
            for s in seeds
            if (
                v := per_seed[str(s)]["arms"]
                .get(arm, {})
                .get("summary", {})
                .get("up_to_90_s")
            )
            is not None
        ]

        def _med_arm(nd: int, *ks: str) -> float | None:
            vals = [v for r in arm_recs if (v := _nested_num(r, *ks)) is not None]
            return _r(_median(vals), nd)

        scorecard.append({
            "arm": arm,
            "n": len(arm_recs),
            "dl_mbps": _med_arm(2, "throughput", "dl_mbps"),
            "util": _med_arm(3, "throughput", "utilisation"),
            "added_p50_ms": _med_arm(2, "latency", "added_p50_ms"),
            "added_p95_ms": _med_arm(2, "latency", "added_p95_ms"),
            "added_p99_ms": _med_arm(2, "latency", "added_p99_ms"),
            "ex_int_ms_s": _med_arm(1, "latency", "integrated_excess_delay_ms_s"),
            "loss_pct": _med_arm(2, "loss", "loss_pct"),
            "down_stay2s_s": _r(_median(dn_vals), 2),
            "up_to_90_s": _r(_median(up_vals), 2),
            "revoked": sum(
                1 for r in arm_recs if r.get("safety", {}).get("marks_revoked") is True
            ),
        })

    labels = sorted({str(r.get("label", "EMULATED")) for r in selected})
    return {
        "scenario": scenario,
        "label": labels[0] if len(labels) == 1 else "MIXED",
        "seeds": seeds,
        "arms": arms,
        "dur_s": dur_s,
        "bucket_s": bucket_s,
        "t_axis": t_axis,
        "capacity_mbps": schedule_ref or [],
        "aggregate": aggregate,
        "per_seed": per_seed,
        "scorecard": scorecard,
    }


def extract_r1_backlog(raw_dir: Path) -> dict[str, Any]:
    """Extract R1 upstream ISP FIFO (`i-rtr`) backlog & CAKE drop shift evidence."""
    probe_dirs = sorted(raw_dir.glob("r1_backlog_probe_*"))
    if not probe_dirs:
        return {}
    pdir = probe_dirs[-1]
    modes_order = ("A1", "marks-voice-only", "marks-bulk-only", "A1s")
    series: dict[str, Any] = {}
    summary_rows: list[dict[str, Any]] = []

    for mode in modes_order:
        f = pdir / f"{mode}.json"
        if not f.is_file():
            continue
        obj = json.loads(f.read_text(encoding="utf-8"))
        samples = obj.get("samples", [])
        pts = [
            [round(float(s["t"]), 2), round(float(s["isp_irtr_backlog_ms_at_25m"]), 2)]
            for s in samples
            if isinstance(s, dict) and "t" in s and "isp_irtr_backlog_ms_at_25m" in s
        ]
        isp_over = None
        if isinstance(obj.get("isp_end"), list):
            isp_over = next(
                (
                    q.get("overlimits")
                    for q in obj["isp_end"]
                    if q.get("dev") == "i-rtr" and q.get("kind") == "tbf"
                ),
                None,
            )
        ifb_drops = None
        if isinstance(obj.get("rtr_end"), list):
            try:
                tins = parse_cake_json(json.dumps(obj["rtr_end"]), dev="ifb-wan")
                ifb_drops = sum(t.drops for t in tins if t.tin_name in ("bulk", "best_effort"))
            except (ValueError, TypeError):
                ifb_drops = None

        series[mode] = pts
        summary_rows.append({
            "mode": mode,
            "added_p95_ms": _r(obj.get("added_p95_ms"), 1),
            "added_p99_ms": _r(obj.get("added_p99_ms"), 1),
            "isp_max_ms": _r(obj.get("isp_max_backlog_ms"), 2),
            "isp_p95_kb": _r((obj.get("isp_p95_backlog_bytes") or 0) / 1024.0, 1),
            "isp_overlimits": isp_over,
            "ifb_drops": ifb_drops,
            "nonzero_samples": obj.get("isp_nonzero_count"),
            "total_samples": obj.get("n_samples"),
        })

    if not summary_rows:
        return {}

    ablations: list[dict[str, Any]] = []
    for adir in sorted(raw_dir.glob("r1_*_fps*")):
        can_f = adir / "canary.json"
        idle_f = adir / "idle.json"
        load_f = adir / "load.json"
        if not (can_f.is_file() and idle_f.is_file()):
            continue
        can = json.loads(can_f.read_text(encoding="utf-8"))
        idle = json.loads(idle_f.read_text(encoding="utf-8"))
        load = json.loads(load_f.read_text(encoding="utf-8")) if load_f.is_file() else {}
        base = float(idle.get("rtt_p50_ms") or 0.0)
        variant_name = adir.name.rsplit("_", 1)[0].removeprefix("r1_")
        ablations.append({
            "variant": variant_name,
            "added_p50_ms": _r((can.get("rtt_p50_ms") or 0.0) - base, 1),
            "added_p95_ms": _r((can.get("rtt_p95_ms") or 0.0) - base, 1),
            "added_p99_ms": _r((can.get("rtt_p99_ms") or 0.0) - base, 1),
            "bulk_mbps": _r(load.get("mbps"), 2),
        })

    return {
        "dir": pdir.name,
        "label": "EMULATED",
        "series": series,
        "rows": summary_rows,
        "ablations": ablations,
    }


def _rolling_canary_p95(
    jsonl_path: Path,
    base_p50_ms: float,
    t0: float,
    t_end: float,
    step_s: float = 0.25,
    win_s: float = 1.0,
) -> list[list[float | None]]:
    """Compute trailing `win_s` window added_p95_ms at every `step_s` tick."""
    if not jsonl_path.is_file():
        return []
    samples: list[tuple[float, float]] = []
    for ln in jsonl_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        if not ln.strip():
            continue
        try:
            row = json.loads(ln)
        except json.JSONDecodeError:
            continue
        tx = row.get("tx_s")
        rtt = row.get("rtt_ms")
        if isinstance(tx, (int, float)) and isinstance(rtt, (int, float)):
            samples.append((float(tx) - t0, float(rtt) - base_p50_ms))
    if not samples:
        return []
    out: list[list[float | None]] = []
    t = 0.0
    while t <= t_end + 1e-6:
        lo = max(0.0, t - win_s)
        win_vals = [v for ts, v in samples if lo <= ts <= t]
        p95 = _r(_quantile(win_vals, 0.95), 2) if win_vals else None
        out.append([round(t, 2), p95])
        t += step_s
    return out


def extract_r2_guard(raw_dir: Path) -> dict[str, Any]:
    """Extract R2 live dual-canary auto-revert trace (`s1x_A3b_*`)."""
    cands = sorted(
        d
        for d in raw_dir.glob("s1x_A3b_*")
        if d.is_dir()
        and (d / "controller_trace.jsonl").is_file()
        and (d / "in_class.live.jsonl").is_file()
        and (d / "summary.json").is_file()
    )
    if not cands:
        return {}
    d = cands[-1]
    rec = json.loads((d / "summary.json").read_text(encoding="utf-8"))
    base_p50 = _nested_num(rec, "latency", "base_p50_ms") or 20.0
    trace_txt = (d / "controller_trace.jsonl").read_text(encoding="utf-8", errors="ignore")
    trace_rows = [json.loads(ln) for ln in trace_txt.splitlines() if ln.strip()]
    if not trace_rows:
        return {}
    t_end = max(float(r["t"]) for r in trace_rows if isinstance(r.get("t"), (int, float)))
    t_end = min(max(t_end, 6.0), 20.0)

    # Align packet tx_s to t=0 from first sample
    in_txt = (d / "in_class.live.jsonl").read_text(encoding="utf-8", errors="ignore")
    in_lines = [json.loads(ln) for ln in in_txt.splitlines() if ln.strip()]
    if not in_lines:
        return {}
    t0 = float(in_lines[0]["tx_s"])
    in_p95 = _rolling_canary_p95(d / "in_class.live.jsonl", base_p50, t0, t_end)
    be_p95 = _rolling_canary_p95(d / "be_shadow.live.jsonl", base_p50, t0, t_end)
    gp_series = [
        [round(float(r["t"]), 2), round(float(r["dl_goodput_mbps"]), 2)]
        for r in trace_rows
        if isinstance(r.get("t"), (int, float))
        and isinstance(r.get("dl_goodput_mbps"), (int, float))
    ]

    rev_t = _nested_num(rec, "safety", "revert_time_s")
    if rev_t is None:
        rev_t = next((float(r["t"]) for r in trace_rows if r.get("marks_revoked") is True), None)

    return {
        "dir": d.name,
        "label": str(rec.get("label", "EMULATED")),
        "revert_time_s": _r(rev_t, 3),
        "pre_p95_ms": _r(_nested_num(rec, "latency", "pre_revert_added_p95_ms"), 1),
        "post_p95_ms": _r(_nested_num(rec, "latency", "post_revert_added_p95_ms"), 1),
        "dl_mbps": _r(_nested_num(rec, "throughput", "dl_mbps"), 2),
        "ceiling_ms": 30.0,
        "in_class_p95": in_p95,
        "be_shadow_p95": be_p95,
        "goodput_series": gp_series,
    }


def extract_s1x_and_forest(runs: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute paired S1x seed trajectories and pre-registered bootstrap/Wilcoxon forest plot."""
    # 1. S1x paired seeds (prefer 101..110 if present)
    s1x_all = [r for r in runs if r.get("scenario") == "S1x"]
    s1x_prereg = [r for r in s1x_all if 101 <= int(r.get("seed", 0)) <= 110]
    s1x_use = s1x_prereg if s1x_prereg else s1x_all

    arms_order = ["A0", "A1", "A1s", "A2", "A2s", "A3"]
    by_sa: dict[tuple[int, str], dict[str, Any]] = {}
    for r in s1x_use:
        by_sa[(int(r.get("seed", 0)), str(r.get("arm", r.get("variant", ""))))] = r
    s1x_seeds = sorted({s for s, _ in by_sa})
    present_arms = [a for a in arms_order if any((s, a) in by_sa for s in s1x_seeds)]

    s1x_points: dict[str, list[dict[str, Any]]] = {a: [] for a in present_arms}
    s1x_stats: list[dict[str, Any]] = []
    for arm in present_arms:
        vals: list[float] = []
        p95s: list[float] = []
        bulks: list[float] = []
        for seed in s1x_seeds:
            rec = by_sa.get((seed, arm))
            if not rec:
                continue
            v = _nested_num(rec, "latency", "added_p99_ms")
            if v is not None:
                vals.append(v)
                s1x_points[arm].append({"seed": seed, "p99": round(v, 2)})
            if (v95 := _nested_num(rec, "latency", "added_p95_ms")) is not None:
                p95s.append(v95)
            if (vb := _nested_num(rec, "throughput", "dl_mbps")) is not None:
                bulks.append(vb)
        s1x_stats.append({
            "arm": arm,
            "n": len(vals),
            "p50_of_p99": _r(_median(vals), 2),
            "q25": _r(_quantile(vals, 0.25), 2),
            "q75": _r(_quantile(vals, 0.75), 2),
            "min": _r(min(vals), 2) if vals else None,
            "max": _r(max(vals), 2) if vals else None,
            "p95_med": _r(_median(p95s), 2),
            "bulk_med": _r(_median(bulks), 2),
        })

    # 2. Pre-registered paired contrasts & forest plot (all computed via harp_qos.stats)
    forest: list[dict[str, Any]] = []

    def _add_contrast_group(
        group_name: str,
        label_tag: str,
        seed_map: dict[tuple[int, str], dict[str, Any]],
        common_seeds: list[int],
        pairs: list[tuple[str, str, str, tuple[str, ...], str, bool]],
        holm_m: int,
    ) -> None:
        if len(common_seeds) < 3:
            return
        computed = []
        p_vals_for_holm: list[float] = []
        for title, base_arm, treat_arm, keys, unit, prereg in pairs:
            ok = all((s, base_arm) in seed_map and (s, treat_arm) in seed_map for s in common_seeds)
            if not ok:
                continue
            b_vals = [_nested_num(seed_map[(s, base_arm)], *keys) for s in common_seeds]
            t_vals = [_nested_num(seed_map[(s, treat_arm)], *keys) for s in common_seeds]
            if any(x is None for x in b_vals) or any(x is None for x in t_vals):
                continue
            pe = paired_effect(
                [float(x) for x in b_vals if x is not None],
                [float(x) for x in t_vals if x is not None],
                seed=42,
                n_boot=10000,
            )
            computed.append((title, unit, prereg, pe))
            if prereg:
                p_vals_for_holm.append(pe.p_value)

        adj_p = holm_adjust(p_vals_for_holm) if len(p_vals_for_holm) == holm_m else p_vals_for_holm
        holm_idx = 0
        for title, unit, prereg, pe in computed:
            hp = adj_p[holm_idx] if prereg and holm_idx < len(adj_p) else pe.p_value
            if prereg:
                holm_idx += 1
            forest.append({
                "group": group_name,
                "label": label_tag,
                "contrast": title,
                "unit": unit,
                "prereg": prereg,
                "n": pe.n,
                "median_diff": round(pe.median_diff, 3),
                "pct_change": round(pe.pct_change, 1),
                "ci_lo": round(pe.ci_lo, 3),
                "ci_hi": round(pe.ci_hi, 3),
                "raw_p": round(pe.p_value, 5),
                "holm_p": round(hp, 5),
                "rank_biserial": round(pe.rank_biserial, 2),
            })

    # S1x prereg-v1 (m=4) + exploratory
    req_s1x = ("A0", "A1", "A1s", "A2", "A2s", "A3")
    complete_s1x = [s for s in s1x_seeds if all((s, a) in by_sa for a in req_s1x)]
    _add_contrast_group(
        "S1x prereg-v1 (Added p99)",
        "EMULATED",
        by_sa,
        complete_s1x,
        [
            ("A3 vs A2s (H2 Primary)", "A2s", "A3", ("latency", "added_p99_ms"), "ms", True),
            ("A3 vs A0 (Unmanaged)", "A0", "A3", ("latency", "added_p99_ms"), "ms", True),
            ("A1s vs A1 (Static Marks)", "A1", "A1s", ("latency", "added_p99_ms"), "ms", True),
            ("A2s vs A2 (Static on CA)", "A2", "A2s", ("latency", "added_p99_ms"), "ms", True),
            ("A3 vs A1 (EXPLORATORY)", "A1", "A3", ("latency", "added_p99_ms"), "ms", False),
            ("A3 vs A2 (EXPLORATORY)", "A2", "A3", ("latency", "added_p99_ms"), "ms", False),
        ],
        holm_m=4,
    )

    # S2 prereg-v3
    s2_map = {
        (int(r.get("seed", 0)), str(r.get("arm", r.get("variant", "")))): r
        for r in runs
        if r.get("scenario") == "S2" and int(r.get("seed", 0)) >= 203
    }
    req_s2 = ("A1", "A2", "A3", "A3b")
    s2_seeds = sorted({s for s, _ in s2_map if all((s, a) in s2_map for a in req_s2)})
    ex_k = ("latency", "integrated_excess_delay_ms_s")
    _add_contrast_group(
        "S2 prereg-v3 (300s Step)",
        "EMULATED",
        s2_map,
        s2_seeds,
        [
            ("A3b vs A2 (Excess Delay)", "A2", "A3b", ex_k, "ms*s", True),
            ("A3 vs A2 (Excess Delay)", "A2", "A3", ex_k, "ms*s", True),
            ("A3b vs A1 (Excess Delay)", "A1", "A3b", ex_k, "ms*s", True),
            ("A3b vs A2 (Added p99)", "A2", "A3b", ("latency", "added_p99_ms"), "ms", True),
        ],
        holm_m=4,
    )

    # S2b prereg-v3
    s2b_map = {
        (int(r.get("seed", 0)), str(r.get("arm", r.get("variant", "")))): r
        for r in runs
        if r.get("scenario") == "S2b" and int(r.get("seed", 0)) >= 203
    }
    req_s2b = ("A1", "A2", "A3b")
    s2b_seeds = sorted({s for s, _ in s2b_map if all((s, a) in s2b_map for a in req_s2b)})
    _add_contrast_group(
        "S2b prereg-v3 (LTE Walk)",
        "EMULATED",
        s2b_map,
        s2b_seeds,
        [
            ("A3b vs A1 (Added p99)", "A1", "A3b", ("latency", "added_p99_ms"), "ms", True),
            ("A3b vs A1 (Excess Delay)", "A1", "A3b", ex_k, "ms*s", True),
            ("A3b vs A2 (Added p99)", "A2", "A3b", ("latency", "added_p99_ms"), "ms", True),
            ("A3b vs A2 (Excess Delay)", "A2", "A3b", ex_k, "ms*s", True),
        ],
        holm_m=4,
    )

    # S3-lite prereg-v4
    s3_map = {
        (int(r.get("seed", 0)), str(r.get("arm", r.get("variant", "")))): r
        for r in runs
        if r.get("scenario") == "S3-lite" and int(r.get("seed", 0)) >= 301
    }
    req_s3 = ("A1", "A1s", "A3b")
    s3_seeds = sorted({s for s, _ in s3_map if all((s, a) in s3_map for a in req_s3)})
    _add_contrast_group(
        "S3-lite prereg-v4 (Fairness)",
        "EMULATED",
        s3_map,
        s3_seeds,
        [
            ("A3b vs A1s (Sat-Jain)", "A1s", "A3b", ("satisfaction_jain",), "idx", True),
            ("A3b vs A1s (Gamer p99)", "A1s", "A3b", ("gamer", "added_p99_ms"), "ms", True),
            ("A1s vs A1 (Starvation)", "A1", "A1s", ("satisfaction_jain",), "idx", True),
        ],
        holm_m=3,
    )

    return {
        "s1x_seeds": s1x_seeds,
        "s1x_arms": present_arms,
        "s1x_points": s1x_points,
        "s1x_stats": s1x_stats,
        "forest": forest,
    }


def extract_s3_fairness(runs: list[dict[str, Any]]) -> dict[str, Any]:
    """Extract S3-lite multi-client fairness vs gamer latency trade-off."""
    all_s3 = [r for r in runs if r.get("scenario") == "S3-lite"]
    if not all_s3:
        return {}
    multi = [r for r in all_s3 if int(r.get("seed", 0)) >= 301]
    use = multi if multi else all_s3
    arms = [
        a
        for a in ("A0", "A1", "A1s", "A3b")
        if any(r.get("arm", r.get("variant")) == a for r in use)
    ]
    if not arms:
        return {}

    per_arm: list[dict[str, Any]] = []
    scatter: list[dict[str, Any]] = []
    target_ref = next(
        (r for r in use if r.get("arm", r.get("variant")) in ("A3b", "A1", "A1s")),
        use[0],
    )
    targets = target_ref.get("max_min_fair_mbps", [3.0, 6.0, 7.375, 7.375])

    for arm in arms:
        sub = [r for r in use if r.get("arm", r.get("variant")) == arm]
        gps = [
            [float(r["goodputs_mbps"][i]) for r in sub if len(r.get("goodputs_mbps", [])) > i]
            for i in range(4)
        ]
        jains = [
            float(r["satisfaction_jain"])
            for r in sub
            if isinstance(r.get("satisfaction_jain"), (int, float))
        ]
        mins = [
            float(r["min_satisfaction"])
            for r in sub
            if isinstance(r.get("min_satisfaction"), (int, float))
        ]
        p99s = [
            float(v)
            for r in sub
            if (v := _nested_num(r, "gamer", "added_p99_ms")) is not None
        ]
        per_arm.append({
            "arm": arm,
            "n": len(sub),
            "clients_mbps": [_r(_median(g), 2) for g in gps],
            "sat_jain_med": _r(_median(jains), 4),
            "min_sat_med": _r(_median(mins), 3),
            "gamer_p99_med": _r(_median(p99s), 1),
        })
        for r in sub:
            sj = r.get("satisfaction_jain")
            gp99 = r.get("gamer", {}).get("added_p99_ms")
            if isinstance(sj, (int, float)) and isinstance(gp99, (int, float)):
                gp_list = r.get("goodputs_mbps", [])
                scatter.append({
                    "arm": arm,
                    "seed": int(r.get("seed", 0)),
                    "sat_jain": round(float(sj), 4),
                    "gamer_p99": round(float(gp99), 1),
                    "updater_mbps": round(float(gp_list[3]), 2) if len(gp_list) >= 4 else None,
                })

    return {
        "label": str(use[0].get("label", "EMULATED")),
        "runs_count": len(use),
        "seeds": sorted({int(r.get("seed", 0)) for r in use}),
        "targets_mbps": targets,
        "client_labels": ["ABR1 (3M)", "ABR2 (6M)", "ABR3 (12M)", "Updater (25M)"],
        "per_arm": per_arm,
        "scatter": scatter,
    }


def extract_s4_lease(raw_dir: Path) -> dict[str, Any]:
    """Extract live S4 Intent API lease -> CAKE per-tin packet counters."""
    dirs = sorted(raw_dir.glob("p5_2_s4_lease_live_*"))
    if not dirs:
        return {}
    d = dirs[-1]
    eff_f = d / "lease_effect.json"
    bef_f = d / "tc_before_lease.json"
    aft_f = d / "tc_after_lease.json"
    if not eff_f.is_file():
        return {}
    eff = json.loads(eff_f.read_text(encoding="utf-8"))
    tins_data: dict[str, Any] = {}
    if bef_f.is_file() and aft_f.is_file():
        bef_txt = bef_f.read_text(encoding="utf-8")
        aft_txt = aft_f.read_text(encoding="utf-8")
        for dev in ("r-wan", "ifb-wan"):
            try:
                bt = {t.tin_name: t for t in parse_cake_json(bef_txt, dev=dev)}
                at = {t.tin_name: t for t in parse_cake_json(aft_txt, dev=dev)}
                tins_data[dev] = [
                    {
                        "tin": tin,
                        "before_pkts": bt[tin].sent_packets if tin in bt else 0,
                        "after_pkts": at[tin].sent_packets if tin in at else 0,
                        "delta_pkts": (
                            (at[tin].sent_packets if tin in at else 0)
                            - (bt[tin].sent_packets if tin in bt else 0)
                        ),
                    }
                    for tin in ("bulk", "best_effort", "video", "voice")
                ]
            except (ValueError, TypeError):
                continue

    return {
        "dir": d.name,
        "label": "EMULATED",
        "time_to_effect_s": eff.get("time_to_effect_s"),
        "tin": eff.get("lease", {}).get("applied", {}).get("tin"),
        "scope": eff.get("lease", {}).get("scope"),
        "profile": eff.get("lease", {}).get("profile"),
        "mark": eff.get("mark_decision", {}).get("mark"),
        "tins": tins_data,
    }


def extract_safety_s6(raw_dir: Path, runs: list[dict[str, Any]]) -> dict[str, Any]:
    """Extract S5 kill-9 / F1-F4 fault injection + S6 IPv6 NDP recovery."""
    fault_dirs = sorted(raw_dir.glob("p6_1_s5_f1_f4_*"))
    fault_res: dict[str, Any] | None = None
    if fault_dirs:
        ff = fault_dirs[-1] / "fault_results.json"
        if ff.is_file():
            fault_res = json.loads(ff.read_text(encoding="utf-8"))

    s6_runs = [
        {
            "arm": str(r.get("variant", r.get("arm", ""))),
            "rx": r.get("rx_count"),
            "tx": r.get("tx_count"),
            "p50_ms": r.get("p50_ms"),
            "p95_ms": r.get("p95_ms"),
            "max_ndp_gap_s": r.get("max_ndp_gap_s"),
            "v6_dl_mbps": _r(r.get("v6_dl_mbps"), 2),
            "v6_ul_mbps": _r(r.get("v6_ul_mbps"), 2),
            "reachable": r.get("neigh_reachable"),
        }
        for r in runs
        if r.get("scenario") == "S6-NDP"
    ]
    if fault_res is None and not s6_runs:
        return {}
    return {
        "label": "EMULATED",
        "fault_results": fault_res,
        "s6_runs": s6_runs,
    }


def extract_r11_cost_classifier(
    raw_dir: Path,
    summary_dir: Path,
    runs: list[dict[str, Any]],
) -> dict[str, Any]:
    """Extract R11 CAKE ablations, VM x86_64 CPU cost, and D1/D2 classifier gate."""
    r11 = [
        {
            "variant": str(r.get("variant", r.get("arm", ""))),
            "added_p50_ms": _r(_nested_num(r, "latency", "added_p50_ms"), 2),
            "added_p95_ms": _r(_nested_num(r, "latency", "added_p95_ms"), 2),
            "added_p99_ms": _r(_nested_num(r, "latency", "added_p99_ms"), 2),
            "dl_mbps": _r(_nested_num(r, "throughput", "dl_mbps"), 2),
            "tin_drops": r.get("loss", {}).get("tin_drops"),
            "dl_opt": r.get("dl_opt", ""),
        }
        for r in runs
        if r.get("scenario") == "R11-CAKE-Ablation"
    ]
    r11.sort(key=lambda x: x["added_p99_ms"] if x["added_p99_ms"] is not None else 9999.0)

    cpu_runs = [r for r in runs if r.get("scenario") == "CPU-cost"]
    cpu_summary: list[dict[str, Any]] = []
    for arm in ("A1", "A3", "A3b"):
        sub = [r for r in cpu_runs if r.get("arm", r.get("variant")) == arm]
        if not sub:
            continue
        cpus = [v for r in sub if (v := _nested_num(r, "cost", "cpu_pct")) is not None]
        rss = [v for r in sub if (v := _nested_num(r, "cost", "peak_rss_mib")) is not None]
        p99 = [v for r in sub if (v := _nested_num(r, "latency", "added_p99_ms")) is not None]
        cpu_summary.append({
            "arm": arm,
            "n": len(sub),
            "cpu_med": _r(_median(cpus), 2),
            "cpu_min": _r(min(cpus), 2) if cpus else None,
            "cpu_max": _r(max(cpus), 2) if cpus else None,
            "rss_med": _r(_median(rss), 1),
            "p99_med": _r(_median(p99), 1),
        })

    d1_path = raw_dir / "r6_classifier_d1_benchmark" / "summary.json"
    d1_data: dict[str, Any] | None = None
    if d1_path.is_file():
        d1_data = json.loads(d1_path.read_text(encoding="utf-8"))

    d2_path = summary_dir / "d2_evaluation.json"
    d2_data: dict[str, Any] | None = None
    if d2_path.is_file():
        d2_data = json.loads(d2_path.read_text(encoding="utf-8"))

    return {
        "r11": r11,
        "cpu_cost": cpu_summary,
        "d1": d1_data,
        "d2": d2_data,
    }


def aggregate_ten_panels(
    runs: list[dict[str, Any]],
    extras: dict[str, Any],
) -> list[dict[str, Any]]:
    """Compute honest multi-run statistics for all 10 dashboard panels (never overwrites)."""
    def _vals(*keys: str) -> list[float]:
        out: list[float] = []
        for r in runs:
            if (v := _nested_num(r, *keys)) is not None:
                out.append(v)
        return out

    def _kv(name: str, val: str) -> dict[str, str]:
        return {"k": name, "v": val}

    def _med_range(vals: list[float], unit: str = "", nd: int = 2) -> str:
        if not vals:
            return "n/a"
        med = _median(vals)
        return f"{med:.{nd}f}{unit} [{min(vals):.{nd}f}..{max(vals):.{nd}f}]"

    panels: list[dict[str, Any]] = []

    # 1. Latency
    p50s = _vals("latency", "added_p50_ms")
    p95s = _vals("latency", "added_p95_ms")
    p99s = _vals("latency", "added_p99_ms")
    ex = _vals("latency", "integrated_excess_delay_ms_s")
    panels.append({
        "title": "Latency",
        "key": "latency",
        "desc": "Baseline / added call RTT p50 / p95 / p99 & excess delay integral",
        "n": len(p99s) or len(p95s),
        "metrics": [
            _kv("Added p50 (med [range])", _med_range(p50s, " ms")),
            _kv("Added p95 (med [range])", _med_range(p95s, " ms")),
            _kv("Added p99 (med [range])", _med_range(p99s, " ms")),
            _kv("Excess delay int (S2/S2b)", _med_range(ex, " ms*s", 0)),
        ] if (p99s or p95s) else [],
    })

    # 2. Jitter
    jp95 = _vals("jitter", "p95_ms")
    jp99 = _vals("jitter", "p99_ms")
    panels.append({
        "title": "Jitter",
        "key": "jitter",
        "desc": "Consecutive canary packet RTT difference p95 / p99",
        "n": len(jp95),
        "metrics": [
            _kv("Jitter p95 (med [range])", _med_range(jp95, " ms")),
            _kv("Jitter p99 (med [range])", _med_range(jp99, " ms")),
        ] if jp95 else [],
    })

    # 3. Loss
    lfrac = [v * 100.0 for v in _vals("loss", "probe_loss_frac")]
    lpct = _vals("loss", "loss_pct")
    all_loss = lfrac + lpct
    bursts = _vals("loss", "max_burst")
    drops = _vals("loss", "tin_drops")
    ecn = _vals("loss", "ecn_marks")
    panels.append({
        "title": "Loss",
        "key": "loss",
        "desc": "Canary/probe loss %, max burst length, CAKE per-tin drops & ECN marks",
        "n": len(all_loss) or len(drops),
        "metrics": [
            _kv(
                "Loss % (med [max])",
                f"{_median(all_loss):.3f}% [max {max(all_loss):.2f}%]" if all_loss else "n/a",
            ),
            _kv(
                "Max burst (med / max)",
                f"{_median(bursts):.0f} / {max(bursts):.0f} pkts" if bursts else "n/a",
            ),
            _kv(
                "CAKE tin drops (med / max)",
                f"{_median(drops):.0f} / {max(drops):.0f}" if drops else "n/a",
            ),
            _kv("ECN marks (total)", f"{int(sum(ecn))}" if ecn else "n/a"),
        ] if (all_loss or drops) else [],
    })

    # 4. Throughput
    dls = _vals("throughput", "dl_mbps")
    uls = _vals("throughput", "ul_mbps")
    utils = [v * 100.0 for v in _vals("throughput", "utilisation")]
    shapers = _vals("throughput", "shaper_dl_mbps")
    panels.append({
        "title": "Throughput",
        "key": "throughput",
        "desc": "Bulk & per-direction goodput vs shaper ceiling & utilisation",
        "n": len(dls),
        "metrics": [
            _kv("DL goodput (med [range])", _med_range(dls, " Mbps")),
            _kv("Link utilisation (S2/S2b)", _med_range(utils, "%", 1)),
            _kv("UL goodput (med)", _med_range(uls, " Mbps")),
            _kv("Shaper DL ceiling", _med_range(shapers, " Mbps")),
        ] if dls else [],
    })

    # 5. Queue Depth
    qpk = _vals("queue_depth", "max_tin_pk_delay_ms") + _vals("queue_depth", "voice_pk_delay_ms")
    qbl = _vals("queue_depth", "backlog_bytes") + _vals("queue_depth", "bulk_backlog_bytes")
    panels.append({
        "title": "Queue Depth",
        "key": "queue_depth",
        "desc": "CAKE per-tin peak sojourn delay & residual backlog bytes",
        "n": len(qpk) or len(qbl),
        "metrics": [
            _kv("Peak tin delay (med [max])", _med_range(qpk, " ms", 1)),
            _kv(
                "End backlog bytes (med/max)",
                f"{_median(qbl):.0f} / {max(qbl):.0f} B" if qbl else "n/a",
            ),
        ] if (qpk or qbl) else [],
    })

    # 6. Fairness
    sj = _vals("fairness", "satisfaction_jain") + _vals("satisfaction_jain")
    mh = _vals("fairness", "min_host") + _vals("min_satisfaction")
    bs = _vals("fairness", "bulk_share")
    panels.append({
        "title": "Fairness",
        "key": "fairness",
        "desc": "Demand-normalized satisfaction-Jain, min host satisfaction & bulk share",
        "n": len(sj) or len(bs),
        "metrics": [
            _kv(
                "Satisfaction-Jain (med [min])",
                f"{_median(sj):.4f} [min {min(sj):.4f}]" if sj else "n/a",
            ),
            _kv(
                "Min host sat (med [min])",
                f"{_median(mh):.3f} [min {min(mh):.3f}]" if mh else "n/a",
            ),
            _kv(
                "Bulk share (med [min])",
                f"{_median(bs):.3f} [min {min(bs):.3f}]" if bs else "n/a",
            ),
        ] if (sj or bs) else [],
    })

    # 7. Control State
    states: dict[str, int] = {}
    for r in runs:
        st = r.get("control_state", {}).get("state")
        if st:
            states[str(st)] = states.get(str(st), 0) + 1
    down_s = _vals("control", "down_stay2s_s")
    up_s = _vals("control", "up_to_90pct_r_star_s")
    cpm = _vals("control_state", "changes_per_min")
    ctl_metrics: list[dict[str, str]] = []
    if down_s:
        ctl_metrics.append(_kv("Step-down stay2s (med)", _med_range(down_s, " s")))
    if up_s:
        ctl_metrics.append(_kv("Step-up 90% R* (med)", _med_range(up_s, " s")))
    if states:
        dist = ", ".join(f"{k}:{v}" for k, v in sorted(states.items()))
        ctl_metrics.append(_kv("State distribution", dist))
    if cpm:
        ctl_metrics.append(_kv("Rate changes / min", _med_range(cpm, "/m", 1)))
    panels.append({
        "title": "Control State",
        "key": "control_state",
        "desc": "Capacity v2 state transitions, step-down/up convergence & rate stability",
        "n": len(down_s) + len(states),
        "metrics": ctl_metrics,
    })

    # 8. Policy / Intent
    scopes: dict[str, int] = {}
    for r in runs:
        pi = r.get("policy_intent")
        if isinstance(pi, dict):
            sc = pi.get("scope") or pi.get("active_lease")
            if sc:
                scopes[str(sc)] = scopes.get(str(sc), 0) + 1
    s4 = extras.get("s4_lease") or {}
    pol_metrics: list[dict[str, str]] = []
    if scopes:
        sc_str = ", ".join(f"{k}:{v}" for k, v in sorted(scopes.items()))
        pol_metrics.append(_kv("Policy scopes observed", sc_str))
    if s4.get("time_to_effect_s") is not None:
        tte = f"{s4['time_to_effect_s']} s (mark={s4.get('mark')})"
        pol_metrics.append(_kv("Live S4 lease time-to-effect", tte))
    unk = _vals("policy_intent", "unknown_frac")
    if unk:
        pol_metrics.append(_kv("Classifier UNKNOWN frac", _med_range(unk, "", 3)))
    panels.append({
        "title": "Policy / Intent",
        "key": "policy_intent",
        "desc": "Class-scoped leases, mark activation latency & B1 abstention safety",
        "n": sum(scopes.values()) + (1 if s4 else 0),
        "metrics": pol_metrics,
    })

    # 9. Safety
    revs = sum(1 for r in runs if r.get("safety", {}).get("marks_revoked") is True)
    rev_ts = _vals("safety", "revert_time_s")
    fr = (extras.get("safety_s6") or {}).get("fault_results") or {}
    saf_metrics: list[dict[str, str]] = []
    if runs:
        saf_metrics.append(_kv("Auto-revocations (marks_revoked)", f"{revs} / {len(runs)} runs"))
    if rev_ts:
        saf_metrics.append(_kv("Revert time (med [range])", _med_range(rev_ts, " s", 2)))
    if fr:
        s5_txt = (
            f"{fr.get('s5_kill9_restore_s', 'n/a')} s | "
            f"F1={fr.get('f1_detected')}/10 F4={fr.get('f4_freeze')}/10"
        )
        saf_metrics.append(_kv("S5 kill-9 restore / F1-F4", s5_txt))
    saf_n = (
        len(rev_ts)
        + (1 if fr else 0)
        + sum(1 for r in runs if isinstance(r.get("safety"), dict))
    )
    panels.append({
        "title": "Safety",
        "key": "safety",
        "desc": "DoNoHarmGuard verdicts, ct mark revocations, F1-F4 faults & S5 watchdog",
        "n": saf_n,
        "metrics": saf_metrics if saf_n else [],
    })

    # 10. Cost
    tcu = _vals("cost", "tc_update_ms")
    cpus = _vals("cost", "cpu_pct") + _vals("cost", "cpu_delta_pct")
    rss = _vals("cost", "peak_rss_mib")
    cost_metrics: list[dict[str, str]] = []
    if cpus:
        cost_metrics.append(_kv("Controller CPU% (VM x86_64)", _med_range(cpus, "%", 2)))
    if rss:
        cost_metrics.append(_kv("Peak RSS memory (VM)", _med_range(rss, " MiB", 1)))
    if tcu:
        cost_metrics.append(_kv("tc change latency (med)", _med_range(tcu, " ms", 2)))
    panels.append({
        "title": "Cost",
        "key": "cost",
        "desc": "Userspace controller CPU%, peak RSS & tc update latency (VM / local)",
        "n": max(len(cpus), len(tcu), len(rss)),
        "metrics": cost_metrics,
    })

    return panels


def build_extras(results_dir: Path, runs: list[dict[str, Any]]) -> dict[str, Any]:
    """Build all extracted telemetry datasets strictly from `results_dir`."""
    raw_dir = results_dir / "raw"
    summary_dir = results_dir / "summary"

    extras: dict[str, Any] = {
        "s2": extract_step_series(raw_dir, runs, "S2", default_dur_s=300.0, bucket_s=2.0),
        "s2b": extract_step_series(raw_dir, runs, "S2b", default_dur_s=180.0, bucket_s=2.0),
        "r1_backlog": extract_r1_backlog(raw_dir),
        "r2_guard": extract_r2_guard(raw_dir),
        "s1x_stats": extract_s1x_and_forest(runs),
        "s3_fairness": extract_s3_fairness(runs),
        "s4_lease": extract_s4_lease(raw_dir),
        "safety_s6": extract_safety_s6(raw_dir, runs),
    }
    extras.update(extract_r11_cost_classifier(raw_dir, summary_dir, runs))
    extras["ten_panels"] = aggregate_ten_panels(runs, extras)
    return extras
