#!/usr/bin/env python3
"""Generate results/INDEX.md mapping every reported metric to its exact raw artifact folders."""
from __future__ import annotations

import glob
import json
from pathlib import Path


def _dirs(pattern: str) -> list[str]:
    return sorted(str(Path(p)) for p in glob.glob(f"results/raw/{pattern}") if Path(p).is_dir())


def _compact_list(dirs: list[str], max_show: int = 4) -> str:
    if not dirs:
        return "_none_"
    if len(dirs) <= max_show:
        return ", ".join(f"`{d}`" for d in dirs)
    return f"`{dirs[0]}` .. `{dirs[-1]}` (**{len(dirs)} dirs**)"


def main() -> None:
    lines = [
        "# HARP-QoS Results Index (`results/INDEX.md` — R9)",
        "",
        "Maps every headline figure, report, and hypothesis gate directly to immutable raw artifacts under `results/raw/`.",
        "",
        "## 1. Summary Reports & Pre-Registration Manifests",
        "| Document | Scope | Pre-Reg / Provenance |",
        "|---|---|---|",
        "| `results/summary/dashboard.html` | Interactive HTML dashboard (all 10 panels + hypotheses + emulation cards) | Live-rendered from `results/raw/*/summary.json` |",
        "| `results/summary/p7_statistical_report.md` | S1x paired arm comparison (`A0/A1/A1s/A2/A2s/A3`, `n=10`, seeds `101..110`) + **H2 FAIL** | `prereg-v1` (`results/summary/preregistration.txt`), `EMULATED` |",
        "| `results/summary/r4_r5_s2_s2b_report.md` | S2 300 s (`A1/A2/A3/A3b`, **H1 PASS**) + S2b 180 s LTE/5G random walk (`n=8`, seeds `203..210`) | `prereg-v3` (`results/summary/preregistration_v3.txt`), `EMULATED` |",
        "| `results/summary/r7_s3_ablations_s6.md` | R7 `S3-lite` (`satisfaction_jain`), S1x `no_verifier`/`no_lease` ablations, `S6` IPv6 NDP check | Exploratory (`n=1`, seed `1`), `EMULATED` |",
        "| `results/summary/r11_cake_ablation.md` | R11 CAKE `rtt 20ms`/`300ms`, `overhead 44 mpu 84`, `ack-filter`, `besteffort` ablation | Exploratory (`n=1`, seed `1`), `EMULATED` |",
        "| `docs/ROOT_CAUSE_MARKS.md` | R1 root-cause proof of why `T0 Bulk` degrades upstream `i-rtr` FIFO latency | Exploratory (`n=1`, seed `1`, 12 runs), `EMULATED` |",
        "| `docs/CLASSIFIER_EVIDENCE.md` | R6 honest downgrade (`B1` unit-tested, NO D2/D3 accuracy claim; `tc-eBPF` `PLANNED`) | `UNIT` + `SYNTHETIC D1 (overhead ONLY)` |",
        "| `docs/CLAIMS_VS_EVIDENCE.md` | Complete R8 Claim -> Evidence -> Sample Size -> Label -> Status audit | Combined `EMULATED` / `UNIT` / `BLOCKED` |",
        "",
        "## 2. Headline Numbers Mapped to Exact `results/raw/` Folders",
        "| Reported Result | Provenance & n | Exact Raw Folder(s) |",
        "|---|---|---|",
        f"| **P0-2 IPv4+IPv6 Testbed Smoke** (0% loss) | `EMULATED`, `n=1` | {_compact_list(_dirs('p0_2_smoke*'))} |",
        f"| **P0-3 A0 Calibration Gate** (added p95 `256.0 ms` vs `250 ms` TBF) | `EMULATED`, `n=1` | {_compact_list(_dirs('s1dl_A0_seed1_*'))} |",
        f"| **P1-1 A0 vs A1 S1-DL** (`311.3 -> 29.9 ms`, `-90.4%`) | `EMULATED`, `n=2` | {_compact_list(_dirs('s1dl_*'))} |",
        f"| **P3-3 Exploratory S2** (`A2 v3.2.1 7157e2fe` vs `A3` pilot) | `EMULATED`, `n=3` | {_compact_list(_dirs('p3_3_s2_*'))} |",
        f"| **P5-2 S4 Live Lease -> Voice Tin** (`0.038 s` effect, `+2051` DL Voice pkts) | `EMULATED`, `n=1` | {_compact_list(_dirs('p5_2_s4_lease_live_*'))} |",
        f"| **P6-1 S5 `kill -9` + F1–F4** (`1.796 s` restore, malformed rollback) | `EMULATED`, `F1-F4 10/10` | {_compact_list(_dirs('p6_1_s5_f1_f4_*'))} |",
        f"| **R1 Marks Hurt Ablations** (`diffserv3/4/besteffort/bulk-only/voice-only`) | `EMULATED EXPLORATORY`, `n=8` | {_compact_list(_dirs('r1_*fps*'))} |",
        f"| **R1 ISP TBF Backlog Probes** (`A1s` `376 KB / 120 ms` vs `A1` `68 KB`) | `EMULATED EXPLORATORY`, `n=4` | {_compact_list(_dirs('r1_backlog_probe_*'))} |",
        f"| **R2 `A3b` Live Auto-Revert** (`4.105 s`, `73.0 -> 23.7 ms` added p95) | `EMULATED`, `n=1` | {_compact_list(_dirs('s1x_A3b_seed1_*'))} |",
        f"| **R3 S1x `prereg-v1` (6 arms × seeds 101..110, H2 FAIL)** | `EMULATED`, `n=60` | {_compact_list(_dirs('s1x_*_seed1[01][0-9]_*'))} |",
        f"| **R4 Pilot Halted (`prereg-v2` seeds 201..202)** (Seed 202 bug catch) | `EMULATED PILOT`, `n=8` | {_compact_list(_dirs('s2_*_seed20[12]_*'))} |",
        f"| **R4 S2 `prereg-v3` (300 s step, seeds 203..210, H1 PASS)** | `EMULATED`, `n=32` | {_compact_list(_dirs('s2_*_seed20[3-9]_*') + _dirs('s2_*_seed210_*'))} |",
        f"| **R5 S2b `prereg-v3` (180 s LTE walk, seeds 203..210)** | `EMULATED`, `n=24` | {_compact_list(_dirs('s2b_*_seed20[3-9]_*') + _dirs('s2b_*_seed210_*'))} |",
        f"| **R6 B1 `D1` Overhead/Ablation Check** (`27.8–81.3 us/flow`) | `SYNTHETIC D1 (not accuracy)`, `n=1` | {_compact_list(_dirs('r6_classifier_d1_benchmark*'))} |",
        f"| **R7 `S3-lite` ABR+Gamer+Updater** (`A3b sat_jain=0.9927`) | `EMULATED EXPLORATORY`, `n=4` | {_compact_list(_dirs('r7_s3lite_*'))} |",
        f"| **R7 S1x Ablations (`full` / `no_verifier` / `no_lease`)** | `EMULATED EXPLORATORY`, `n=3` | {_compact_list(_dirs('r7_abl_*'))} |",
        f"| **R7 `S6` IPv6 NDP Recovery Under Load** (`0.204–0.427 s <= 1 s`) | `EMULATED EXPLORATORY`, `n=3` | {_compact_list(_dirs('r7_s6_A*_seed1_20261213T1912*'))} |",
        f"| **R11 CAKE Param Ablations (`rtt`/`overhead`/`ack-filter`)** | `EMULATED EXPLORATORY`, `n=6` | {_compact_list(_dirs('r11_*'))} |",
        "",
        "## 3. Complete Raw Directory Manifest",
        "| Directory | Scenario | Arm / Variant | Seed | Provenance Label | Key Summary |",
        "|---|---|---|---:|---|---|",
    ]
    for p in sorted(Path("results/raw").iterdir()):
        if not p.is_dir():
            continue
        sp = p / "summary.json"
        if not sp.is_file():
            if (p / "lease_effect.json").is_file():
                le = json.loads((p / "lease_effect.json").read_text(encoding="utf-8"))
                lines.append(f"| `{p}` | S4 | lease Voice | 1 | `EMULATED` | time_to_effect={le.get('time_to_effect_s')}s, tin={le.get('mark_decision',{}).get('tin')} |")
            elif (p / "fault_results.json").is_file():
                fr = json.loads((p / "fault_results.json").read_text(encoding="utf-8"))
                lines.append(f"| `{p}` | S5/F1-F4 | watchdog | 1..10 | `EMULATED` | s5_restore={fr.get('s5_kill9_restore_s')}s, f1={fr.get('f1_detected')}/10, f4={fr.get('f4_freeze')}/10 |")
            else:
                lines.append(f"| `{p}` | (setup / probe) | — | — | `EMULATED` | Support / probe / aborted folder |")
            continue
        s = json.loads(sp.read_text(encoding="utf-8"))
        scen = s.get("scenario", "—")
        arm = s.get("arm", s.get("variant", "—"))
        seed = s.get("seed", "—")
        lbl = str(s.get("label", "EMULATED")).split("(")[0].strip()
        lat = s.get("latency", {})
        tp = s.get("throughput", {})
        if "added_p99_ms" in lat and "dl_mbps" in tp:
            ks = f"added_p99={lat['added_p99_ms']}ms, bulk={tp['dl_mbps']}M"
        elif "satisfaction_jain" in s:
            ks = f"sat_jain={s['satisfaction_jain']}, gamer_p99={s['gamer']['added_p99_ms']}ms"
        elif "max_ndp_gap_s" in s:
            ks = f"rx={s['rx_count']}/{s['tx_count']}, gap={s['max_ndp_gap_s']}s"
        elif "restore_s" in s or "s5_kill9_restore_s" in s:
            ks = f"s5_restore={s.get('s5_kill9_restore_s', s.get('restore_s'))}s"
        elif "streams" in s:
            ks = "D1 unit overhead benchmark only"
        else:
            ks = "see summary.json"
        lines.append(f"| `{p}` | {scen} | {arm} | {seed} | `{lbl}` | {ks} |")

    Path("results/INDEX.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote results/INDEX.md ({len(list(Path('results/raw').iterdir()))} dirs indexed)")


if __name__ == "__main__":
    main()
