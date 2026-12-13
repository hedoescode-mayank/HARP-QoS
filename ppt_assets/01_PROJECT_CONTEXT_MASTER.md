# HARP-QoS Master Project Context for Judges (`ppt_assets/01_PROJECT_CONTEXT_MASTER.md`)

> Single comprehensive fact sheet covering **what we built, whole testing suite, every measured achievement, provenance labels, and honest limitations/blocked items**. Every number below comes strictly from verified files in `results/raw/`, `results/summary/`, and `PROGRESS.md`.

---

## 1. Core Thesis & Problem Statement
- **Project:** HARP-QoS (TELIPORT S4, Case Study 3 — *Adaptive QoS Engine for Mixed Home Broadband Traffic*).
- **One-Sentence Thesis:** HARP-QoS is **not** a new queue discipline; it is a **verified policy, intent, and safety assurance layer *around* Linux CAKE (`sch_cake`)** that separates link-capacity control from class-scoped policy intent and protects interactive traffic via dual-canary SLO guardrails and an out-of-process watchdog.
- **Why Bufferbloat Breaks Fast Broadband:** An unmanaged ISP FIFO (`pfifo` / `TBF`) builds `buffer_bytes * 8 / rate` queuing delay under greedy bulk TCP loads. Measured on our testbed (`P0-3`, `A0` unmanaged): `92.27 Mbps` download yet **`256.03 ms` added p95** (`311.33 ms` p99, `20.47 ms` baseline) — matching the `250 ms` TBF buffer physics (`+15×` tail latency spike).
- **Non-Claims (Honesty Pact):** No new AQM; no payload decryption (TLS 1.3 ECH / QUIC safe); no Wi-Fi airtime fix; no ISP-side queue guarantees; CAKE tin thresholds (`Voice 25%`, `Video 50%`, `Bulk 6.25%`) are priority thresholds, not HTB reservations.

---

## 2. Complete System Inventory ("What We Have")
| Layer / Tier | Module(s) | Exact Responsibility |
|---|---|---|
| **T1 · UI & Analytics** | `report.py`, `report_extractors.py`, `templates/dashboard.html`, `stats.py`, `analysis.py` | Cloudflare-style static HTML console (`203` runs), cluster bootstrap CIs (`10,000` resamples), exact Wilcoxon, Holm-Bonferroni, H1–H5 evaluators, satisfaction-Jain. |
| **T1 · Intent API** | `api.py`, `lease.py` | LAN-bound FastAPI (`POST/GET/DELETE /v1/intents`, `/v1/flows/{id}/correction`), `0600` external bearer token, RBAC (`admin`/`member`/`guest`), HTTP `409` conflicts, monotonic + `boot_id` reboot-safe TTL (`60..3600 s`), JSONL audit log. |
| **T2 · Store & Artifacts** | `results/raw/<run>/`, `emulation_card.txt`, `controller_trace.jsonl` | Immutable per-run summaries, `tc -s -j` end snapshots, canary/probe JSONLs, emulation cards, `results/INDEX.md` (`224` dirs). |
| **T3 · Loop 1 (Capacity v2)** | `capacity.py`, `probes.py`, `telemetry.py` | Persistent non-blocking `>=20 Hz` 3-reflector UDP prober (`10.0.2.2/.3/.4`), real `tc -s -j` parser, asymmetric saturation (`UL 0.90` / `DL 0.20`), goodput-informed cuts, accelerating increase, `STEADY <= 3 changes/min`, `B_safe`. |
| **T3 · Loop 2 (Classifier & Policy)** | `classifier.py`, `features.py`, `d2_pipeline.py` | Rules-based `B1` (no payload DPI, device-ID & port ablated, `<20` pkts abstains `UNKNOWN` -> Best Effort), user-space 8-bin size/log-IAT histograms, privacy-preserving D2 `.pcap`/`.pcapng` header extractor. |
| **T3/T4 · Guard, Enforcer & Watchdog** | `verifier.py`, `canary.py`, `enforcer.py`, `tcplan.py`, `watchdog_proc.py` | `DoNoHarmGuard` (in-class + BE shadow dual canaries, `30 ms` p95 ceiling, `revoke_marks`), `INCONCLUSIVE` on confounders, `FREEZE` on repeated faults, `harp_*` netns safety fence, `tc change` glitch-free rate updates, separate-PID watchdog (`1 Hz` heartbeat, `10 s` commit-confirm). |
| **T5/T6 · Edge Kernel Dataplane & Testbed** | `scripts/testbed_up.sh`, `userns_run.sh`, `arm_apply.sh`, `loadgen.py` | Rootless 6-netns topology (`h1..h3`, `rtr`, `isp`, `srv`), IPv4+IPv6 ULA (`fd00::/64`), `r-wan` egress CAKE + pre-NAT `tc ct -> ctinfo cpmark 0xff -> mirred -> ifb-wan` ingress CAKE (`ip` + `ipv6` split preserving ARP `0x0806`). |

---

## 3. Whole Testing & Verification Coverage
1. **Unit, Loopback & Subprocess Suite (`scripts/run_tests.sh`):**
   - Linux VM: **`52 passed, 2 skipped`** (`@pytest.mark.kernel`); `ruff check` clean; `bash -n scripts/*.sh` clean; secret scan clean.
   - Windows pure-Python suite (`test_report`, `test_stats`, `test_classifier`, `test_telemetry`, `test_enforcer`, `test_core`, `test_canary`, `test_probes`, `test_loadgen`, `test_d2_pipeline`): **`42 passed`** (8 Linux-only tests require POSIX `0600`, `geteuid`, `SIGKILL`, `bash`).
2. **Real Linux Kernel Dataplane Tests (`pytest -m kernel` inside `unshare -r -m -n`):**
   - **`2 passed` on Linux `6.12.101+deb13-amd64`**: Verified 1-based `fwmark 1..4` (`1=Bulk, 2=BE, 3=Video, 4=Voice`, `0=default`), `ctinfo -> IFB` download mark recovery for both IPv4 & IPv6, ARP preservation, and rate-only `tc qdisc change` (`3–21 ms`).
3. **Measured End-to-End Experiments (`results/INDEX.md`):**
   - **`202` real kernel namespace runs (`EMULATED`, `unshare-userns`) + `1 SYNTHETIC D1` classifier overhead check (`203` summaries across `224` raw folders).**
   - Pre-registered freezes: **`prereg-v1`** (`S1x`, `n=10`, 60 runs), **`prereg-v3`** (`S2` `n=8`, 32 runs + `S2b` `n=8`, 24 runs), **`prereg-v4`** (`S3-lite` `n=8`, 36 runs incl. seed 1), plus `R1` (12 runs), `R7` ablations/S6 (6 runs), `R11` CAKE sensitivity (6 runs), `S4` live lease, `S5/F1-F4` fault injection, and `CPU-cost` (`n=5`, 15 runs).
   - **Fresh-Clone Reproducibility (`R9`):** `scripts/judge_demo.sh` reproduced from a zero-`.venv` fresh clone in **`35.96 s`**.

---

## 4. What We Achieved — Headline Verified Outcomes
| Area | Provenance | Measured Result & Statistical Gate |
|---|---|---|
| **H1 · Capacity v2 Step Response (`S2` 300 s, `n=8`, `203..210`)** | `EMULATED` | **PASS** — `A3b` down_stay2s **`0.83 s`** vs `cake-autorate v3.2.1` `4.85 s` (`<=3 s` target); up to `90% R*` in **`8.01 s`** (`<=30 s`); excess delay **`-82.1%` vs `A2`** (`2035` vs `11196 ms*s`, `Holm p=0.03125`, upper 95% CI ratio `0.297 <= 1.10`); added p99 **`29.91 ms`** vs `A2 236.07 ms` & `A1 251.88 ms`; goodput **`97.3%` of `A2`** (`59.01 vs 60.52 Mbps`); loss **`0.03%`** vs `2.88%`. (`Seed 208` `97.3 s` VM pause retained.) |
| **S2b · Variable LTE/5G Walk (`180 s` 20–100M, `n=8`)** | `EMULATED` | **SUPPORTED** — Static `A1` fails (`added p50 = 136.66 ms`, `ex_int = 21941 ms*s`); `A3b` holds `added p50 = 3.54 ms`, cuts `added p99` by **`-47.0%` vs `A1`** (`Holm p=0.03125`), `ex_int = 1676`, goodput `96.1%` A2, loss **`0.02%`** vs `A2 4.16%`. (`Seed 210` `987.6 s` VM pause retained.) |
| **H2 · Pre-Registered `S1x` (`A3 vs A2s`, `n=10`, `101..110`)** | `EMULATED` | **FAIL (HONEST NULL)** — `-33.1%` (`-39.88 ms`), CI `[+28.92, +44.40] ms`, bulk `1.024x`, **but `Holm p = 0.08398 > 0.05`** (due to `Seed 108` `A3 187.32 ms > A2s 118.13 ms`). Exploratory: `A1s vs A1 +313.1%` (`p=0.00781`), `A3 vs A1 +61.79 ms` (`+319.2%`). |
| **R1 & R2 · Root Cause + `DoNoHarmGuard` (`A3b`)** | `EMULATED` | **DISCOVERY + FIX** — `T0 Bulk` marking suppressed `ifb-wan` CoDel drops `3–4×` (`327 -> 79`), creating `239–376 KB (76–120 ms)` backlog in upstream ISP FIFO `i-rtr` (`overlimits 2784 -> 18946`). `A3b` dual-canary guard auto-revokes marks at **`t = 4.105 s`**, cutting `added p95` **`73.0 -> 23.7 ms`** (`<=30 ms` ceiling) with `8-flow` bulk steady at `18.68 Mbps`. |
| **H3 · Multi-Host Fairness (`S3-lite` `n=8`, `301..308`)** | `EMULATED` | **PASS (FAIRNESS) / TRADE-OFF** — `A1s` starves 25M Updater to `2.33 Mbps` (`sat_jain=0.8868`, `min_sat=0.316`); `A3b` rescues Updater to **`6.41 Mbps`** (`sat_jain = 0.9962`, `min_sat = 0.866`, `Holm p = 0.02344`). Trade-off: full-15s gamer p99 median `107.2 ms` vs `A1 17.4 ms` due to the initial `4.1 s` pre-revert window. |
| **H4 · Safety, S4 Intent Lease & S6 IPv6 NDP** | `EMULATED` | **PASS** — `S4` live lease effect in **`0.038 s`** (`+2059 UL / +2051 DL` Voice pkts); `S5` `kill -9` restore **`1.796 s <= 3.0 s`** (`0.0 s` unshaped); malformed `tc` rolled back; `F1/F2 = 20/20`, `F3 = 10/10 INCONCLUSIVE`, `F4 = 10/10 FREEZE`; `S6` IPv6 NDP under load `25/25` replies, max gap **`0.204–0.427 s <= 1.0 s`**. |
| **R11 · CAKE Parameter Sensitivity (`seed=1`)** | `EMULATED` | **EXPLORATORY** — `rtt 20ms` (`40.4 -> 26.0 ms`), `ack-filter` (`13.4 ms`, DL `19.47 Mbps`), `besteffort rtt 20ms` (`13.2 ms`), vs mismatched `oceanic 300ms` (`63.0 ms`). |
| **VM Cost (`n=5`), `D1/D2` & Blocked Gates** | `VM / SYNTH / BLOCKED` | VM `x86_64` CPU: `A1 0%`, `A3 13.46% / 17.9 MiB`, `A3b 13.79% / 18.4 MiB`. `D1` `B1` overhead `27.8–81.3 us/flow`. **Blocked/Planned:** `S7` physical ARM router (no sudo/hardware), `tc-eBPF` (`unprivileged_bpf_disabled=2`), live `D2` captures (`0` flows, `ml_gate_valid=false`). |
