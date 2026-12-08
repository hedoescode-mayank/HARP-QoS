# 07 Verifier v2 + watchdog (code: verifier.py logic done; watchdog_proc.py todo)
Question answered: "are class SLOs still safe?" NOT "did the policy cause the improvement?" (causal effects come only
from randomized paired runs). Signals: CAKE per-tin pk_delay/av_delay/sp_delay/backlog/drops/ECN + call-shaped echo
canary in the same class. Probes for capacity stay best-effort.
Decisions: ACCEPT (5 s window, first 1 s ignored, SLOs hold, no confounder) | INCONCLUSIVE (load or flows change >30%
or >2: extend up to 2x) | REVERT (SLO breach >=3 s, rate bound violated, bulk floor <5% sustained) hold that change
type 30 s | FREEZE (>2 reverts/10 min): static known-good CAKE, dynamic off, alert.
Commit-confirm: every material change applied with a 10 s auto-revert timer held by the WATCHDOG process.
Watchdog: separate supervised process, 1 Hz heartbeat, 3 misses -> FAILSAFE (restore snapshot, B_safe, disable policy),
RECOVERY after N healthy beats.
Fault injection (must be run on testbed): F1 call in Bulk tin: detect <=3 s. F2 shaper at 2x capacity: revert <=5 s.
F3 TV starts: INCONCLUSIVE not REVERT. F4 repeated bad changes: FREEZE. Targets: 10/10 seeds, false reverts <=1/hr,
restore <=3 s, longest unshaped interval <=1 s.
