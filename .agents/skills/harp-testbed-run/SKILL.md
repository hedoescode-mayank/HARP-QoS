---
name: harp-testbed-run
description: Use when running or debugging the network namespace testbed, tc/CAKE arms, or scenario runs (S1..S7); enforces lock, safety and evidence capture.
---
1. `scripts/tb.sh scripts/00_check_env.sh` then `scripts/tb.sh scripts/testbed_up.sh` (human approves sudo). 2. Apply arm: `scripts/tb.sh scripts/arm_apply.sh A1`.
3. Run scenario: `scripts/tb.sh scripts/run_s1.sh A1 <seed>`; raw output lands in results/raw/. 4. Analyze with `python -m harp_qos.cli analyze-ping`.
5. Teardown with testbed_down.sh. Calibrate (A0 RTT = buffer bytes*8/rate) before any comparison. Log script bugs in docs/KNOWN_ISSUES.md. Label results EMULATED.
