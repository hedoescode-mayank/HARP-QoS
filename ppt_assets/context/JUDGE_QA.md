# Crisp Judge Q&A (`docs/JUDGE_QA.md` — R10)

Concise, evidence-backed answers to the hardest audit questions. Every number traces to `results/INDEX.md`.

---

### Q1: Why did plain static CAKE (`A1`) beat static-marked HARP (`A3` / `A1s`) on `S1x` (`19.36 ms` vs `81.51 ms` added p99)?
- **Short answer:** Deprioritising `h3` 8-stream TCP downloads into CAKE's `Bulk` tin (`T0`, `fwmark 1`) caused `ifb-wan` CoDel to suppress TCP drops by **3–4×** (`45–91` drops vs `336–353` in `A1`), allowing TCP bursts to overflow the **unprioritised upstream ISP FIFO TBF (`i-rtr`, 25 Mbps)** and build **`239–376 KB` (`76–120 ms`)** of FIFO queue ahead of our router (`docs/ROOT_CAUSE_MARKS.md`).
- **Controlled proof (`R1`):** Marking *only* the call `Voice` (`marks-voice-only`) kept `added p99 = 15.4–32.5 ms` (`i-rtr` `max backlog = 12.38 ms`); marking *only* `h3` `Bulk` (`marks-bulk-only`) reproduced the full regression (`added p99 = 70.9–82.0 ms`, `i-rtr` `max backlog = 76.57 ms`); and shrinking the call to `64 kbps` audio-only (`fps=0`) still hit `74.6 ms` (ruling out Voice-tin `25%` overrun).
- **Engineering fix (`R2` -> `A3b`):** Implemented `DoNoHarmGuard` (`src/harp_qos/verifier.py`) with dual canaries (in-class + unmarked Best-Effort shadow) and a strict `added p95 <= 30 ms` spec ceiling. Starting from known-bad `A1s` marks on `S1x`, `A3b` revokes marks and clears sticky kernel `nf_conntrack` marks (`ct mark = 0`) at `t = 4.105 s`, cutting `added p95` from `73.0 ms -> 23.7 ms` (`s1x_A3b_seed1_20261213T060533`).

### Q2: Why did `n=6` fail Holm-Bonferroni (`J2`), and what happened when you finished `n=10` (`R3`)?
- **Short answer:** At `n=6`, exact two-sided Wilcoxon minimum `p = 2/2^6 = 0.03125`; multiplying by `Holm m=4` gives `0.125 > 0.05` (structurally impossible to pass).
- **Result at `n=10` (`prereg-v1` seeds `101..110`, `R3`):** Under the tightened rule (`PASS only if Holm p < 0.05 AND CI > 0 AND effect >= 25%`), **H2 FAILS honestly**: `rel_reduction = 33.1%`, 95% CI `[+28.92, +44.40] ms`, bulk `1.024x`, **but `exact Wilcoxon p = 0.08398`, `Holm p = 0.08398 > 0.05`** (Seed 108 `A3` hit `187.32 ms` vs `A2s 118.13 ms`). Unadjusted exploratory comparisons (`A3 vs A1 = +61.79 ms [+319.2%]`, `A3 vs A2 = -0.55 ms [-0.7%]`) are reported openly in `results/summary/p7_statistical_report.md`.

### Q3: What did S2's fast `0.74 s` down-step cost in goodput & up-ramp (`J3`), and how did you fix it (`R4` / `R5`)?
- **Original flaw (`p3_3` `n=1`):** `A3` lost `-43%` goodput (`28.9 vs 50.7 Mbps`), suffered `11.37%` canary loss, and failed to reach `90% R* (85.5 Mbps)` in 16 s because `ext_cap` fired on `g90 < 0.99 * rate` even with zero RTT bloat (crushing rate to `10.8 Mbps`), while `u0=2%` halved ramp speed.
- **Tuned fix + `prereg-v3` (`n=8` unseen seeds `203..210`, 300 s same-day randomized runs, `t=60/180`):** Fixed `ext_cap` to require excess delay (`e > e_lo`), `u0=3% -> 12%`, and caught/fixed the `min_bloat_load_frac=0.20` freeze bug found in Pilot Seed 202 (`docs/KNOWN_ISSUES.md`).
- **Observed `S2` `R4` results (**H1 PASS**):** `A3b` achieves `down_stay2s = 0.83 s` (vs `A2 4.85 s`), `up_90 = 8.01 s` (vs `A2 6.63 s`), **`goodput ratio = 0.973` of A2** (`59.01 vs 60.52 Mbps`, well above `>= 0.90`), **`-82.1%` integrated excess delay** (`Holm p = 0.03125`, upper 95% CI ratio `0.297 <= 1.10`), `added p99 = 29.91 ms` (vs `A2 236.07 ms`), and **`0.03%` loss** (vs `A2 2.88%`).
- **Observed `S2b` (`180 s` LTE/5G random walk `20..100 Mbps`, `n=8`):** Static `A1` breaks (`added p50 = 136.66 ms`); `A3b` holds `added p50 = 3.54 ms`, cuts `added p99` by `-47.0%` vs `A1` (`Holm p = 0.03125`), and maintains `0.961x A2` goodput with `0.02%` loss (vs `A2 4.16%`).

### Q4: Why do `S2` Seed 208 (`A3b`) and `S2b` Seed 210 (`A3b`) show anomalous loss/latency in raw logs?
- **Honest infrastructure disclosure:** Host VirtualBox VM suspended mid-run (~`97.3 s` monotonic timestamp gap `t=197.5..290 s` in `canary_h1.jsonl` for `S2` Seed 208 `A3b`; ~`15 min` suspend in `S2b` Seed 210 `A3b`). Both seeds are **retained in full** in `prereg-v3` primary `n=8` tests without cherry-picking; `H1` and `S2b A3b vs A1` pass even with those runs included.

### Q5: Where is classifier accuracy (`D2` / `D3`) and kernel `tc-eBPF`?
- **Strict honesty downgrade (`R6` -> `docs/CLASSIFIER_EVIDENCE.md`):** Neither external real-app `D2` captures (`>= 100` mixed-role flows/class) nor `tc-eBPF` kernel maps were feasible in this headless non-sudoer VM (`unprivileged_bpf_disabled=2`, no `clang`/`bpftool`). Per `docs/08_CLASSIFIER_EBPF.md`, synthetic `D1` flows are NEVER used for accuracy.
- **What we actually claim:** Deterministic rules-based `B1` (`classifier.py`, strictly port/device-ID ablated, abstains `< 20` packets -> `UNKNOWN`) + user-space 8-bin size/log-IAT histograms (`features.py`) are **unit-tested (`48 passed`) and overhead-benchmarked (`27.8–81.3 us/flow`) ONLY**. **No D2/D3 accuracy claim is made; `tc-eBPF` and `H5` ML gate are `PLANNED`.**

### Q6: What about multi-client fairness (`S3`), IPv6 NDP (`S6`), component ablations, and physical hardware CPU (`S7`)?
- **`S3-lite` (`R7`, `n=1` exploratory):** 3 unequal ABR TCP clients (`3/6/12 Mbps`) + `25 Mbps` updater + `60 pps` gamer on `25 Mbps` link: static marks (`A1s`) starve the updater to `1.81 Mbps` (`sat_jain = 0.8602`), whereas `A3b` revokes harmful marks at `4.12 s` and achieves **`satisfaction_jain = 0.9927`, `min_sat = 0.802` (`>= 0.95 / >= 0.80`)**.
- **`S1x` ablations (`R7`):** `full A3b` drops post-revert `added p95/p99` from `116.6/141.5 -> 43.4/50.4 ms` (`@4.09 s`); `no_verifier` leaves `69.4/77.6 ms` unmitigated.
- **`S6` IPv6 NDP (`R7`):** Under `25 DL / 10 UL Mbps` IPv6 saturation after `ip -6 neigh flush`, all 3 arms return `25/25` replies with max gap `0.204–0.427 s <= 1.0 s` (**H4 PASS**).
- **`S7` Physical device & CPU:** **BLOCKED / NOT TESTED** (`hunter` lacks `sudoers` and no physical router is attached).
