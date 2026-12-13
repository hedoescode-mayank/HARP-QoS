# HARP-QoS 2:30 Judge Video Production & Stitching Guide

> Complete visual pack matching the **10-part TELIPORT Season 4 · Case Study 03** script (`150.0 s` total, `1920×1080 @ 30 fps H.264`).

## 1. Deliverables Produced
- **Master 2:30 Visual Track:** `video_output/HARP_QoS_TELIPORT_Visual_Master_2m30s.mp4` (`150.0 s`, `4,500 frames`, `1920×1080 H.264`)
- **10 Individual Modular Clips:** `video_output/parts/01_problem_0m00_0m15.mp4` .. `10_close_2m22_2m30.mp4` (lets you nudge or re-time individual speaking takes without desyncing later sections)
- **Standalone Proof & Code Cards (`harp-deck/proof/`):**
  - `01_code_donoharm_guard.png` (`src/harp_qos/verifier.py`)
  - `02_code_capacity_loop.png` (`src/harp_qos/capacity.py`)
  - `03_code_preNAT_dataplane.png` (`scripts/arm_apply.sh`)
  - `04_code_revoke_marks.png` (`src/harp_qos/enforcer.py` + `watchdog_proc.py`)
  - `05_result_raw_run.png` (`results/raw/s2_A3b_seed203_20261213T143427/summary.json` vs `A2`)
  - `06_proof_preregistration.png` (`results/summary/preregistration*.txt` SHA-256 locks)
  - `07_real_pytest_terminal.png` (captured workspace `pytest -v` output + logged Linux VM & `judge_demo.sh` checks)
- **Custom 1080p Deck Slides (`harp-deck/slides/`):** `slide02_step_0..7.png`, `slide03_architecture.png`, `slide04_challenge_0..5.png`, `slide06_how_we_tested.png`, `slide09_limits.png`, `slide10_close_logos.png`.

---

## 2. Exact Shot List & Sync Table (Match Your Voiceover Takes)
| Part | Time | File in `video_output/parts/` | Caption on Screen | Visual Sequence Rendered |
|---:|---|---|---|---|
| **1** | `0:00–0:15` | `01_problem_0m00_0m15.mp4` | `One home. Seven kinds of traffic. One queue.` | Slide 2 progressive reveal of 7 traffic types into congested FIFO queue (`+252 ms`) |
| **2** | `0:15–0:28` | `02_proof_0m15_0m28.mp4` | `+252 ms call delay from one download` | `slide02_bufferbloat_fifo_vs_cake.png` -> paired `S1x A0 (+251.72 ms)` + `S2 t=60s` climb (`EMULATED`) |
| **3** | `0:28–0:43` | `03_challenge_0m28_0m43.mp4` | `Classify · Estimate · Shape · Verify · Roll back` | Official Case Study 03 brief highlighting all 5 capabilities sequentially |
| **4** | `0:43–1:03` | `04_solution_0m43_1m03.mp4` | `Measure → Adapt → Verify → Revert` | Slide 3 Architecture -> `03_code_preNAT_dataplane.png` -> `02_code_capacity_loop.png` |
| **5** | `1:03–1:17` | `05_tested_1m03_1m17.mp4` | `202 emulated runs · plans locked before testing` | Slide 6 `unshare` 6-netns topology -> `06_proof_preregistration.png` -> `07_real_pytest_terminal.png` |
| **6** | `1:17–1:37` | `06_results_1m17_1m37.mp4` | `0.83 s vs 4.85 s · −82% excess delay · loss 0.03%` | `chart_03` (`t=60s` zoom) -> `05_result_raw_run.png` -> `chart_05` (`S2b` `3.54 ms` vs `A1`) |
| **7** | `1:37–1:57` | `07_failure_safety_1m37_1m57.mp4` | `Gate failed → cause found → guard built` | `chart_09` (`H2` null / `Seed 108`) -> `slide05_root_cause_guard` -> `01_code_donoharm_guard` -> `chart_08` (`4.105s` revert) |
| **8** | `1:57–2:12` | `08_fairness_intent_1m57_2m12.mp4` | `Fairness 0.996 · intent in 38 ms · safe restore 1.8 s` | `chart_11` (`0.9962` + gamer trade-off note) -> `chart_13` (`0.038s` lease) -> `04_code_revoke_marks` + `chart_15` (`1.796s`) |
| **9** | `2:12–2:22` | `09_limits_2m12_2m22.mp4` | `Next gates: real traffic · real router` | `chart_17_d1_d2_classifier_gate.png` -> `slide09_limits.png` (`D2`, `S7`, `tc-eBPF` scope) |
| **10** | `2:22–2:30` | `10_close_2m22_2m30.mp4` | `HARP-QoS · Measure · Adapt · Verify · Revert` | Live Dark NOC scroll (`screenshots/13_dark_noc_console.png`) -> `slide10_close_logos.png` |

---

## 3. How to Stitch With Your Speaking / Facecam Video
1. **Recommended Picture-in-Picture (PiP) Placement:**
   - Crop your speaking video to a clean **16:9 or 1:1 rounded rectangle (`~340×192 px`)** in the **bottom-right corner just above the caption bar** (`x=1540..1880, y=775..967`) or **upper-right** during code scenes (`y=120..310`) so the bottom caption bar (`y=984..1054`) stays 100% readable.
   - Or cut fullscreen between your camera and our individual `video_output/parts/*.mp4` clips (`01`..`10`) whenever showing key slides (`Parts 2, 4, 6, 7, 8`).
2. **Audio Track Pacing (~155 WPM):**
   - Pause ~0.3 s after bold numbers (`252 ms`, `0.83 s`, `4.85 s`, `82%`, `4.1 s`, `0.996`, `38 ms`, `1.8 s`).
   - If you send your recorded `.mp4` / `.wav` back in chat, we can composite the final combined video (just authorize installing `imageio-ffmpeg` or `ffmpeg` if audio muxing is needed, since `OpenCV` writes video-only streams).
3. **Accuracy Guardrails Preserved Visually:**
   - Every network figure is clearly tagged `EMULATED` (never `on a real router`).
   - `82.1%` is explicitly labeled excess queue delay vs `cake-autorate` (`n=8`, `Holm p=0.03125`).
   - `S2b 3.54 ms` is explicitly contrasted against static CAKE `A1` (`136.66 ms`), noting vs `A2` tail correction was non-significant (`Holm p=0.586`).
   - `4.105 s` guard revert (`chart_08`) and `1.796 s` failsafe restore (`chart_15`) note single measured live runs alongside `n=8` (`S2`/`S3-lite`) aggregates.
