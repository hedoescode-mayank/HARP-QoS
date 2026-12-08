# 01 Architecture and module contracts
Tiers: T1 UI/Analytics | T2 Data store | T3 User-space control plane | T4 Safety + experiment runner |
T5 Edge data plane (Linux router) | T6 Devices + emulated ISP. Planes: data, control, assurance.
Loops: capacity loop (changes total UL/DL rate) and policy loop (changes class/lease). A classifier error must
NEVER change link capacity. Arrows: teal = telemetry up, navy = config down, red = watchdog safe path.
| Module | Inputs -> Outputs | States / failure | Success evidence | Code |
|---|---|---|---|---|
| Telemetry | tc -s qdisc, counters, conntrack, probes -> timestamped samples | STALE, PROBE_DEGRADED; validity flags | every sample has source/direction/ts/validity | telemetry.py (todo) |
| Probes | >=20 pps over >=3 reflectors -> 100 ms RTT windows | invalid if too few reflectors | rate/validity test | probes.py (todo) |
| Capacity v2 | RTT, load, goodput -> UL/DL rate | CALIBRATING/STEADY/ADAPT/DEGRADED/RECOVERY | S2 vs A2 | capacity.py (done, SIL-tested) |
| Classifier | flow metadata -> class+confidence+reason | UNKNOWN on abstain | D2/D3 accuracy, CPU | classifier.py (B1 done) |
| Lease engine | role, device, profile, ttl -> lease | ACTIVE/EXPIRED/CONFLICT | auth/TTL/restart tests | lease.py (done) |
| Enforcer | validated policy -> idempotent nft/tc, prior snapshot | APPLYING/ACTIVE/ROLLBACK | repeat apply stable | enforcer.py (todo), tcplan.py (done) |
| Verifier | SLOs, canaries, per-tin stats -> ACCEPT/INCONCLUSIVE/REVERT/FREEZE | confounders -> INCONCLUSIVE | F1-F4 | verifier.py (logic done) |
| Watchdog | 1 Hz heartbeat, commit-confirm, snapshot, B_safe | NORMAL/SUSPECT/FAILSAFE/RECOVERY, separate process | S5 kill -9 <= 3 s | verifier.WatchdogLogic (done), watchdog_proc.py (todo) |
| Runner | scenario+arm+seed -> raw run folder | idempotent reset | one-command demo | scripts/ (partial) |
| Dashboard/report | store -> 6 metric families, CIs | labelled EMULATED | P8 | todo |
Data-plane path (C2): classify on forward path -> conntrack mark -> egress CAKE fwmark; ingress: restore mark
(ctinfo cpmark) -> IFB -> CAKE fwmark. Unknown/new inbound = best-effort. Wash untrusted ISP DSCP.
