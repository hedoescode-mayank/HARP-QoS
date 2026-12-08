# HUMAN GUIDE (for Mayank): how to drive Claude Code on this project
**Setup:** Debian/Ubuntu machine or VM with a normal kernel. `sudo scripts/01_install_deps.sh`, then `scripts/00_check_env.sh`.
Open a terminal in this folder, run `claude`. It reads CLAUDE.md -> RULES.md -> PROGRESS.md by itself. Then type `/next-task` repeatedly.
**You must:** approve `sudo` steps (read the command: it should only touch `harp_*` namespaces), paste errors if it asks, and
check every result file it cites. Ask it "show me the raw file behind that number".
**Understanding checklist before the judge sees you (explain each in 2 sentences):** bufferbloat; what CAKE does; why shaping below link
rate; what a tin is; why download marking needs conntrack+IFB; what the controller measures; what a lease is; why the verifier says
INCONCLUSIVE; what the watchdog protects; what is emulated.
**eBPF in plain words:** a tiny safe program the kernel runs on each packet; ours only COUNTS packet sizes and gaps into a small table that
Python reads. It never reads payload. It is the last task; the project works without it (rules-based classifier first).
**Red flags (stop and question Claude):** numbers with no file behind them, tests edited to pass, "simulated" results presented as measured,
commands touching your real network interface, `chmod 777`, skipped tests.
**Demo plan:** 1) A0 vs A1 vs A3 graph, 2) S2 rate drop live, 3) lease flips call into Voice tin (show `tc -s qdisc`), 4) `kill -9` controller ->
watchdog restores, 5) show PROGRESS.md/SLIDE_MAP honesty tags. Keep a recorded backup video.
