# TASKS (acceptance = a command + an evidence file). Do in order within MUST. Update PROGRESS.md after each.
**P0-1 env:** human runs `scripts/00_check_env.sh` -> ALL PASS (else docs/11). Evidence: pasted output in log.
**P0-2 testbed:** `sudo scripts/testbed_up.sh`; `sudo ip netns exec harp_h1 ping -c3 10.0.2.2` ok. Fix script bugs found (log them).
**P0-3 calibration:** A0 + 4-stream download; loaded added RTT ~= buffer/rate. Evidence: results/raw/<run>/ + calibration note.
**P1-1 first before/after:** `sudo scripts/run_s1.sh A0 1` and `A1 1`; analyze with `python -m harp_qos.cli analyze-ping`; table in results/summary/.
**P2-1 tin mapping (kernel test):** pytest -m kernel; one UDP flow per mark, v4+v6, per-tin counters; write mapping into docs/04.
**P2-2 ingress ctinfo path:** download reply recovers class; else implement alt B and compare.
**P3-1 telemetry:** capture real `tc -s -j qdisc show dev ...` into tests/fixtures/, then parser + tests; STALE detection.
**P3-2 probes:** 3 reflectors in srv ns (extra IPs/ports), >=20 pps, 100 ms windows, validity.
**P3-3 capacity live:** run S2 trace (netem/tbf rate change via script at t=60/180) with capacity loop controlling `tc qdisc change`; also run
cake-autorate v3.2.1 (git clone, pin commit) on identical traces; tuning seeds only; table of down/up/overshoot/undershoot/excess delay.
**P4-1 enforcer:** snapshot (tc/nft), apply, verify, rollback on failed command; idempotent; measure glitch window of `change`.
**P4-2 static marks:** nft per-device marks (arms A1s/A2s). **P4-3 canary:** call-shaped UDP echo (30 fps bursts + 64 kbps/50 pps audio).
**P5-1 classifier->mark:** B1 verdict -> conntrack mark (class-scoped), UNKNOWN -> no mark. **P5-2 API:** implement api.py; lease -> mark ->
Voice-tin counters visibly rise; 409/auth/audit; token 0600.
**P6-1 watchdog:** separate process + commit-confirm; S5 `kill -9` restore <=3 s, unshaped <=1 s; F1-F4 runs with logs.
**P7-1 runner:** `scripts/run_matrix.sh` (arm x scenario x seed, randomized order, raw folders) + smoke mode (3 reps).
**P7-2 stats + pre-registration:** analysis plan file, `git tag prereg-v1`, SHA-256 recorded; then test seeds once.
**P8-1 dashboard/report; P8-2 judge demo.** **SHOULD/COULD:** see PROGRESS.md.
Rule: if a task cannot be completed truthfully, mark [!] with the reason; do not simulate it.
