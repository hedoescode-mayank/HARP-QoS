# 03 Testbed
Topology (scripts/testbed_up.sh): h1(call) h2(gamer) h3(bulk) --br-lan-- harp_rtr (HARP + CAKE + NAT) --
harp_isp (netem delay -> tbf rate/limit = emulated bottleneck) -- harp_srv (iperf3/reflectors).
Defaults: DL 100 / UL 20 Mbps, base RTT 20 ms, buffer 250 ms (bytes = rate/8*0.25: 3.125 MB DL, 625 kB UL).
Emulation card: scripts/emulation_card.sh -> saved in every run folder. Label every output EMULATED.
**Calibration gate (P0-3, before any QoS comparison):** A0, loaded added RTT must ~= buffer_bytes*8/rate (e.g. 250 ms
at the configured rate) within a predeclared few-% tolerance. If not, fix the emulator (tbf burst/limit, netem
limit, offloads) first. Record the tolerance in docs/RESEARCH_LOG.md before measuring.
Known sharp edges: TBF burst must exceed rate/HZ; netem `limit` too small drops; GRO/GSO/TSO change aggregation
(scripts disable them on testbed links, recorded); veth is not a real NIC; TCP small queues affect results.
Wired path only (no Wi-Fi claims). IPv6 addressing is NOT in the scripts yet (task P9-1; add ULA fd00::/64).
