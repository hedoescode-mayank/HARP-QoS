# 04 Data plane (C2). Verified on Linux 6.12.101+deb13-amd64 / iproute2-6.15.0 / nftables 1.1.3.
Egress: `tc qdisc replace dev WAN root cake bandwidth UL diffserv4 dual-srchost nat fwmark 0xff wash`
Ingress: `clsact` on WAN; TWO `matchall` filters (`protocol ip pref 10` and `protocol ipv6 pref 11`) -> `action ct zone 0 pipe action ctinfo cpmark 0x000000ff pipe action mirred egress redirect dev ifb-wan`.
(**Critical kernel finding:** using `protocol all` captures ARP `0x0806` into `action ct`/`mirred`, breaking L2 resolution (`Destination Host Unreachable`); splitting `protocol ip` + `protocol ipv6` keeps ARP intact and preserves IPv4 + IPv6.)
IFB: `tc qdisc replace dev ifb-wan root cake bandwidth DL diffserv4 dual-dsthost nat ingress fwmark 0xff wash`.

## Verified Kernel Mark -> CAKE diffserv4 Tin Mapping (P2-1 + P2-2)
Tested with `fwmark 0xff` and `wash` on `r-wan` (egress) and `ifb-wan` (ingress via `nft ct mark set` -> `ctinfo cpmark`), IPv4 + IPv6:
| `fwmark` (`0xff`) | Tin Index | CAKE `diffserv4` Tin | Threshold | Notes |
|---|---|---|---|---|
| `0` | 1 | Best Effort | 100% | Default / `UNKNOWN` abstention (with `wash`) |
| `1` | 0 | Bulk | 6.25% | Background / bulk traffic |
| `2` | 1 | Best Effort | 100% | Explicit best-effort mark |
| `3` | 2 | Video | 50% | Streaming priority |
| `4` | 3 | Voice | 25% | Interactive realtime (call/game lease) |
| `>=5` | 1 | Best Effort | 100% | Out-of-range fallback verified on kernel |

Rate-only updates: `tc qdisc change` verified for CAKE bandwidth updates; `replace` for structural changes. Mark bits: reserve `0xff` mask, preserve unrelated bits.
