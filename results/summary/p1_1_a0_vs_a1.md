# P1-1: First Before/After Comparison — A0 vs A1 on S1-DL
**Provenance label:** `EMULATED` (`unshare-userns`, Linux `6.12.101+deb13-amd64`, 100/20 Mbps TBF + 20 ms RTT netem + 250 ms buffer, `harp_qos.loadgen` 4-stream TCP download + `ping -D -i 0.05`).

| Arm | Raw Folder | Idle p10 (ms) | Added p50 (ms) | Added p95 (ms) | Added p99 (ms) | Loss | 4-Stream TCP DL (Mbps) |
|---|---|---|---|---|---|---|---|
| A0 (`pfifo limit 1000p`) | `results/raw/s1dl_A0_seed1_20261208T191243` | 20.47 | 214.53 | 256.03 | 311.33 | 0.000% | 92.268 |
| A1 (`cake` 95/19 Mbit `diffserv4`) | `results/raw/s1dl_A1_seed1_20261208T191519` | 20.50 | 2.50 | 12.50 | 29.88 | 0.000% | 76.658 |

**Observed delta (A1 vs A0):** Call-probe added RTT dropped from `214.53 ms` -> `2.50 ms` (p50) and `311.33 ms` -> `29.88 ms` (p99, `-90.4%`) across 289–291 loaded samples per run, with balanced per-stream TCP rates `[19.24, 18.75, 19.34, 19.34]` Mbps.
