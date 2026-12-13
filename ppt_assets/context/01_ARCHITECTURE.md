# 01 Architecture and module contracts
Diagram: [docs/architecture.svg](architecture.svg)

Tiers: T1 UI/Analytics | T2 Data store | T3 User-space control plane | T4 Safety + experiment runner |
T5 Edge data plane (Linux router) | T6 Devices + emulated ISP. Planes: data, control, assurance.
Loops: capacity loop (changes total UL/DL rate) and policy loop (changes class/lease). A classifier error must
NEVER change link capacity. Arrows: teal = telemetry up, navy = config down, red = watchdog safe path.

| Module | Inputs -> Outputs | States / failure | Success evidence | Code |
|---|---|---|---|---|
| Telemetry | tc -s qdisc, counters, conntrack, probes -> timestamped samples | STALE, PROBE_DEGRADED; validity flags | every sample has source/direction/ts/validity | telemetry.py (state machine done; tc -s -j parser awaits P3-1 fixture) |
| Probes | >=20 pps over >=3 reflectors -> 100 ms RTT windows | invalid if too few reflectors or spread > max | rate/validity test on 3 loopback reflectors | probes.py (loopback tested) |
| Capacity v2 | RTT, load, goodput -> UL/DL rate | CALIBRATING/STEADY/ADAPT/DEGRADED/RECOVERY | S2 vs A2 | capacity.py (unit-tested) |
| Classifier + Features | flow metadata + 8-bin size/log-IAT histograms -> class+confidence+mark | UNKNOWN on abstain; correction TTL override | D2/D3 accuracy, CPU | classifier.py, features.py (B1 + mark glue tested) |
| Lease engine + API | HTTP Bearer (0600) + role, device, profile, ttl -> lease | ACTIVE/EXPIRED/CONFLICT (409), 429 rate limit | auth/TTL/restart/API loopback tests | lease.py, api.py (tested) |
| Enforcer | validated policy -> idempotent nft/tc, prior snapshot | APPLYING/ACTIVE/ROLLBACK; SafetyError outside harp_* | repeat apply + rollback + rate-only tests | enforcer.py, tcplan.py (mock-runner tested) |
| Verifier | SLOs, canaries, per-tin stats -> ACCEPT/INCONCLUSIVE/REVERT/FREEZE | confounders -> INCONCLUSIVE | F1-F4 + canary loopback tests | verifier.py, canary.py (tested) |
| Watchdog | 1 Hz heartbeat, commit-confirm, snapshot, B_safe -> safe restore | NORMAL/SUSPECT/FAILSAFE/RECOVERY, separate PID | SIGKILL + commit-confirm subprocess tests | verifier.WatchdogLogic, watchdog_proc.py (subprocess tested) |
| Runner | scenario+arm+seed -> raw run folder | idempotent reset, prereg-v1 guard | dry-run matrix + bash -n | scripts/run_matrix.sh, run_s1..s5.sh, judge_demo.sh |
| Dashboard/report | results/ store -> 10 panels, H1-H5 CIs, labels | PENDING if no files on disk | synthetic_* fixture HTML render tests | report.py, stats.py, templates/dashboard.html |

Data-plane path (C2): classify on forward path -> conntrack mark -> egress CAKE fwmark; ingress: restore mark
(tc ct -> ctinfo cpmark) -> IFB -> CAKE fwmark. Unknown/new inbound = best-effort. Wash untrusted ISP DSCP.
