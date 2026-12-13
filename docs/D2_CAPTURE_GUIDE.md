# D2 Real-Traffic Capture Guide (Section 7)

This guide defines the human-assisted real-world D2 dataset capture and privacy-preserving evaluation workflow.
Do **not** mix D2 packet capture with isolated testbed (`harp_*`) eBPF checks.

## 1. Where Should Capture Run?
Run capture on the **exact machine where Mayank actually opens Chrome (Google Meet), Firefox/Edge (YouTube 1080p), and PowerShell `curl.exe`**:
- **Recommended (Windows Laptop)**: Use `scripts\windows\d2_preflight.ps1` and `scripts\windows\d2_capture.ps1`.
- **Linux Host**: Only use `scripts/d2_preflight.py` and `scripts/d2_capture.py` on the machine actually running Meet/YouTube/curl **after** verifying `READY` (non-root capture permission granted cleanly via `usermod -aG wireshark <user>`).

## 2. Preflight (Required Before Any Session)
Never guess an interface. Pass the adapter name explicitly:

- **Windows PowerShell**:
  ```powershell
  Get-NetAdapter | Where-Object { $_.Status -eq 'Up' } | Format-Table Name, InterfaceDescription
  .\scripts\windows\d2_preflight.ps1 -InterfaceName "Wi-Fi"
  ```
- **Linux**:
  ```bash
  PYTHONPATH=src .venv/bin/python scripts/d2_preflight.py --iface enp0s3
  ```

Proceed to pilot capture **only** when preflight prints `Capture ready. Ab ye steps follow karo.`

## 3. Fast 30-Minute Pilot Sequence (S1–S4, M1, M2)
Each session runs for **300 seconds (5 minutes)** with `snaplen=80`, host-only BPF filter, 1s socket->process polling, and automated UTC markers:

| Session | Applications to Open (Separate Processes) | Close | Ground-Truth Label |
|---|---|---|---|
| **S1** | Google Chrome (Google Meet video call, camera + mic ON, 2nd participant present) | Firefox/Edge, curl, updates | `INTERACTIVE_REALTIME` |
| **S2** | Firefox or Edge (YouTube video locked to `1080p`) | Chrome/Meet, curl, updates | `STREAMING` |
| **S3** | PowerShell `curl.exe` downloading `https://ash-speed.hetzner.com/1GB.bin` (~1 GB public test file -> temp path) | Meet, YouTube, updates | `BULK` |
| **S4** | Ordinary web browsing (~1 tab/page every 15–20s) or OS/app updater | Meet, 1080p video, curl | `BEST_EFFORT` |
| **M1** | Chrome Google Meet **AND** PowerShell `curl.exe` download concurrently | Firefox/Edge | `MIXED` (per-socket split) |
| **M2** | Firefox/Edge YouTube 1080p **AND** PowerShell `curl.exe` download concurrently | Chrome Meet | `MIXED` (per-socket split) |

## 4. Unseen-App Holdout & Full Two-Day Dataset Gate (H5)
- After the pilot, run `--include-unseen` (`U1`: unseen video call such as Zoom/Teams/Jitsi; `U2`: unseen chat/stream/sync app). Keep `U1`/`U2` strictly as `UNKNOWN` holdout (never in training).
- Pilot data (`< 40` flows/class or `< 2` distinct capture days) is **insufficient** to claim H5/ML generalization. Target **>= 150 flows/class** across **>= 2 distinct UTC days** plus **>= 2 unseen apps**.

## 5. Privacy & Verified Cleanup
Run extraction after copying temporary sessions into `.tmp_d2_sessions`:
```bash
PYTHONPATH=src .venv/bin/python scripts/d2_extract_and_eval.py --sessions-dir .tmp_d2_sessions
```
- Only L2–L4 headers within `snaplen=80` are parsed; payload bytes are discarded immediately.
- Ambiguous flows (missing/conflicting process ownership) are dropped.
- Temporary `.pcapng`/`.pcap`, `sockets_1s.jsonl`, and raw IP metadata are deleted automatically after verifying the salted-hash JSONL feature file (`results/summary/d2_features_sanitized.jsonl`).
