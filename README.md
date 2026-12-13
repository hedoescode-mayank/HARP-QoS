# HARP-QoS

Policy, intent, and assurance layer around Linux CAKE (`sch_cake`) — **Tata Elxsi TELIPORT Season 4 · Case Study 03**.

Status: [PROGRESS.md](PROGRESS.md) · Audit: [docs/CLAIMS_VS_EVIDENCE.md](docs/CLAIMS_VS_EVIDENCE.md) · Results Index: [results/INDEX.md](results/INDEX.md) · Slide Map: [docs/SLIDE_MAP.md](docs/SLIDE_MAP.md) · Field Manual: [olinOne.md](olinOne.md)

![HARP-QoS Architecture](ppt_assets/icons/arch_pipeline_hero.png)

## Visual Dashboard, Presentation & Video Kit
- **Interactive Telemetry Console:** Open [results/summary/dashboard.html](results/summary/dashboard.html) locally in any browser (Light Radar / Dark NOC theme, offline vector SVG charts, 203 runs indexed directly from `results/raw/`).
- **10-Slide Judge Presentation Pack:** [ppt_assets/00_10_SLIDE_PPT_GUIDE.md](ppt_assets/00_10_SLIDE_PPT_GUIDE.md), [ppt_assets/01_PROJECT_CONTEXT_MASTER.md](ppt_assets/01_PROJECT_CONTEXT_MASTER.md), standalone HiDPI charts (`ppt_assets/charts/`), screenshots (`ppt_assets/screenshots/`), and custom icons (`ppt_assets/icons/`).
- **1080p Deck Slides, Code Proof Cards & Video Guide:** [harp-deck/proof/](harp-deck/proof/), [harp-deck/slides/](harp-deck/slides/), and [video_output/VIDEO_STITCH_GUIDE.md](video_output/VIDEO_STITCH_GUIDE.md) (large local `.mp4` renders are gitignored).

## Verify in 10 minutes
No host interfaces are modified (`unshare -r -m -n` isolated namespaces only; runs with zero `sudo` when unprivileged user namespaces are enabled).

1. **Software unit tests & lint (~5 s):**
   ```bash
   bash scripts/run_tests.sh
   ```
   Expected on Linux: `52 passed, 2 skipped` (`@pytest.mark.kernel`), `ruff` clean, `bash -n scripts/*.sh` clean.

2. **Kernel CAKE + `ctinfo -> IFB` + rate-only `tc change` tests (~5 s):**
   ```bash
   bash scripts/userns_run.sh bash -c "scripts/testbed_up.sh >/dev/null && .venv/bin/python -m pytest -q -m kernel"
   ```
   Expected: `2 passed` (IPv4 + IPv6 1-based fwmark -> tin counters + `ctinfo` DL recovery).

3. **One-command end-to-end demo (`S1x` `A0` vs `A1` vs `A3b` dual-canary auto-revert + dashboard, `35.96 s` verified in fresh `git clone` without `.venv`):**
   ```bash
   bash scripts/judge_demo.sh
   ```
   Expected: `A0` bloated (~250 ms), `A1` clean BE (~15–30 ms), `A3b` catches harmful `A1s` bulk marks via dual-canary guard and revokes (`ct mark = 0`) at `~4.1 s`; renders `results/summary/dashboard.html`.

4. **Inspect pre-registered reports & trace numbers to raw artifacts:**
   - Open [results/INDEX.md](results/INDEX.md) -> trace any reported figure to its `results/raw/*/` folder (`summary.json`, `tc_stats_end.json`, `emulation_card.txt`).
   - Open [results/summary/p7_statistical_report.md](results/summary/p7_statistical_report.md) (`prereg-v1` `n=10`, honest `H2 FAIL` at `Holm p=0.08398`), [docs/ROOT_CAUSE_MARKS.md](docs/ROOT_CAUSE_MARKS.md) (`R1`), [results/summary/r4_r5_s2_s2b_report.md](results/summary/r4_r5_s2_s2b_report.md) (`prereg-v3` `n=8` `S2` `H1 PASS` + `S2b`), and [results/summary/h3_s3_multi_report.md](results/summary/h3_s3_multi_report.md) (`prereg-v4` `n=8` `S3-lite` `H3 PASS`).
   - Judge live Q&A & 5-minute demo checklist: [docs/JUDGE_DEMO_SCRIPT.md](docs/JUDGE_DEMO_SCRIPT.md), [docs/JUDGE_QA.md](docs/JUDGE_QA.md).

---

Environment setup (`sudo`-capable Linux host): `scripts/00_check_env.sh` -> `scripts/01_install_deps.sh`.
