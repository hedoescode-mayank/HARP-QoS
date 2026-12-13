# Controller CPU & Memory Cost Report (Exploratory VM x86_64, n=5 seeds 1..5)
**Provenance label:** `EMULATED (unshare-userns, x86_64 Linux 6.12 VM — NOT physical OpenWrt ARM router CPU)`.

> Measured via Linux `getrusage(RUSAGE_CHILDREN)` across the `harp_qos.controller` process AND its child `tc change` / `nft flush` invocations during loaded `12 s` `S1x` (`25/10 Mbps`) runs.

| Arm | Description | Median Controller CPU % (1 core) | Median Peak RSS (MiB) | Median Added Call p99 (ms) | Median Bulk DL (Mbps) |
|---|---|---:|---:|---:|---:|
| A1 | Static CAKE (no userspace control loop) | 0.00% (0.00–0.00%) | 0.0 | 22.4 | 18.74 |
| A3 | Capacity v2 (`20 Hz` prober + `tc` shaper + bulk/voice marks) | 13.46% (13.11–13.68%) | 17.9 | 103.6 | 19.96 |
| A3b | Capacity v2 + `DoNoHarmGuard` dual-canary auto-revert | 13.79% (13.42–14.82%) | 18.4 | 90.4 | 19.30 |
