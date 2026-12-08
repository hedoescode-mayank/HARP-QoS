# 04 Data plane (C2). Commands in src/harp_qos/tcplan.py and scripts/arm_apply.sh are ILLUSTRATIVE.
Egress: `tc qdisc replace dev WAN root cake bandwidth UL diffserv4 dual-srchost nat fwmark 0xff wash`
Ingress: clsact on WAN; matchall -> [action ct zone Z] -> action ctinfo cpmark 0xff -> mirred egress redirect IFB;
IFB: `cake bandwidth DL diffserv4 dual-dsthost nat ingress fwmark 0xff wash`.
Why: WAN ingress tc hook runs BEFORE netfilter PREROUTING/NAT reversal, so LAN IPs are invisible there; the verdict
must be stored in conntrack at the LAN-originated flow and restored on the reply. `ctinfo` only copies from
conntrack; it does not look it up, hence the `ct` action (verify ordering/zone on this kernel; man tc-ctinfo, tc-ct).
**Mandatory first test (P2-1):** send one UDP flow per mark value, v4 and v6, read `tc -s qdisc` per-tin counters,
document the exact mark->tin mapping (and whether 0/1-based) for the pinned kernel. Do not hard-code before this.
Fallback (alternative B): shape download as egress on LAN-facing interface after NAT; compare S1 on both, keep the
simpler one that passes; router-originated traffic is not covered in B.
Rate-only updates: `tc qdisc change` (confirm it works for CAKE on this kernel; measure loss/glitch window);
`replace` for structural changes. Mark bits: reserve 0xff mask, preserve unrelated bits.
