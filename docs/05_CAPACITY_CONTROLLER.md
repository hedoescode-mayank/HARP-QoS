# 05 Capacity controller v2 (code: src/harp_qos/capacity.py)
Per direction. Window 100 ms; >=20 probes/s over >=3 reflectors. Baseline RTT = p10 of last 5 min, updated only
when load < 20% of R. e = median(RTT) - baseline. High if e > 20 ms (sweep {10,20,30} on tuning seeds) in 2 of 3
windows while active (saturated or load >= R_min, resolving the DL upstream-bottleneck case where arrival rate drops to C < R while RTT spikes).
Decrease: R_new = max(Rmin, max(0.5R, min(0.95R, 0.9*G90))), G90 = p90 goodput over last 5 windows; 200 ms refractory.
Also decrease if after 5 saturated windows p90 goodput < 99% of R (external cap). Drain guard (added in code): do not
decrease again on RTT alone when delivered goodput already ~= R (residual queue draining).
Increase: if load >= 90% R and e < 8 ms for 5 windows: R*(1+u); u = 2% doubling each 10 successes to 8%; reset on decrease.
Idle: hold when load < 50%; after 60 s without bloat drift toward R_base (every 20 s). STEADY (30 s stable, e<8):
<=3 changes/min cap in STEADY only. Probes invalid: hold; after 30 s saturated -> B_safe = max(Rmin, p10 recent STEADY).
**Open design item (resolve with research, log it):** how to measure DELIVERED goodput per direction. DL: arrival rate
at ingress shaper ~= capacity when saturated. UL: not directly visible at the router (use TCP ack-rate/ground-truth
only in testbed validation, and document the limitation). Do not paper over this.
Targets (H1): down <=3 s median to within 10% of R*=0.95C and STAY (2 s); up <=30 s to 90% of R*; excess delay <=110% of A2.
**Current evidence status:** only the SYNTHETIC model (src/harp_qos/synthetic.py) = 1.1 s down / 15.6 s up. That is
a logic check, not a result. Never quote it as measured.
