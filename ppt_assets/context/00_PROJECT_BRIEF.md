# 00 Project brief
**Thesis (falsifiable):** HARP-QoS is a policy and assurance layer AROUND Linux CAKE (not a new qdisc). We test
whether, versus (i) static CAKE+static per-device marks (A1s) and (ii) cake-autorate v3.2.1 + the same marks (A2s),
adding class-scoped temporary intent, confidence-gated metadata classification and verified bounded adaptation
lowers interactive tail latency in constrained residential scenarios without starving bulk. If A3 is
indistinguishable from A2s, we report that the value reduces to safety/assurance. Null results are acceptable.
**Capacity loop claim:** non-inferior to cake-autorate, NOT better.
**Non-claims:** no new AQM; no payload decryption; no perfect app identification; no Wi-Fi fix; no ISP-side
guarantees; CAKE tin thresholds are NOT reservations (5% bulk floor = empirical SLO, strict floor = A3-H HTB arm).
**Analogy for humans:** single-lane road (link), toll gate (router), traffic police (CAKE), manager (HARP).
**Case study constraints** (docs/reference/Case_Study_3...pdf): no decryption; Linux tc; IPv4+IPv6; rollback and
no starvation; classifier confidence + correction; licences; generated data + impairment settings included;
emulation labelled; no secrets in git; bounded, observable, reversible remediation.
