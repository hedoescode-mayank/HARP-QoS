# R11 (SHOULD): CAKE Parameter Ablations (`rtt`, `overhead`/`mpu`, `ack-filter`, `besteffort`) & OpenWrt SQM Boundary

**Provenance label:** `EMULATED (unshare-userns, Linux 6.12.101+deb13-amd64, exploratory seed 1, n=1 per variant, 25/10 Mbps S1x)`.

## 1. Observed CAKE Parameter Ablation (`tc-cake(8)` Knobs)
| Variant | UL / DL CAKE Options | Added p50 / p95 / p99 (ms) | Bulk DL (Mbps) | `ifb-wan` Drops | Raw Folder |
|---|---|---|---:|---:|---|
| `baseline_internet_rtt100` | UL: `diffserv4 dual-srchost nat fwmark 0xff wash`<br>DL: `diffserv4 dual-dsthost nat ingress fwmark 0xff wash` | -0.9 / 11.1 / **40.4** | 18.84 | 325 | `results/raw/r11_baseline_internet_rtt100_seed1_20261213T192418` |
| `rtt20_metro` | UL: `diffserv4 dual-srchost nat fwmark 0xff wash rtt 20ms`<br>DL: `diffserv4 dual-dsthost nat ingress fwmark 0xff wash rtt 20ms` | -2.3 / 7.8 / **26.0** | 18.24 | 621 | `results/raw/r11_rtt20_metro_seed1_20261213T192430` |
| `rtt300_oceanic` | UL: `diffserv4 dual-srchost nat fwmark 0xff wash oceanic`<br>DL: `diffserv4 dual-dsthost nat ingress fwmark 0xff wash oceanic` | 1.8 / 47.7 / **63.0** | 19.83 | 168 | `results/raw/r11_rtt300_oceanic_seed1_20261213T192443` |
| `overhead44_mpu84` | UL: `diffserv4 dual-srchost nat fwmark 0xff wash overhead 44 mpu 84`<br>DL: `diffserv4 dual-dsthost nat ingress fwmark 0xff wash overhead 44 mpu 84` | 1.2 / 16.6 / **54.5** | 18.34 | 348 | `results/raw/r11_overhead44_mpu84_seed1_20261213T192454` |
| `ack_filter` | UL: `diffserv4 dual-srchost nat fwmark 0xff wash ack-filter`<br>DL: `diffserv4 dual-dsthost nat ingress fwmark 0xff wash` | 0.5 / 7.3 / **13.4** | 19.47 | 348 | `results/raw/r11_ack_filter_seed1_20261213T192507` |
| `besteffort_rtt20` | UL: `besteffort dual-srchost nat fwmark 0xff wash rtt 20ms`<br>DL: `besteffort dual-dsthost nat ingress fwmark 0xff wash rtt 20ms` | -0.7 / 4.8 / **13.2** | 18.79 | 614 | `results/raw/r11_besteffort_rtt20_seed1_20261213T192520` |

## 2. Takeaways & OpenWrt SQM / `cake-autortt` Context (`docs/RESEARCH_LOG.md`)
- **RTT matching (`rtt 20ms` & `besteffort rtt 20ms`):** Tightening CAKE `rtt` from default `100ms` to `20ms` (matching actual `20ms` testbed RTT, analogous to dynamic `cake-autortt` heuristics) reduced `diffserv4` added p99 from `40.4 -> 26.0 ms` (`-35.6%`) and `besteffort rtt 20ms` (`piece_of_cake` squash-DSCP style) achieved `13.2 ms` p99 (`4.8 ms` p95).
- **Mismatch penalty (`oceanic` `300ms`):** Over-estimating RTT cut CoDel drops (`325 -> 168`) and inflated call p99 (`40.4 -> 63.0 ms`).
- **Upstream ACK thinning (`ack-filter`):** Enabling `ack-filter` on asymmetric `10 Mbps` UL raised DL bulk goodput (`18.84 -> 19.47 Mbps`) while lowering call added p99 (`40.4 -> 13.4 ms`).
- **OpenWrt SQM Production Boundary (`openwrt.org` SQM docs + practitioner context):** On real DSL/CMTS/FTTH hardware, OpenWrt SQM pairs CAKE with link-layer framing (`overhead 34` VDSL/PPPoE, `overhead 44 atm mpu 96` ADSL, `overhead 44 mpu 84` conservative Ethernet). Physical multi-core router CPU/IRQ pinning (`RPS/XPS`, `irqbalance`/`taskset`) for **`S7`** remains `BLOCKED` without external hardware (`docs/KNOWN_ISSUES.md`).
