# Root Cause Analysis: Why Static Marks (`A1s` / `A2s` / `A3`) Hurt Canary Tail Latency (R1)

> **Scope & Label:** `EMULATED (unshare-userns)` exploratory investigation on testbed seed 1 (seeds `1..10` exploration budget per `docs/JUDGE_VERDICT_R3.md`), plus inspection of pre-registered `s1x` (`seeds 101..106`) `tc_stats_end.json`. No pre-registered hypotheses were modified.

## Executive Summary — Confirmed Root Cause
Static marking in `A1s` / `A2s` / `A3` degraded `h1` call canary added p99 latency from **22.3 ms (`A1` median)** to **76.5 ms (`A1s`) / 77.5 ms (`A3`)** because **marking `h3` 8-stream TCP bulk downloads into CAKE `diffserv4` `Bulk` (`tin 0`, `fwmark 1`) caused downstream `ifb-wan` CoDel to suppress TCP drops by 3–4×**, allowing upstream TCP bursts to repeatedly overflow the **unprioritised upstream ISP FIFO bottleneck (`i-rtr` `25 Mbps` `tbf`)** and build a **76–120 ms (`239–376 KB`) FIFO queue ahead of `ifb-wan`**.

Because `i-rtr` is an upstream FIFO queue before the CPE router (`harp_rtr`), `ifb-wan` `diffserv4` `Voice` (`tin 3`) cannot rescue call packets that have already waited behind `h3`'s TCP bursts in `i-rtr`. Placing `h1` in `Voice` (`tin 3`) **alone** does **not** hurt (`added p99 = 15.4–32.5 ms`); placing `h3` in `Bulk` (`tin 0`) **alone** reproduces the entire ~71–90 ms tail latency spike (`added p99 = 70.9–82.0 ms`).

---

## 1. Per-Tin Behavior in `s1x` (`seeds 101..106`)
Inspected raw `results/raw/s1x_{A1,A1s,A3}_seed10[1-6]_*/tc_stats_end.json` and `summary.json`:

| Arm | `h1` Canary Tin (UL `r-wan` / DL `ifb-wan`) | `h3` Bulk Tin (`ifb-wan`) | `ifb-wan` Bulk/BE Drops (`seeds 101..106`) | `ifb-wan` Bulk/BE Peak & Avg Delay | `ifb-wan` Voice (`T3`) Peak & Avg Delay | Canary Added p99 Range (`seeds 101..106`) |
|---|---|---|---|---|---|---|
| `A1` (`besteffort`/unmarked `diffserv4`) | `T1` Best Effort | `T1` (`tgt=5.0 ms`) | **336–353 drops** | pk **11.9–17.6 ms**, av **6.6–8.4 ms** | — | **12.8–47.5 ms** (median 22.3) |
| `A1s` (`diffserv4`, `h1=4`, `h3=1`) | `T3` Voice (`2910` / `2908–2909` pkts) | `T0` Bulk (`tgt=12.6 ms`) | **82–91 drops** (~4× fewer) | pk **102.1–120.0 ms**, av **96.7–117.0 ms** | pk **1.6–4.9 ms**, av **0.7–1.3 ms** | **76.3–155.9 ms** (median 76.5) |
| `A3` (`diffserv4`, `h1=4`, `h3=1` + Capacity v2) | `T3` Voice (`2911–2913` / `2907–2909` pkts) | `T0` Bulk (`tgt=12.0–13.1 ms`) | **45–86 drops** (~4.5× fewer) | pk **76.5–146.5 ms**, av **60.4–132.2 ms** | pk **2.0–5.7 ms**, av **0.7–1.3 ms** | **73.1–95.1 ms** (median 77.5) |

Key observations from `s1x` raw stats:
1. **`ctinfo -> IFB` DL restoration worked correctly:** in every `A1s` and `A3` run, `2,907–2,909` DL canary packets landed in `ifb-wan` `T3 (Voice)`, leaving only `1–2` initial packets in `T1` before conntrack matched.
2. **CAKE `Voice` tin (`T3`) delay was tiny:** `ifb-wan` `T3` `avg_delay` stayed `0.7–1.3 ms` (`peak <= 5.7 ms`), and `r-wan` `T3` `avg_delay` stayed `3.9–5.8 ms` (`peak <= 26.6 ms`). Wait times inside CAKE's `Voice` tin cannot explain 76–156 ms canary RTTs.

---

## 2. Controlled Ablation Matrix (Exploratory Seed 1)
To isolate the cause without guessing, two sets of real kernel runs were executed on the exact S1x `25/10 Mbps` topology:

### Set A — Single-variable CAKE mode, mark split, and Voice burst-rate ablations
Raw folders (`results/raw/`):
- `r1_diffserv4_fps30_20261213T052927` (`diffserv4`, all traffic unmarked -> `T1 BE`)
- `r1_besteffort_fps30_20261213T052940` (`besteffort`, 1 tin)
- `r1_diffserv3_fps30_20261213T052952` (`diffserv3`, all unmarked -> `T1 BE`)
- `r1_marks-bulk-only_fps30_20261213T053005` (`diffserv4`, ONLY `h3` marked `1` -> `T0 Bulk`; `h1` unmarked -> `T1 BE`)
- `r1_marks-voice-only_fps30_20261213T053017` (`diffserv4`, ONLY `h1` marked `4` -> `T3 Voice`; `h3` unmarked -> `T1 BE`)
- `r1_A1s_fps30_20261213T053029` (`diffserv4`, `h1=4`, `h3=1`, 30 fps × 10 kB canary)
- `r1_A1s_fps0_20261213T053041` (`diffserv4`, `h1=4`, `h3=1`, audio-only 50 pps × 160 B = 64 kbps)
- `r1_A1s_fps15_20261213T053053` (`diffserv4`, `h1=4`, `h3=1`, 15 fps × 5 kB canary)

| Variant | Added p50 (ms) | Added p95 (ms) | Added p99 (ms) | Loss (%) | `h3` Bulk (Mbps) | `ifb-wan` Bulk/BE Drops | Upstream `i-rtr` TBF Overlimits |
|---|---:|---:|---:|---:|---:|---:|---:|
| `diffserv3` unmarked | 0.7 | 8.2 | **21.7** | 0.043 | 19.38 | 326 (`T1`) | **5,636** |
| `diffserv4` unmarked (`A1`) | 0.6 | 17.7 | **35.9** | 0.043 | 19.21 | 366 (`T1`) | **6,536** |
| `besteffort` unmarked | 1.9 | 23.8 | **59.4** | 0.301 | 18.57 | 323 (`T0`) | **7,362** |
| `marks-voice-only` (`h1=4` only) | 2.0 | 15.8 | **32.5** | 0.043 | 19.16 | 328 (`T1`) | **9,606** |
| **`marks-bulk-only` (`h3=1` only)** | 1.6 | 77.0 | **82.0** | 0.086 | 19.99 | **117 (`T0`)** | **24,305** |
| **`A1s` (`fps=30`, 2.5 Mbps call)** | 2.9 | 83.5 | **90.2** | 0.000 | 19.89 | **110 (`T0`)** | **24,633** |
| **`A1s` (`fps=15`, ~0.6 Mbps call)** | 3.1 | 85.6 | **89.8** | 0.000 | 21.71 | **132 (`T0`)** | **28,728** |
| **`A1s` (`fps=0`, 64 kbps audio)** | 0.9 | 71.9 | **74.6** | 0.000 | 22.08 | **93 (`T0`)** | **24,127** |

### Set B — Live 100 ms Upstream ISP FIFO (`i-rtr`) + CAKE Queue Sampling
Raw folder: `results/raw/r1_backlog_probe_20261213T053443/{A1,A1s,marks-bulk-only,marks-voice-only}.json`:

| Probe Mode | Added p95 / p99 (ms) | `ifb-wan` Bulk/BE Drops | `ifb-wan` `T0/T1` Peak & Avg Delay | `i-rtr` Overlimits | `i-rtr` Nonzero Queue Samples | `i-rtr` p95 / Max Backlog (Bytes & ms @ 25 Mbps) |
|---|---|---|---|---:|---:|---|
| `A1` (`h1,h3` in `T1 BE`) | **5.3 / 17.8** | 327 (`T1`) | pk 16.2 / av 8.3 ms | 2,784 | 3 / 72 | 0 B (0.0 ms) / **68,736 B (22.00 ms)** |
| `marks-voice-only` (`h1=T3, h3=T1`) | **9.5 / 15.4** | 338 (`T1`) | pk 14.3 / av 8.2 ms | 2,503 | 3 / 73 | 0 B (0.0 ms) / **38,678 B (12.38 ms)** |
| **`marks-bulk-only` (`h1=T1, h3=T0`)** | **61.4 / 70.9** | **79 (`T0`)** | pk 117.9 / av 115.0 ms | **17,581** | **20 / 74** | **181,762 B (58.2 ms) / 239,294 B (76.57 ms)** |
| **`A1s` (`h1=T3, h3=T0`)** | **113.7 / 138.5** | **101 (`T0`)** | pk 135.0 / av 120.6 ms | **18,946** | **23 / 72** | **305,892 B (97.9 ms) / 376,308 B (120.42 ms)** |

---

## 3. Hypotheses Evaluated (Ruled Out vs Confirmed)

1. **RULED OUT — Broken `ctinfo -> IFB` DL restoration for canary packets:** `tc_stats_end.json` shows `2,908–2,909` DL packets arriving in `ifb-wan` `T3 (Voice)` with `avg_delay = 0.7–1.3 ms`. Only `1–2` handshake packets hit `T1`.
2. **RULED OUT — `Voice` tin (`T3`) 25% threshold overrun by `30 fps × 10 kB` (~2.46 Mbps) call video:** `T3` threshold on `23.75 Mbps` is `742,187 B/s` (`5.94 Mbps`). Dropping the call entirely to `fps=0` (audio-only `64 kbps`, `501` packets) still produced `added p95 = 71.9 ms`, `added p99 = 74.6 ms`, `i-rtr overlimits = 24,127`, and only `93` `ifb-wan` drops (`r1_A1s_fps0_20261213T053041`).
3. **CONFIRMED — Deprioritising 8-flow TCP into `Bulk` (`T0`) induces upstream ISP FIFO queueing (`i-rtr` TBF):**
   - `marks-voice-only` leaves `h3` in `T1 (Best Effort, target=5.0 ms)` and keeps `added p99 = 15.4–32.5 ms` with only `3/73` nonzero `i-rtr` backlog samples (`max 12.38 ms`).
   - `marks-bulk-only` touches **only** `h3` (`fwmark 1 -> T0 Bulk`) while leaving `h1` unmarked in `T1 (BE)`. Immediately `ifb-wan` TCP drops fall `4×` (`327 -> 79`), `ifb-wan` `T0` has `target = 12.64 ms` (`r-wan` ACK `T0` `target = 32.30 ms`), TCP drives higher rate bursts into the `25 Mbps` upstream bottleneck (`i-rtr overlimits 2,784 -> 17,581`), and `i-rtr` accumulates `181.8 KB (58.2 ms)` p95 / `239.3 KB (76.57 ms)` max FIFO backlog (`376.3 KB / 120.42 ms` in `A1s`), directly delaying every packet entering `harp_rtr`.

---

## 4. Direct Engineering Consequence (for R2)
Static per-device marking—especially blind `Bulk` downgrading—can make tail latency **3.5–4× worse** by shifting congestion upstream into an unprioritised ISP buffer, even when local `Voice` tin telemetry looks completely healthy (`0.8 ms` avg delay inside `ifb-wan`).

Therefore:
1. A policy controller MUST NOT enforce marks blindly against a loose verifier guardrail (`A3` failed silently under `A3` in `s1x` `101..106`).
2. **R2 ("Do-no-harm" policy / arm `A3b`)** must run **dual canaries** (in-class call canary + Best-Effort shadow canary) alongside an absolute SLO ceiling (`call added p95 <= 30 ms`) and **automatically revoke harmful marks** whenever in-class tail latency regresses past Best-Effort shadow or breaches the SLO ceiling for `>= 3 s`.
