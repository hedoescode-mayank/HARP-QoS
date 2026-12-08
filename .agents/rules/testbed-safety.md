---
description: Always on. Network/sudo safety and the single-operator testbed lock.
---
Set activation to ALWAYS ON in the Rules panel.
- tc/nft/ip changes only inside `ip netns exec harp_*`. NEVER on the host's eth0/wlan0 (the human may be on SSH or Wi-Fi).
- Run testbed scripts as `scripts/tb.sh scripts/<name>.sh ...` (flock). If it prints BUSY another agent owns the testbed: do not retry in a loop, do other work.
- Only the kernel-operator agent runs testbed scripts. Parallel workers do software-only tasks (no sudo, no kernel).
- Show every sudo command and why before running it; keep Antigravity terminal policy on review/strict for sudo.
- Teardown: `scripts/tb.sh scripts/testbed_down.sh`. No `rm -rf` outside results/raw/<run>.
