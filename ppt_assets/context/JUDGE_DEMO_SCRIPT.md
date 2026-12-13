# HARP-QoS Live 5-Minute Judge Demo Script & Backup Checklist (R10)

> **Provenance:** All live demos below execute inside unprivileged `unshare -r -m -n` Linux kernel namespaces (`EMULATED`), modifying zero host interfaces. Fresh-clone `scripts/judge_demo.sh` reproduction takes **`35.96 s`** without an existing `.venv`.

## Live 5-Minute Script

| Time | Action / Command | What Judges Must See & Verify |
|---|---|---|
| **0:00 – 0:45** | `bash scripts/run_tests.sh` & `bash scripts/userns_run.sh bash -c "scripts/testbed_up.sh >/dev/null && .venv/bin/python -m pytest -q -m kernel"` | 1. **Zero silent stubs:** `48 passed, 2 skipped`, `ruff` clean, `bash -n` clean.<br>2. **Kernel dataplane verified:** `2 passed` (IPv4 + IPv6 1-based fwmark `1..4` -> CAKE tin counters + `ctinfo -> IFB` restore preserving ARP `0x0806`). |
| **0:45 – 1:45** | `bash scripts/judge_demo.sh` | Runs live **`A0`** vs **`A1`** vs **`A3b`** on `S1x` (`25/10 Mbps`):<br>• **`A0`:** unmanaged FIFO bufferbloat (~250–280 ms added p99).<br>• **`A1`:** plain `Best Effort` CAKE (~15–70 ms tail depending on seed burst).<br>• **`A3b` (Do-No-Harm product feature):** starts WITH harmful `A1s` marks -> dual-canary guard (`p95 <= 30 ms` + BE shadow margin `<= 15 ms`) detects regression and logs **`Do-no-harm REVERT executed at t=4.11s`**, flushing `nft` rules + clearing sticky `ct mark = 0` back to `Best Effort`. Opens `results/summary/dashboard.html`. |
| **1:45 – 2:45** | Open `results/summary/p7_statistical_report.md`, `docs/ROOT_CAUSE_MARKS.md`, & `docs/CLAIMS_VS_EVIDENCE.md` | **The Reversed-Result Story (Scientific Honesty):**<br>• Pre-registered `prereg-v1` (`n=10`, seeds `101..110`) **FAILS H2** strictly (`Holm p = 0.08398 > 0.05`); `A1s`/`A3` underperformed `A1` (`+313%` / `+319%`).<br>• **`R1` Root Cause:** `T0 Bulk` marking (`h3=1`) suppressed `ifb-wan` CoDel drops `3–4×`, shifting `239–376 KB (76–120 ms)` backlog into upstream ISP FIFO `i-rtr` (`A1` kept `i-rtr` `p95=0 B`).<br>• Notice `HARP_QoS_TELIPORT_Submission_2slides.pptx` is the frozen Round-2 planning slide; live results live in `CLAIMS_VS_EVIDENCE.md` & `dashboard.html` (`150` runs). |
| **2:45 – 3:45** | Open `results/summary/r4_r5_s2_s2b_report.md` & compare `S2` / `S2b` (`prereg-v3`) | **Bandwidth Adaptation Without Goodput Collapse:**<br>• **`S2` (`300 s`, `100->20->100 Mbps`, `n=8` unseen seeds `203..210`, same day):** **H1 PASS** — `A3b` down-step `0.83 s` vs `cake-autorate v3.2.1` `4.85 s`, up to `90% R*` in `8.01 s`, excess delay `-82.1%` (`Holm p=0.03125`, upper 95% CI `0.297 <= 1.10`), added p99 `29.91 ms` vs `A2 236.07 ms`, goodput **`97.3%` of A2** (`>= 90%`), loss **`0.03%`** vs `2.88%`.<br>• **`S2b` (`180 s` LTE/5G random walk `20..100 Mbps`, `n=8`):** static `A1` fails (`added_p50 136.66 ms`); `A3b` holds `3.54 ms` (`added_p99 -47.0%` vs `A1`, `Holm p=0.03125`). |
| **3:45 – 4:30** | Inspect `results/raw/p5_2_s4_lease_live_20261213T035649/` & `results/raw/p6_1_s5_f1_f4_20261213T035827/` | **Live Intent Lease -> Voice Tin + Watchdog Recovery:**<br>• `lease_effect.json`: `POST /v1/intents` active lease takes effect in **`0.038 s`**, placing `+2059 UL / +2051 DL` packets in `T3 Voice` with `8-flow` bulk at `19.36 Mbps`.<br>• `fault_results.json`: `kill -9` on controller restores safe state in **`1.796 s <= 3 s`** (`unshaped = 0.0 s`); malformed `tc` rolled back transactionally; `F1/F2 20/20`, `F3 10/10 INCONCLUSIVE`, `F4 10/10 FREEZE`; `S6` IPv6 NDP gap `0.204–0.427 s <= 1.0 s`. |
| **4:30 – 5:00** | Pick any figure from `results/INDEX.md` -> open its raw `summary.json` & `emulation_card.txt` | Demonstrates full end-to-end auditability (`171` indexed dirs) and honest boundaries (`B1` classifier unit-tested only, NO D2/D3 accuracy claim; `tc-eBPF` & `S7` physical hardware `PLANNED`/`BLOCKED`). |

---

## Recorded Backup Video Checklist (Pre-Session Safeguard)
Record a single continuous unedited MP4 (1080p terminal + browser split) before the evaluation window:
- [ ] Run `git status -sb`, `git tag`, `sha256sum -c results/summary/preregistration.txt`, and `sha256sum -c results/summary/preregistration_v3.txt`.
- [ ] Run `bash scripts/run_tests.sh` (`48 passed, 2 skipped`) and `bash scripts/userns_run.sh bash -c "scripts/testbed_up.sh >/dev/null && .venv/bin/python -m pytest -q -m kernel"` (`2 passed`).
- [ ] Execute `bash scripts/judge_demo.sh` live showing `A0`, `A1`, and `A3b` (`Do-no-harm REVERT executed at t=4.11s`) completing in ~36 s.
- [ ] Show `results/summary/dashboard.html` rendered in browser (hovering hypothesis gates `H1 PASS`, `H2 FAIL`, `H3 PARTIAL`, `H4 PASS`, `H5 PENDING`).
- [ ] Cat `results/raw/p5_2_s4_lease_live_*/lease_effect.json` and `results/raw/p6_1_s5_f1_f4_*/fault_results.json`.
- [ ] Verify video audio/readability and verify local offline file playback.
