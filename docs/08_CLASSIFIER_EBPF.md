# 08 Classifier + eBPF (code: classifier.py B1 done)
Order of work (do NOT start with eBPF): (1) deterministic B1 rules on flow metadata, wired to conntrack mark;
(2) user-space features from conntrack counters / tcpdump truncated at transport header (no payload on disk);
(3) tc-attached eBPF per-flow 8-bin packet-size + 8-bin log-IAT histograms per direction, user space reads every
500 ms; (4) ML only if gate passes. Classes: INTERACTIVE_REALTIME, STREAMING, BULK, BEST_EFFORT, UNKNOWN (valid abstention).
Data: D1 generator = unit tests/overhead ONLY (never accuracy). D2 real apps, consented, metadata only, ground truth
from endpoint process/socket, same device runs call+update+streaming. D3 public datasets with licence recorded.
Leakage: device-ID and port ablated from primary model; split by device, app version, day; hold out >=2 unseen apps.
Operating point: INTERACTIVE_REALTIME precision >=95% on validation (wrong boost costs more than missed boost).
Report coverage, risk-coverage, macro-F1, per-class P/R, confusion matrix, ECE, accuracy vs N (20/50/100 packets),
time-to-decision, QoE while UNKNOWN. Harm test: inject 10% bulk->interactive into S1x.
ML gate (H5): macro-F1 >= +5 pts over best deterministic, CI excludes 0, ECE <=0.05, extra CPU <=+1 pt, else deterministic ships.
eBPF learning path for the human: docs/HUMAN_GUIDE.md section "eBPF in plain words". bpf/ holds the program later.
