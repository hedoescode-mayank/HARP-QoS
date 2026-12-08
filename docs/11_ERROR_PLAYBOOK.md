# 11 Error playbook (check BEFORE guessing; add new entries as you learn)
| Symptom | Likely cause | Check / fix |
|---|---|---|
| `modprobe: FATAL: Module sch_cake not found` | kernel without CAKE (WSL2, container, minimal cloud kernel) | `zcat /proc/config.gz | grep CAKE`; use stock Debian/Ubuntu kernel in a VM |
| `Operation not permitted` on netns/tc | not root, or container | `sudo -v`; containers need privileges, prefer a VM |
| `RTNETLINK answers: Operation not supported` on `tc ... cake` | module not loaded in this netns context | `sudo modprobe sch_cake`; `lsmod | grep cake` |
| `Error: Specified qdisc kind is unknown` | missing module (ifb, netem, tbf) | modprobe; `apt install linux-modules-extra-$(uname -r)` |
| `Cannot find device "ifb-wan"` | ifb not created in the router netns | create inside `ip netns exec harp_rtr` |
| ping/iperf cannot reach srv | missing routes / ip_forward / NAT | `ip netns exec harp_rtr ip route; sysctl net.ipv4.ip_forward; nft list ruleset` |
| A0 loaded RTT far from buffer/rate | tbf burst/limit, netem limit, offloads, TSQ | docs/03 calibration; check `tc -s qdisc` drops on isp |
| tbf: `burst too small` / low throughput | burst < rate/HZ | raise burst (script computes rate/250*2) |
| `ctinfo`/`ct` action unknown | modules act_ctinfo/act_ct absent, iproute2 too old | modprobe; `tc -V`; research per docs/12, log result |
| Download mark never reaches IFB tin | ingress runs pre-NAT; ct zone/order wrong | tin-mapping test; try alternative B (post-NAT LAN egress) |
| Per-tin counters all in one tin | marks not applied/mask wrong; `fwmark` option missing | print marks with nft counters; read tc-cake man page |
| `iperf3: error - unable to connect` | server not started in srv ns / firewall | `ip netns exec harp_srv ss -ltn` |
| Python `ModuleNotFoundError: harp_qos` | not installed | `pip install -e .` or `PYTHONPATH=src` |
| pytest kernel tests skipped | missing root | run on testbed with sudo; never fake |
| Stack trace in controller | see log | RULES.md section 5: verbatim capture, one hypothesis, max 3 tries |
