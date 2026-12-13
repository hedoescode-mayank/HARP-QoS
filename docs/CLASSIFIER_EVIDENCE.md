# Classifier & tc-eBPF Evidence Status (R6)

> **Honest Downgrade (Judge Verdict R3 — J4 & R6):**
> **Rules-based `B1` metadata classifier (`src/harp_qos/classifier.py`) and user-space 8-bin size/log-IAT histogram extractor (`src/harp_qos/features.py`) are unit-tested and CPU-overhead-verified ONLY. No empirical D2/D3 classification accuracy claim or H5 ML-gate claim is made.**
> **`tc-eBPF` C map attachment remains `PLANNED`.**

---

## 1. What Could NOT Be Collected in This Environment (Honest Gaps)
1. **No D2 real-app mixed-role capture (`>= 100` flows/class):** Per `docs/08_CLASSIFIER_EBPF.md`, D2 requires consented metadata + process/socket ground truth from real applications (call + streaming + bulk update running concurrently on a human mixed-role laptop). This headless VM has no interactive call/streaming/desktop apps or user consent traces, and `docs/08_CLASSIFIER_EBPF.md` explicitly forbids using synthetic `D1` generators as accuracy evidence.
2. **No D3 public dataset / H5 ML gate:** Offline public dataset splits and calibration/F1 comparisons (`stats.evaluate_h5`) are not yet run -> `H5` stays `PENDING` and deterministic `B1` ships by pre-registered fallback rule.
3. **No kernel `tc-eBPF` C histogram program loaded:** Attempted once per prompt instructions (logged in `docs/KNOWN_ISSUES.md`): `clang`, `llc`, and `bpftool` are absent, `hunter` lacks sudoers to `apt install`, and `kernel.unprivileged_bpf_disabled = 2` disables unprivileged eBPF maps.

---

## 2. What IS Verified (`UNIT` / `SYNTHETIC D1` Overhead & Schema Checks ONLY)
Executed `PYTHONPATH=src .venv/bin/python scripts/eval_classifier_d1.py` -> raw output at `results/raw/r6_classifier_d1_benchmark/summary.json`:

| Check | Evidence Source | Observed Result | Provenance Label |
|---|---|---|---|
| Device-ID & port ablation | `classifier.Flow` dataclass fields | Strictly `proto, packets, duration_s, mean_pkt_bytes, pps, rate_mbps, down_up_ratio` (zero IP/MAC/port/device fields) | `UNIT` |
| Abstention below minimum packets | `classify()` (`min_packets=20`) | Both `SYNTHETIC_D1_*` streams return `UNKNOWN (conf=0.0)` at `N=10` | `SYNTHETIC (D1)` |
| `B0` vs `B1` at `N=20/50/100` | `r6_classifier_d1_benchmark/summary.json` | Random-port UDP call (`49152`): `B0` returns `UNKNOWN`; `B1` decides `INTERACTIVE_REALTIME` at `N=20` (`0.19 s` span, `27.83 us` compute) | `SYNTHETIC (D1 overhead/determinism ONLY)` |
| 8-bin size/IAT + classify CPU cost | `features.build_histograms` + `classify` | `27.83–81.27 us` per flow at `N=20..100` (`17.9 ms` for `20,000` packets) | `SYNTHETIC (D1 overhead/determinism ONLY)` |
| Unit test suite | `tests/test_classifier.py`, `tests/test_core.py` | 47 passed (`run_tests.sh`), including class-scoped vs device-scoped lease resolution, correction override, salted SHA-256 `hash_device_id`, and `UNKNOWN` safety fallback (`fwmark 0`) | `UNIT` |

---

## 3. Slide & Documentation Tagging (Applied in R6 & R8)
- `T3 / C3 Classifier`: **"Rules-based `B1` + user-space 8-bin histograms (`unit-tested`, `no D2/D3 accuracy claim`); ML gate `PLANNED`."**
- `T3 / T5 tc-eBPF histogram attachment`: **`PLANNED`** (user-space 8-bin reference in `features.py`; kernel loader blocked cleanly per `docs/KNOWN_ISSUES.md`).
- **Operational implication for deployments:** Because `R1` showed aggressive `Bulk` (`tin 0`) downgrade harms tail RTT behind FIFO ISP queues unless guarded, `A3b` (`DoNoHarmGuard`) does not blindly rely on inferred bulk downgrades without active dual-canary latency protection.
