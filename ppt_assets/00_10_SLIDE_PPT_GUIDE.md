# HARP-QoS 10-Slide Judge Presentation Guide (`ppt_assets/00_10_SLIDE_PPT_GUIDE.md`)

> Complete slide-by-slide blueprint, exact visual assets to drag into PowerPoint / Google Slides / Canva, verified numbers (zero invented figures), and speaker notes designed to satisfy TELIPORT Case Study 3 judges.

---

## Asset Directory Overview
- **`ppt_assets/icons/`** — 11 Gemini-generated custom flat-vector icons & clean zero-text architectural diagrams (`PNG`, Cloudflare Radar palette).
- **`ppt_assets/charts/`** — 17 standalone HiDPI (`1.5×`, ~2100 px wide) chart & scorecard PNGs sliced cleanly from `results/summary/dashboard.html`.
- **`ppt_assets/screenshots/`** — 13 full-width HiDPI section screenshots (12 Light Radar + 1 Dark NOC console) from the live dashboard.
- **`ppt_assets/context/`** — Ground-truth markdown & JSON files (`CLAIMS_VS_EVIDENCE.md`, `SLIDE_MAP.md`, `JUDGE_QA.md`, `JUDGE_DEMO_SCRIPT.md`, all statistical reports) to attach or verify any figure.

---

## Slide-by-Slide Blueprint (10 Slides)

### Slide 1 · Title & Core Thesis
- **Title:** `HARP-QoS: Policy, Intent & Safety Assurance Around Linux CAKE`
- **Subtitle:** `TELIPORT S4 · Case Study 3 — Mixed Home Broadband Traffic`
- **On-Slide Content:**
  - **One-sentence thesis:** Not a new AQM — a verified policy, capacity, and safety layer *around* Linux `sch_cake`.
  - **Scale of evidence badge:** `202 EMULATED kernel runs` + `1 SYNTHETIC D1 benchmark` + `52 unit / 2 kernel tests` (`prereg-v1 / v3 / v4`).
  - **Bottom summary pill strip:** `H1 PASS` · `H2 FAIL (honest null)` · `H3 PASS` · `H4 PASS` · `H5/S7/D2 scoped honestly`.
- **Visual Assets to Use:**
  - **Main right/bg visual:** `icons/slide01_title_hero.png` (clean cover art with open left side for title text)
  - **Optional KPI strip:** top KPI bar cropped from `screenshots/01_overview_kpis_hypotheses.png`
- **Speaker Cue (20s):** *"We didn't reinvent CAKE — we built an auditable control, intent, and safety layer around it, tested across 202 real Linux kernel namespace runs, and we report every passing gate and every honest null result."*

---

### Slide 2 · The Problem: Bufferbloat & Why Naive QoS Fails
- **Title:** `Why Fast Broadband Still Stutters — And Why Naive QoS Breaks`
- **On-Slide Content (3 Crisp Bullets):**
  1. **FIFO Bufferbloat (`P0-3` calibrated):** `92.27 Mbps` download fills ISP TBF buffer (`250 ms`), spiking call added p95 to **`256.03 ms`** (`311.33 ms` p99 vs `20.47 ms` idle).
  2. **The Pre-NAT Trap (`C2`):** `tc ingress` runs *before* NAT reversal (`PREROUTING`), so router ingress only sees public WAN IP (`10.0.1.2`), hiding which LAN device owns a download flow.
  3. **Judge Pitfalls (`C1`, `C3`, `C4`):** Naive `-5%` controllers are too slow; DPI breaks under TLS 1.3 ECH / QUIC; runtime verifiers cannot prove causation without paired randomized baselines (`A1s`, `A2s`).
- **Visual Assets to Use:**
  - **Hero comparison diagram:** `icons/slide02_bufferbloat_fifo_vs_cake.png` (left: choked FIFO; right: smooth 4-lane CAKE)
  - **Side badge/icon:** `icons/icon_dataplane_cake.png`
- **Speaker Cue (30s):** *"At 92 Mbps you have plenty of bandwidth, yet a 250 ms ISP FIFO stalls a 160-byte voice packet behind 3 MB of ISO downloads. Shaping at 0.95 C drains the ISP queue—but pre-NAT ingress, slow capacity loops, and blind DSCP/mark trust break naive fixes."*

---

### Slide 3 · System Architecture (6 Tiers, 3 Planes, 2 Separated Loops)
- **Title:** `Architecture: Separated Capacity & Policy Loops Around CAKE`
- **On-Slide Content:**
  - **Top Architecture Visual + 4-Step Flow** (`LAN Clients` -> `r-wan / ctinfo->IFB CAKE` -> `Loop 1 + Loop 2 + DoNoHarmGuard + Watchdog` -> `ISP Drain`).
  - **Golden Separation Invariant:** Loop 1 (`Capacity v2`) sets total UL/DL bandwidth; Loop 2 (`B1` classifier + `Intent API` leases) sets `ct mark`s and **NEVER alters link capacity**.
  - **5 Core Subsystems:** Dataplane (`ctinfo -> IFB`, 1-based `fwmark 1..4`), Capacity v2 (`>=20 Hz` 3-reflector), Intent API (`0600` token, monotonic TTL, `409`), `DoNoHarmGuard` (`A3b`), Watchdog (separate PID).
- **Visual Assets to Use:**
  - **Hero visual:** `icons/arch_pipeline_hero.png` (or full section screenshot `screenshots/02_architecture_hero_subsystems.png`)
  - **6-Tier Attachment SVG:** `charts/chart_01_arch_6tier_map.png`
  - **Subsystem icons (optional row):** `icon_dataplane_cake.png`, `icon_capacity_probe.png`, `icon_intent_classifier.png`, `icon_guard_revert.png`, `icon_watchdog_safety.png`
- **Speaker Cue (35s):** *"Notice our separation invariant: a misclassified bulk flow can never fool the router into shrinking total link capacity. And on download, `tc ct -> ctinfo -> mirred -> ifb-wan` recovers the conntrack mark before NAT reversal."*

---

### Slide 4 · How We Built & Tested It: 7 Stages & Kernel Dataplane (`P0..P6`, `S4`, `R11`)
- **Title:** `From Unprivileged Namespaces to Verified Kernel Enforcement`
- **On-Slide Content:**
  - **7 Engineering Stages (`Stage 1..7`):** Testbed physics (`256 ms` TBF match) -> `ip`/`ipv6` split ARP fix + `ctinfo -> IFB` (`P1-1`: `311.3 -> 29.9 ms`, `-90.4%`) -> `tc -s -j` & persistent probes -> `S4`/`S5` -> `R1/R2` -> `prereg-v1/v3/v4` -> Honesty Audit.
  - **Live S4 Intent Lease (`p5_2_s4_lease_live`):** `POST /v1/intents` takes effect in **`0.038 s`**, routing **`+2,059 UL / +2,051 DL`** call packets into `T3 Voice` while 8-flow Bulk holds `19.36 Mbps`.
  - **R11 CAKE Tuning (`seed=1`):** Tightening `rtt 20ms` (`40.4 -> 26.0 ms`) & upstream `ack-filter` (`13.4 ms`, `19.47 Mbps`) vs mismatched `oceanic 300ms` (`63.0 ms`).
- **Visual Assets to Use:**
  - **Left:** `screenshots/03_architecture_stages_6tier.png` (or `charts/chart_13_s4_lease_cake_tins.png`)
  - **Right:** `charts/chart_14_r11_cake_sensitivity.png`
- **Speaker Cue (30s):** *"We caught real kernel bugs: `protocol all` on `clsact` dropped ARP packets until split into `ip` and `ipv6`, and `tc -s -j` verified live Voice tin packet increases in 38 milliseconds."*

---

### Slide 5 · The Breakthrough Discovery: Why Static Marks Hurt (`R1`) & `DoNoHarmGuard` (`R2`)
- **Title:** `Discovery (R1) & Self-Healing Fix (R2): Guarding Against Upstream Queue Shift`
- **On-Slide Content:**
  - **The Surprised Finding (`R1`):** Static marking (`A1s` / `A3`) made call added p99 **3–4× worse** (`19.36 ms -> 77.93–81.51 ms`, `+313%`). Why? Marking 8-flow TCP into `T0 Bulk` cut local `ifb-wan` CoDel drops **4×** (`327 -> 79`), pushing TCP bursts upstream into the unprioritised ISP FIFO (`i-rtr`: `2,784 -> 18,946` overlimits, **`120.4 ms / 376 KB`** queue).
  - **Controlled Proof:** `marks-voice-only` stayed fast (`15.4–32.5 ms`); `marks-bulk-only` & even `64 kbps` audio-only (`fps=0`) reproduced the `71–82 ms` spike.
  - **The Engineering Fix (`R2 -> A3b`):** `DoNoHarmGuard` runs dual canaries (in-class + BE shadow) against a `30 ms` p95 ceiling and auto-revokes harmful static marks (`nft flush` + `ct mark=0`) at **`t = 4.105 s`**, snapping post-revert p95 from **`73.0 -> 23.7 ms`** while bulk stays at `18.68 Mbps`.
- **Visual Assets to Use:**
  - **Concept diagram:** `icons/slide05_root_cause_guard.png`
  - **Measured proof charts:** `charts/chart_07_r1_isp_backlog_and_ablations.png` & `charts/chart_08_r2_donoharm_auto_revert.png`
- **Speaker Cue (40s):** *"This is our most important systems finding: blindly putting bulk TCP in T0 Bulk reduces local CAKE drops, causing TCP to build a 120 ms queue inside the upstream ISP FIFO where local Voice prioritization can't rescue it. So we built `DoNoHarmGuard` (`A3b`) to detect that in 4.1 seconds and revoke harmful marks automatically."*

---

### Slide 6 · Capacity Control v2: Step Response (`S2`) & Variable LTE/5G (`S2b`) — **H1 PASS**
- **Title:** `H1 PASS: Fast Congestion Tracking Without Goodput Collapse (n=8, prereg-v3)`
- **On-Slide Content:**
  - **S2 (`300 s`, `100 -> 20 -> 100 Mbps`, `n=8` seeds `203..210`):**
    - Step-down (`stay 2s`): **`0.83 s`** vs `cake-autorate v3.2.1` (`A2`) `4.85 s` (`<=3 s` target)
    - Step-up (`90% R*`): **`8.01 s`** (`<=30 s` target)
    - Excess delay integral: **`-82.1%` vs `A2`** (`2035` vs `11196 ms*s`, `Holm p = 0.03125`, upper 95% CI `0.297 <= 1.10`)
    - Call added p99: **`29.91 ms`** vs `A2 236.07 ms` & `A1 251.88 ms`; Goodput **`97.3%` of `A2`** (`59.01 vs 60.52 Mbps`); Loss **`0.03%`** vs `2.88%`.
  - **S2b (`180 s` LTE/5G Walk `20..100 Mbps`, `n=8`):** Static `A1` collapses (`added p50 = 136.66 ms`); `A3b` holds **`3.54 ms`** (`added p99 -47.0%`, `Holm p = 0.03125`, `96.1%` A2 goodput, `0.02%` loss).
  - **Honest Anomaly Note:** VM suspend seeds `208` (`97.3 s`) and `210` (`987.6 s`) retained in primary analysis without cherry-picking.
- **Visual Assets to Use:**
  - **Primary charts:** `charts/chart_03_s2_step_rate_and_rtt.png` + `charts/chart_04_s2_scorecard_table.png`
  - **Secondary (right/bottom):** `charts/chart_05_s2b_lte_walk_rate_and_rtt.png` (or `screenshots/05_s2b_lte_walk.png`) + `icons/icon_capacity_probe.png`
- **Speaker Cue (35s):** *"On a 100-to-20 Mbps step, A3b converges in 0.83 seconds, cuts excess delay by 82.1% vs cake-autorate, drops packet loss from 2.88% to 0.03%, and retains 97.3% of A2's goodput—even retaining a 97-second VM suspend outlier in Seed 208."*

---

### Slide 7 · Statistical Rigour & Honest Reporting (`prereg-v1/v3/v4` + `H2 FAIL`)
- **Title:** `Pre-Registered Statistics: 10,000-Bootstrap CIs & Honest Null Disclosure`
- **On-Slide Content:**
  - **Statistical Methodology:** Paired randomized seed order (`n=8..10`), 10,000-resample cluster bootstrap 95% CIs, exact two-sided Wilcoxon signed-rank, Holm-Bonferroni step-down adjustment, SHA-256 pre-registered manifests (`prereg-v1/v3/v4`).
  - **Why `H2` Failed Strictly (`S1x`, `n=10`, `101..110`):** `A3 vs A2s` reduced p99 by `-33.1%` (`-39.88 ms`, CI `[+28.92, +44.40]`, bulk `1.024x`), **but `Seed 108` (`187.32 vs 118.13 ms`) pushed `Holm p = 0.08398 > 0.05` -> `H2 FAIL`**.
  - **Key Insight:** Rather than tweaking seeds post-hoc, we reported the null, root-caused `R1`, and proved `A3b` (`DoNoHarmGuard`) + `S2`/`S3-lite` cleanly.
- **Visual Assets to Use:**
  - **Left:** `charts/chart_09_s1x_paired_seeds_dots.png` (shows Seed 108!)
  - **Right:** `charts/chart_10_bootstrap_forest_plot.png` (all 16 paired effects + Holm p)
  - **Badge icon:** `icons/icon_stats_rigour.png`
- **Speaker Cue (30s):** *"We locked our seeds and statistical plan via SHA-256 tags before running test seeds. On S1x, Seed 108 pushed H2's Holm p-value to 0.084, so we report H2 as FAIL honestly—exactly as pre-registered."*

---

### Slide 8 · Multi-Client Fairness & Latency Trade-Off (`S3-lite` `n=8` — **H3 PASS**)
- **Title:** `H3 PASS: Rescuing Starved Clients Without Raw-Jain Illusions (n=8, prereg-v4)`
- **On-Slide Content:**
  - **Why Demand-Normalized Satisfaction-Jain (`M4`):** Raw Jain scores `0.875` even when 1 of 8 hosts gets `0 Mbps`; demand-normalized satisfaction catches starvation (`min_sat >= 0.80`, `sat_jain >= 0.95`).
  - **Results (`301..308`, ABR `3/6/12M` + `25M` Updater + `60 pps` Gamer):**
    - Static `A1s` starves Updater to **`2.33 Mbps`** (`sat_jain = 0.8868`, `min_sat = 0.316` FAIL).
    - `A3b` revokes harmful marks in `4.06–4.14 s` (`8/8`) and rescues Updater to **`6.41 Mbps`** (**`sat_jain = 0.9962`**, **`min_sat = 0.866`**, `Holm p = 0.02344`).
  - **Honest Trade-Off:** Full-15s gamer p99 median is `107.2 ms` on `A3b` (vs `A1 17.4 ms`) due to the initial `4.1 s` pre-revert detection window.
- **Visual Assets to Use:**
  - **Left:** `charts/chart_11_s3lite_client_fairness.png`
  - **Right:** `charts/chart_12_s3lite_tradeoff_scatter.png`
  - **Icon:** `icons/icon_fairness_balance.png`
- **Speaker Cue (30s):** *"Static marks starved the 25 Mbps updater down to 2.33 Mbps. A3b automatically detects the regression, restores the updater to 6.41 Mbps with 0.9962 Satisfaction-Jain, and openly plots the 4.1-second detection window cost on the scatter."*

---

### Slide 9 · Fault Safety (`H4 PASS`), Compute Cost (`VM`) & Classifier Gate (`D1/D2`)
- **Title:** `H4 PASS: Watchdog Failsafe, IPv6 NDP & Honest Resource/ML Boundaries`
- **On-Slide Content:**
  - **Safety (`H4 PASS`):** Separate-PID watchdog recovers from `kill -9` in **`1.796 s`** (`<=3.0 s`), **`0.0 s` unshaped**; malformed `tc` rolled back atomically; `F1/F2 20/20`, `F3 10/10 INCONCLUSIVE`, `F4 10/10 FREEZE`; `S6` IPv6 NDP under saturation **`25/25`**, max gap **`0.204–0.427 s <= 1.0 s`**.
  - **Compute Cost (`VM x86_64` `n=5` ONLY):** `A1 0%`, `A3 13.46% / 17.9 MiB`, `A3b 13.79% / 18.4 MiB` (`+0.33%` delta for guard). Physical ARM router (`S7`) remains `BLOCKED`.
  - **Classifier (`C3`/`H5`):** Rules-based `B1` (`device_id`/port ablated, abstains `UNKNOWN`) + 8-bin extractor benchmarked at `27.8–81.3 us/flow` on `SYNTHETIC D1` only. `0` live D2 flows collected & `tc-eBPF` blocked (`unprivileged_bpf_disabled=2`) -> **no D2/D3 accuracy claimed**.
- **Visual Assets to Use:**
  - **3-column visual:** `charts/chart_15_s5_f1f4_s6_safety_gates.png` + `charts/chart_16_vm_cpu_cost.png` + `charts/chart_17_d1_d2_classifier_gate.png` (or full row `screenshots/10_safety_cost_classifier.png`)
  - **Icons:** `icon_watchdog_safety.png`, `icon_intent_classifier.png`
- **Speaker Cue (30s):** *"Even if the controller receives `SIGKILL`, the separate watchdog restores `B_safe` in 1.796 seconds with zero unshaped packets. And where hardware or privileged eBPF was unavailable—S7 ARM CPU, tc-eBPF, and real D2 captures—we label them explicitly BLOCKED/PLANNED with zero inflated claims."*

---

### Slide 10 · Live Assurance Console, Test Audit & Judge Takeaways
- **Title:** `Full Auditability: 203 Artifacts, 52+2 Tests & 36-Second Fresh-Clone Demo`
- **On-Slide Content:**
  - **Complete Verification Ledger:** `52 unit/loopback + 2 kernel tests passed`, `ruff` & `bash -n` clean, **`202 EMULATED + 1 SYNTHETIC D1`** artifacts indexed in `results/INDEX.md`, fresh-clone `scripts/judge_demo.sh` runs in **`35.96 s`**.
  - **Pre-Registered Gate Summary (`H1–H5`):** `H1 PASS`, `H2 FAIL (honest null -> led to R1/R2 A3b fix)`, `H3 PASS`, `H4 PASS`, `H5 PENDING`.
  - **Bottom Line for Judges:** HARP-QoS proves that pairing Linux CAKE with separated capacity/policy loops, dual-canary auto-revocation, and an independent watchdog delivers adaptive, fair, failsafe QoS — with complete scientific honesty where static marking or unmeasured gates fall short.
- **Visual Assets to Use:**
  - **Hero visual:** `screenshots/13_dark_noc_console.png` (or `screenshots/11_ten_operational_panels.png`)
  - **Verdict Table:** `charts/chart_02_hypotheses_h1_h5.png`
- **Speaker Cue (25s):** *"Every single number in these 10 slides traces straight to an immutable file in `results/raw/` and renders live in our offline telemetry dashboard—reproducible from a fresh clone in 36 seconds. Thank you, and we welcome your toughest questions."*
