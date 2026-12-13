# 02 What the judge (Round 2) wants, distilled. Source: docs/reference/HARP_QoS_Judge_Assessment_Round2.pdf
Plan scored 7.0/10; projected 8.5-9 with fixes; FINAL marks need MEASURED evidence. Keep honest labelling.
Criteria (brief): classification+link-estimation accuracy; reduction in interactive latency/jitter/loss; fairness
and no starvation; adaptation speed and stability; CPU overhead, reproducibility, clarity.
| ID | Judge finding | What must exist as evidence |
|---|---|---|
| C1 | Controller too slow vs cake-autorate | S2 down<=3 s, up<=30 s, excess delay <=110% of A2, same traces |
| C2 | Download intent impossible pre-NAT | ctinfo cpmark -> IFB path proven by per-tin counters (IPv4+IPv6), or post-NAT egress alt |
| C3 | Classifier evidence circular | D1 generator = tests only; D2 real consented metadata; D3 public; device-ID/port ablated |
| C4 | Verifier can't prove causation | SLO guardrails + canaries + INCONCLUSIVE on confounder; fault injection F1-F4 |
| M1 | Strawman baselines | arms A1s, A2s (same static marks); A0 root qdisc/buffer stated |
| M2 | Null scenarios | S1x (25/10, 2.5 Mbps call vs 8-flow backup), contended S3 |
| M3/M4 | Unfalsifiable targets | H1-H5 with arm, endpoint, direction, effect size, CI; satisfaction-Jain>=0.95, min host>=0.8 |
| M5 | Wrong flow measured | call-shaped echo canary in the call's own class; probes stay best-effort; cluster bootstrap on runs |
| M6 | Emulation fidelity | emulation card + calibration gate (A0 RTT = bytes*8/rate) |
| M7 | No hardware | one physical router-class device for CPU (SHOULD) |
| M8/M9 | Lease semantics; bulk floor | class-scoped default, roles, 409, 0600 token, monotonic expiry; floor = empirical SLO, HTB variant optional |
| M10 | Dashboard/diagram | six metric families; six tiers drawn |
| M11 | Scope/tuning leakage | MUST/SHOULD/COULD; seeds tuning 1-5, validation 6-10, test 101-110; freeze before test |
Judge's likely questions: see docs/reference final report section 18. Stop rule: do not say "HARP improves QoS"
unless H2's pre-registered comparison passes with effect size and CI; else report the null and the value of
safety/intent/assurance separately.
