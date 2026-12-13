# HARP-QoS: The Complete Engineering Field Manual (`olinOne.md`)

**A Ground-Up Technical Book on Adaptive Linux QoS, Kernel Traffic Control, Policy Assurance, and Reproducible Network Experimentation**

> *Target audience:* Junior systems/network engineers joining the **HARP-QoS** project (TELIPORT Case Study 3: *Adaptive QoS Engine for Mixed Home Broadband Traffic*).
> *Goal:* After reading this manual from cover to cover, you should understand **every concept, every Linux kernel hook, every mathematical formula, every Python module, every bash script, every bug we encountered, and every measured number** in this repository—and be able to explain or defend any design choice to a senior systems judge.

---

## Preface: How This Book Works and Our Honesty Pact

Software networking projects fail for two classic reasons: either the code works on paper ("slidesware") and collapses when packets hit a real Linux kernel, or the team hides failed experiments and invents optimistic numbers. **HARP-QoS** was designed from day one to avoid both traps.

Before you read a single line of Python or `tc`, memorize the **Three Evidence Labels** enforced across this entire repository ([docs/CLAIMS_VS_EVIDENCE.md](docs/CLAIMS_VS_EVIDENCE.md)):

1. **`SYNTHETIC`** — Output from a pure mathematical or software-in-the-loop (SIL) queue model (such as [src/harp_qos/synthetic.py](src/harp_qos/synthetic.py)). Useful for checking control-loop logic in milliseconds, **never** reported as network performance.
2. **`EMULATED`** — Output measured from real Linux kernel sockets, real TCP/UDP congestion control, real `sch_cake`, `sch_netem`, `sch_tbf`, `ifb`, `act_ctinfo`, and `nftables` executing inside isolated Linux network namespaces (`unshare -r -m -n` or `ip netns`). Every raw file lives untouched under `results/raw/<run>/`.
3. **`PHYSICAL DEVICE, EMULATED ISP`** — Output measured on real two-NIC router hardware (e.g., Raspberry Pi or x86 gateway) connected to an emulated ISP bottleneck (`SHOULD` tier task `P9-3`, not yet executed).

**The One-Sentence Thesis of HARP-QoS:**
> HARP-QoS is **not** a new queue discipline; it is a **verified policy, intent, and safety assurance layer *around* Linux CAKE** that tests whether adding temporary class-scoped user intent, confidence-gated metadata classification, and SLO-verified bounded adaptation reduces interactive tail latency under contention without starving bulk transfers.

---

# PART I — THE PROBLEM & FIRST PRINCIPLES

---

## Chapter 1: Why Fast Internet Still Feels Broken (Bufferbloat Explained)

Imagine you just bought a 100 Mbps fiber or cable internet plan. You start downloading a 10 GB Linux ISO image. The download flies at 95 Mbps. At the exact same moment, you join a Zoom or Google Meet call, or launch a multiplayer game. Suddenly, your voice breaks up, your video freezes, and your game ping spikes from **20 ms** to **300+ ms**.

A junior engineer's first instinct is usually: *"Maybe 100 Mbps isn't enough bandwidth!"*
That instinct is **wrong**. Your video call only needs **2.5 Mbps**, and your game needs less than **0.1 Mbps** (100 kbps). You have 97 Mbps to spare—yet your packets are delayed by 300 ms. Why?

### 1.1 The Analogy: Road, Toll Gate, Traffic Police, and Manager

From [docs/00_PROJECT_BRIEF.md](docs/00_PROJECT_BRIEF.md), keep this four-part mental model in your head for the rest of the book:

| Real-World Analogy | Networking Equivalent | What It Actually Does |
|---|---|---|
| **Single-lane road** | The **WAN Link** (ISP bottleneck) | Has a fixed physical capacity $C$ (say, 100 Mbps down / 20 Mbps up) and a base travel time (propagation RTT, say 20 ms). |
| **Toll gate** | Your **Home Router** (`harp_rtr`) | Every packet entering or leaving the house passes through this choke point. |
| **Traffic police** | **Linux CAKE** (`sch_cake`) | A smart Queue Discipline (`qdisc`) that sorts packets into lanes (tins), isolates noisy neighbors (hosts/flows), and drops/marks packets early before queues swell. |
| **Operations manager** | **HARP-QoS** (User-space control plane) | Watches link speed and delay, adjusts the toll-gate speed limit ($R$), enforces temporary VIP passes (Intent Leases), checks safety SLOs, and keeps a backup manager (Watchdog) ready to take over if the main manager crashes. |

### 1.2 What Is Bufferbloat?

When your ISP's modem or router has an oversized FIFO (**First-In, First-Out**) packet queue—say, 250 ms or even 1,000 ms worth of buffer memory—and a greedy bulk TCP download fills the pipe:

1. **TCP's nature is to probe upward until something drops.** TCP Cubic (Linux's default congestion control) keeps increasing its congestion window (`cwnd`) even after the 100 Mbps pipe is 100% full.
2. **Extra packets don't speed up delivery; they just sit in the ISP's buffer.** At 100 Mbps, a 250 ms buffer holds:
   $$\text{buffer\_bytes} = \frac{100 \times 10^6\text{ bits/s}}{8\text{ bits/byte}} \times 0.250\text{ s} = 3,125,000\text{ bytes} \approx 3.125\text{ MB}$$
3. **Every small call packet gets stuck at the back of that 3.125 MB line.** Even though a voice packet is only 160 bytes, it must wait behind 3.1 MB of ISO download chunks.
4. **Result:** Your real-world **added RTT (Round-Trip Time)** equals $\text{buffer\_bytes} \times 8 / C = 250\text{ ms}$!

We actually measured this exact physics on the HARP-QoS testbed in task **P0-3** ([results/raw/s1dl_A0_seed1_20261208T191243](results/raw/)):
- **Idle baseline RTT (`p10`):** `20.47 ms`
- **4-stream TCP download (`A0`, unmanaged `pfifo limit 1000p`):** `92.268 Mbps`
- **Loaded added RTT (`p50 / p95 / p99`):** **`214.53 ms / 256.03 ms / 311.33 ms`**

That single measurement proves our testbed obeys queuing theory: **throughput looked great (`92.3 Mbps`), yet interactive latency exploded by more than 15×!**

### 1.3 Why Shaping *Below* Line Rate Moves the Bottleneck Home

You cannot reprogram your ISP's CMTS, DSLAM, or ONT queue inside their network. So how does a home router stop ISP bufferbloat?

**You artificially become the bottleneck on purpose—just slightly slower than the ISP!**

If the true ISP link is $C = 100\text{ Mbps}$, and your router shapes traffic at:
$$R^* = 0.95 \times C = 95\text{ Mbps}$$
then:
1. Packets leave your router at at most $95\text{ Mbps}$.
2. Because $95 < 100$, the ISP's 3.1 MB buffer **drains empty and stays empty**.
3. The queue now lives *inside your own Linux router*, where **CAKE** controls it using smart scheduling and AQM (**Active Queue Management**), keeping interactive delay around **2–15 ms** instead of **250+ ms**.

> **Wait—what about downloads?** Your router only sits at the *exit* of the ISP link for download packets; they already crossed the ISP link to reach you! How can shaping on your router stop ISP download bloat?
> By shaping on an **IFB (Intermediate Functional Block)** virtual interface (`ifb-wan`), your router drops or ECN-marks download packets slightly early when download rate approaches $0.95 C$. Because TCP receivers stop ACKing dropped packets (or echo ECN Congestion Experienced flags), the remote TCP server slows down below $C$, draining the ISP's downstream queue! (Note an honest limitation from [docs/00_PROJECT_BRIEF.md](docs/00_PROJECT_BRIEF.md) and Final Submission §12.3: unresponsive UDP floods that ignore packet drops cannot be slowed upstream by IFB.)

---

## Chapter 2: Linux CAKE & DiffServ4 Without the Mystery

**CAKE (Common Applications Kept Enhanced)** is a mature Linux kernel queue discipline (`sch_cake`) built by the Bufferbloat community (Jonathan Morton, Toke Høiland-Jørgensen, et al.). HARP-QoS uses CAKE as its **data-plane engine**. Let's decode every single option in our verified CAKE commands from [docs/04_DATAPLANE.md](docs/04_DATAPLANE.md):

```bash
# WAN Egress (Upload)
tc qdisc replace dev r-wan root cake bandwidth 19mbit diffserv4 dual-srchost nat fwmark 0xff wash

# IFB Ingress (Download)
tc qdisc replace dev ifb-wan root cake bandwidth 95mbit diffserv4 dual-dsthost nat ingress fwmark 0xff wash
```

Let's unpack every single keyword:

1. **`bandwidth 19mbit` / `95mbit`**: Sets CAKE's deficit-mode shaper rate. Unlike `tbf` (Token Bucket Filter), CAKE does not build an artificial initial burst bucket; it paces packets smoothly.
2. **`diffserv4`**: Splits traffic into **four priority lanes called "tins"**:

   | Tin Index | Tin Name | Priority-Sharing Threshold | Typical Traffic |
   |---|---|---|---|
   | `0` | **Bulk** | `6.25%` of shaper rate | Cloud backups, OS updates, large ISO downloads |
   | `1` | **Best Effort** | `100%` of shaper rate | General web, unclassified flows, `UNKNOWN` abstentions |
   | `2` | **Video** | `50%` of shaper rate | Adaptive bitrate (ABR) video streaming |
   | `3` | **Voice** | `25%` of shaper rate | Interactive voice/video calls, low-latency game packets |

   **CRITICAL MISCONCEPTION TO AVOID (Judge Finding M9):**
   A CAKE tin threshold (like Voice = `25%` or Bulk = `6.25%`) is **NOT** a hard bandwidth cap and **NOT** a hard HTB-style minimum-rate guarantee!
   - Below its threshold (`< 25%` of $R$ for Voice), packets in that tin get **strict priority** over lower tins.
   - Above its threshold (`> 25%` of $R$), the tin **demotes into normal weighted bandwidth-sharing** so a runaway "Voice" flood cannot starve the rest of the household!
   - Conversely, CAKE alone does **not** mathematically guarantee Bulk gets `>= 5%` if multiple higher-priority tins consume everything below their thresholds; in CAKE-only mode, HARP enforces the `5%` bulk floor as an **empirical SLO** (admitting bounded leases and revoking them if bulk drops below 5%). A strict mathematical guarantee requires an HTB parent class (`A3-H`, `COULD` tier).

3. **`dual-srchost` / `dual-dsthost` + `nat`**:
   - Without host isolation, a user opening **8 parallel TCP streams** (`iperf3 -P 8` or `loadgen --streams 8`) gets **8× more bandwidth** than a user with 1 flow!
   - Even plain flow isolation (`sfq` / `fq_codel`) only isolates *flows*, not *devices*.
   - **`dual-srchost`** (on upload) hashes by **source LAN IP** first, then per-flow inside each host. **`dual-dsthost`** (on download) hashes by **destination LAN IP** first, then per-flow.
   - **`nat`** tells CAKE to look into Linux **conntrack** so even after Source NAT (`masquerade`) hides LAN IPs behind the router's single WAN IP, CAKE still sees the true internal device (`192.168.10.11` vs `192.168.10.13`)!
   - *(Judge Finding `m1`: Never silently use `triple-isolate` when you claim source/dest fairness—be explicit: `dual-srchost` on UL, `dual-dsthost` on DL!)*

4. **`ingress`**: Tells CAKE on `ifb-wan` to count *dropped* packets toward its shaper budget, because dropped download packets have already consumed ISP airtime/wire capacity before reaching your router.

5. **`wash`**: Zeroes out untrusted DSCP bits coming from the ISP or LAN apps so an external server or buggy app cannot mark bulk downloads as `EF` (Expedited Forwarding) and hijack your Voice tin (**Judge Finding `m5`**).

6. **`fwmark 0xff`**: Instructs CAKE to ignore DSCP and instead read the **bottom 8 bits (`0x000000ff`) of the kernel's `skb->mark` (firewall mark)** to pick the tin! *(Why `fwmark` instead of rewriting DSCP? Because rewriting DSCP leaks internal household policy onto the public internet, whereas `fwmark` is purely local inside the router's RAM.)*

7. **COBALT AQM inside every tin**: Inside each tin, CAKE runs **COBALT** (Codel + BLUE Active Queue Management). It measures **sojourn time** (how long each packet actually waited in the queue) and drops or ECN-marks packets once sojourn delay stays above `target` (typically `5 ms` in Best Effort/Video/Voice) for an `interval` (`100 ms`).

---

## Chapter 3: Why Senior Judges Reject Naive QoS Plans (`C1`–`C4` & `M1`–`M11`)

Before any code in this repository was written, a technical proposal underwent two rounds of tough judge review ([docs/reference/HARP_QoS_Judge_Assessment_Round2.pdf](docs/reference/HARP_QoS_Judge_Assessment_Round2.pdf) and [docs/02_JUDGE_REQUIREMENTS.md](docs/02_JUDGE_REQUIREMENTS.md)). Round 2 scored the plan **7.0/10** and listed **4 Critical defects (`C1`–`C4`)** and **11 Major findings (`M1`–`M11`)**. Understanding those findings explains *why* HARP-QoS looks the way it does:

| Finding | What Went Wrong in Naive QoS | How HARP-QoS Fixed It |
|---|---|---|
| **C1: Capacity math contradiction** | A naive `-5%` per step needs $\ln(0.22)/\ln(0.95) \approx 30$ steps to drop `100 -> 20 Mbps` (too slow for a `<= 3 s` target, slower than `cake-autorate`!). | **Capacity Controller v2**: Goodput-informed multiplicative drop ($R_{\text{new}} = \max(R_{\min}, \max(0.5 R, \min(0.95 R, 0.90 G_{90})))$) converges in 3 steps (`~0.74 s` measured!), paired with accelerating additive increase and a `STEADY`-only change cap. Claim is **non-inferiority** to `cake-autorate v3.2.1`, not superiority. |
| **C2: Download intent broken pre-NAT** | `tc ingress` on WAN runs **before** Netfilter `PREROUTING` NAT reversal, so downloaded packets carry the router's public IP—LAN IPs and `nftables` post-routing marks don't exist yet! | Classify LAN-originated flow on forward path -> save verdict in **conntrack mark** -> on WAN ingress run `tc action ct` + `tc action ctinfo cpmark 0xff` -> `mirred` redirect to `ifb-wan` -> CAKE `fwmark 0xff`. |
| **C3: Circular classifier evaluation** | Testing an ML classifier on packets from your own synthetic generator—or using `device_id` when each namespace runs only 1 app—gives fake 100% accuracy. | Synthetic generator `D1` is strictly for unit tests & overhead; device-ID and port are **ablated** from `classify()`; `UNKNOWN` safely abstains to Best Effort; ML ships **only** if `H5` gate passes (`+5` pts Macro-F1, `ECE <= 0.05`, `CPU <= +1 pt`). |
| **C4: Verifier cannot prove causality** | If RTT jumps right after a policy change on a live link, maybe a TV just started streaming (`confounder`)! Calling it "policy caused improvement" is false science. | Runtime **Verifier v2** only checks *"are class SLOs still safe?"* (`ACCEPT` / `INCONCLUSIVE` on confounder / `REVERT` / `FREEZE`). Causal claims come strictly from **randomized paired runs** (`S1x`, `S2`, `S4`, `S5`) with cluster bootstrap CIs and Wilcoxon tests. |
| **M1: Strawman baselines** | Comparing "HARP with marks" against "plain CAKE with no marks" proves marks help, not HARP. | Mandatory **A1s** (static CAKE + static per-device marks) and **A2s** (`cake-autorate v3.2.1` + the *exact same* static marks) baselines! |
| **M4: Raw Jain hides starvation** | With 8 equal hosts where 1 host gets `0 Mbps` (total starvation!), raw Jain index $= 7^2 / (8 \times 7) = 0.875$—which falsely passes a `>= 0.85` target! | Use **max-min demand-normalized satisfaction** $s_i = \min(1, g_i / x_i^*)$, require **Satisfaction-Jain $\ge 0.95$**, **every host $s_i \ge 0.80$**, and **$\min/\max \ge 0.95$**. |

---

# PART II — ARCHITECTURE & THE LINUX DATA PLANE

---

## Chapter 4: Six Tiers, Three Planes, Two Control Loops

Open [docs/architecture.svg](docs/architecture.svg) and [docs/01_ARCHITECTURE.md](docs/01_ARCHITECTURE.md). Every piece of HARP-QoS fits into a **6-tier**, **3-plane**, **2-loop** architecture:

```
┌───────────────────────────────────────────────────────────────────────────┐
│ T1 · UI & Analytics (Assurance / User Plane)                              │
│   Dashboard (report.py) · Intent API (api.py) · Stats/H1-H5 (stats.py)    │
├───────────────────────────────────────────────────────────────────────────┤
│ T2 · Data Store & Artifacts (Assurance Plane)                             │
│   1 Hz Telemetry · Lease Audit JSONL · results/raw/<run>/ · EmulationCard │
├──────────────────────────────────────────────┬────────────────────────────┤
│ T3 · Control Plane (User Space)              │ T4 · Safety & Runner       │
│  [Loop 1: Capacity]  Telemetry+Probes -> Cap │  Watchdog (separate PID)   │
│  [Loop 2: Policy]    Classifier+Leases -> Enf│  1Hz heartbeat · 10s conf. │
│  [Assurance]         SLO Verifier v2         │  B_safe · Matrix Runner    │
├──────────────────────────────────────────────┴────────────────────────────┤
│ T5 · Edge Data Plane (Linux Router Namespace: harp_rtr)                   │
│   nftables + conntrack mark · WAN Egress CAKE · ctinfo -> IFB Ingress CAKE│
├───────────────────────────────────────────────────────────────────────────┤
│ T6 · Devices & Emulated ISP Network (harp_h1..h3, harp_isp, harp_srv)     │
│   br-lan · h1(Call) h2(Gamer) h3(Bulk) · netem+tbf ISP · Reflectors/Load  │
└───────────────────────────────────────────────────────────────────────────┘
```

### 4.1 Why Two Separated Control Loops?

This is a golden rule of control systems engineering:
1. **Loop 1 (Capacity Loop):** Reads probe RTT + achieved load/goodput -> sets total `UL` and `DL` bandwidth limits on CAKE via `tc qdisc change`.
2. **Loop 2 (Policy Loop):** Reads flow metadata + user Intent Leases -> sets per-flow/per-class `ct mark` / `fwmark` via `nftables`.

**Separation invariant:** *A classifier mistake (`BULK` mislabeled as `INTERACTIVE_REALTIME`) must NEVER change the router's total link capacity estimate!* If policy could corrupt capacity, a single misclassified backup could trick the router into thinking the ISP shrank to 2 Mbps and throttle the entire house.

### 4.2 Module Contracts Summary

Every module in `src/harp_qos/` obeys an explicit **Inputs -> Outputs / States / Failure Handling / Acceptance Evidence** contract ([docs/01_ARCHITECTURE.md](docs/01_ARCHITECTURE.md)):

| Module | File | Responsibility | Pure Logic vs I/O |
|---|---|---|---|
| **Telemetry** | [telemetry.py](src/harp_qos/telemetry.py) | Parses real `tc -s -j` JSON; tracks counter staleness (`OK`, `STALE`, `PROBE_DEGRADED`) | Pure state machine + parser |
| **Probes** | [probes.py](src/harp_qos/probes.py) | `>=20 Hz` across `>=3` UDP reflectors in `100 ms` windows; flags outages | Persistent non-blocking UDP sockets |
| **Capacity v2** | [capacity.py](src/harp_qos/capacity.py) | `CALIBRATING / ADAPT / STEADY / DEGRADED / RECOVERY` per direction | 100% pure logic (zero I/O) |
| **Classifier & Features** | [classifier.py](src/harp_qos/classifier.py), [features.py](src/harp_qos/features.py) | B1 metadata heuristics, `UNKNOWN` abstention, 8-bin size/log-IAT histograms, lease mark resolution | 100% pure logic |
| **Lease Engine & API** | [lease.py](src/harp_qos/lease.py), [api.py](src/harp_qos/api.py) | Monotonic/wall-clock TTLs, RBAC, `409` conflicts, `0600` token FastAPI surface | `FakeClock` injectable |
| **Enforcer & Plan** | [tcplan.py](src/harp_qos/tcplan.py), [enforcer.py](src/harp_qos/enforcer.py) | `harp_*` netns safety guard, `tc`/`nft` snapshot, atomic apply/rollback, `tc change` | `CommandRunner` protocol |
| **Verifier & Watchdog** | [verifier.py](src/harp_qos/verifier.py), [watchdog_proc.py](src/harp_qos/watchdog_proc.py) | `ACCEPT/INCONCLUSIVE/REVERT/FREEZE`; separate PID 1 Hz heartbeat + 10 s commit-confirm + `B_safe` | Subprocess-tested (`SIGKILL`) |
| **Canary & Controller** | [canary.py](src/harp_qos/canary.py), [controller.py](src/harp_qos/controller.py) | 30 fps video + 50 pps audio UDP echo canary; 100 ms closed-loop orchestrator | Real sockets + netlink counters |
| **Analysis, Stats, Report** | [analysis.py](src/harp_qos/analysis.py), [stats.py](src/harp_qos/stats.py), [report.py](src/harp_qos/report.py) | Ping parser, satisfaction-Jain, exact Wilcoxon, Holm-Bonferroni, cluster bootstrap, HTML dashboard | Reads `results/` only |

---

## Chapter 5: The Pre-NAT Download Trap & How `ct + ctinfo + IFB` Solves It

This is one of the deepest Linux networking parts of the entire project—and a favorite judge interview topic (**C2**). Let's trace a packet step-by-step.

### 5.1 Why Download Classification Is Hard on a NAT Router

Suppose `harp_h1` (`192.168.10.11`, our work laptop on a call) sends a UDP packet to server `harp_srv` (`10.0.2.2:5500`):

1. **Upload (Forward path, `harp_h1 -> harp_rtr -> r-wan`):**
   - When the packet enters `harp_rtr` from `br-lan`, its source IP is `192.168.10.11`.
   - `nftables` (`hook forward`) sees `ip saddr 192.168.10.11`, checks the active Voice lease, and marks both the packet (`meta mark set 4`) and the Linux connection-tracking table (**conntrack**: `ct mark set 4`).
   - Next, `postrouting` NAT (`masquerade`) rewrites the packet's source IP from `192.168.10.11` to `10.0.1.2` (the router's public WAN IP).
   - Finally, **egress CAKE** on `r-wan` inspects `fwmark 0xff`, sees `4`, and puts the packet into the **Voice tin (`3`)**! Upload works easily.

2. **Download (Reply path, `harp_srv -> harp_isp -> r-wan ingress`):**
   - Now `10.0.2.2` sends the reply back to `10.0.1.2`!
   - Where must download shaping (`ifb-wan`) attach? On **`r-wan` ingress** (`clsact` hook)—the very first point a packet enters the router!
   - **THE TRAP:** Linux `tc ingress` runs **BEFORE** Netfilter `PREROUTING`! At `r-wan` ingress:
     - The destination IP is still **`10.0.1.2`** (the router's WAN IP), **NOT** `192.168.10.11`!
     - `nftables` hasn't run on this reply packet yet!
     - Conntrack hasn't even been looked up on the `skb` yet!

### 5.2 The Exact Kernel Pipeline (`tc ct` -> `ctinfo cpmark` -> `mirred` -> `IFB`)

How do we recover `192.168.10.11`'s Voice mark `4` at `r-wan` ingress *before* NAT reversal?
With a 3-action `tc` pipeline inside [src/harp_qos/tcplan.py](src/harp_qos/tcplan.py) and [scripts/arm_apply.sh](scripts/arm_apply.sh):

```text
Packet arrives on r-wan ingress (dst = 10.0.1.2, pre-NAT)
   │
   ▼  [1] action ct zone 0 pipe
      Looks up the 5-tuple in the kernel conntrack table and attaches ct metadata to skb
   │
   ▼  [2] action ctinfo cpmark 0x000000ff pipe
      Copies the saved lower-8-bit conntrack mark (4) into skb->mark!
      (NOTE from man tc-ctinfo: ctinfo only COPIES from conntrack; it cannot do the lookup!)
   │
   ▼  [3] action mirred egress redirect dev ifb-wan
      Steals the packet and injects it into virtual interface ifb-wan
   │
   ▼  [4] ifb-wan root CAKE (diffserv4 dual-dsthost nat ingress fwmark 0xff wash)
      Reads skb->mark == 4 -> places packet into VOICE tin!
      Also uses `nat` + `dual-dsthost` to isolate per-LAN-host fairness!
```

### 5.3 Real Kernel Bug #1 We Caught: `protocol all` Breaks ARP!

When we first ran `scripts/arm_apply.sh A1` on the real Debian `6.12.101` kernel in **P1-1**, `ping` immediately failed with:
`From 10.0.1.2 icmp_seq=1 Destination Host Unreachable`
And `tc -s qdisc show dev r-wan` showed `qdisc clsact ... dropped 6`!

**Why?**
Because `tc filter ... ingress protocol all matchall` matched **ARP (`0x0806`)** packets as well as IP packets! Passing ARP into `action ct` / `mirred` prevented `harp_rtr` from resolving `10.0.1.1`'s MAC address on `r-wan`!

**The Verified Fix:** Split the single `protocol all` filter into **two explicit protocol filters** ([docs/KNOWN_ISSUES.md](docs/KNOWN_ISSUES.md), [docs/04_DATAPLANE.md](docs/04_DATAPLANE.md)):
```bash
tc filter replace dev r-wan ingress protocol ip   pref 10 matchall action ct zone 0 pipe action ctinfo cpmark 0x000000ff pipe action mirred egress redirect dev ifb-wan
tc filter replace dev r-wan ingress protocol ipv6 pref 11 matchall action ct zone 0 pipe action ctinfo cpmark 0x000000ff pipe action mirred egress redirect dev ifb-wan
```
ARP (`0x0806`) passes straight to the kernel stack untouched, while **both IPv4 and IPv6** traffic traverse `ct -> ctinfo -> ifb-wan` with **0 drops**!

### 5.4 Verified Kernel Tin Mapping (`P2-1` + `P2-2`)

From `man tc-cake`, `fwmark MASK` right-shifts the masked mark by trailing zeros and uses it as the tin number—and warns you never to assume 0-based vs 1-based without testing! We ran `pytest -m kernel` ([tests/test_kernel_dataplane.py](tests/test_kernel_dataplane.py)) on `6.12.101` for IPv4 + IPv6:

| `fwmark` (`0xff`) | Kernel Tin Index | CAKE `diffserv4` Tin | Verified Delta (`+10` pkts sent) |
|---|---|---|---|
| `0` | `1` | **Best Effort** | Default / `UNKNOWN` fallback (with `wash`) |
| `1` | `0` | **Bulk** | `+10` in `bulk` on both `r-wan` and `ifb-wan` |
| `2` | `1` | **Best Effort** | `+10` in `best_effort` on both `r-wan` and `ifb-wan` |
| `3` | `2` | **Video** | `+10` in `video` on both `r-wan` and `ifb-wan` |
| `4` | `3` | **Voice** | `+10` in `voice` on both `r-wan` and `ifb-wan` |
| `>=5` | `1` | **Best Effort** | Out-of-range fallback verified on `r-wan` |

CAKE `fwmark` on this kernel is **1-based for explicit overrides (`1..4`)**, with `0` falling back to DSCP-washed **Best Effort**!

---

## Chapter 6: Multi-Namespace Emulation Without Root (`testbed_up.sh` & `userns_run.sh`)

How do you build an entire home network + ISP + Internet inside a single Linux machine **without ever touching `eth0` or `wlan0`**—and even without `sudo`?

### 6.1 The 6-Namespace Topology

```text
 [harp_h1] 192.168.10.11 / fd00:10::11 (Call Canary) ──┐
 [harp_h2] 192.168.10.12 / fd00:10::12 (Gamer)       ──┼─(br-lan)─[harp_rtr]─(r-wan)─[harp_isp]─(i-srv)─[harp_srv]
 [harp_h3] 192.168.10.13 / fd00:10::13 (8-flow Bulk) ──┘           10.0.1.2         netem+tbf          10.0.2.2/.3/.4
                                                                   fd00:1::2        (bottleneck)       fd00:2::2
```

Inside [scripts/testbed_up.sh](scripts/testbed_up.sh):
1. **LAN (`192.168.10.0/24`, `fd00:10::/64`):** `harp_h1..h3` connect via `veth` pairs (`v-h1 <-> r-h1`) to Linux bridge `br-lan` (`192.168.10.1`) inside `harp_rtr`.
2. **WAN (`10.0.1.0/30`, `fd00:1::/64`) & ISP->Server (`10.0.2.0/24`, `fd00:2::/64`):** `harp_isp` sits in the middle with IPv4/IPv6 forwarding enabled.
3. **Emulated ISP Bottleneck (`harp_isp`):**
   - `i-rtr` shapes **download** (`harp_isp -> harp_rtr`) with `netem delay 10ms` -> `tbf rate ${DL_MBIT}mbit burst ... limit ${BUF_BYTES}`.
   - `i-srv` shapes **upload** (`harp_isp -> harp_srv`) with `netem delay 10ms` -> `tbf rate ${UL_MBIT}mbit burst ... limit ${BUF_BYTES}`.
   - Total base RTT = `10ms + 10ms = 20 ms`.
4. **Offloads disabled (`OFFLOADS=off`):** GRO/GSO/TSO distort packet timing and packet-size histograms on virtual `veth` NICs, so `testbed_up.sh` disables them when `ethtool` is available and logs the state in `emulation_card.txt`.
5. **IPv6 DAD fix (`Real Kernel Bug #2`):** Setting `sysctl net.ipv6.conf.all.accept_dad=0` **before** adding `fd00:*` addresses prevents 1–2 s `tentative` address stalls during fast automated tests.

### 6.2 How `scripts/userns_run.sh` Works Without `sudo`

In Linux, an unprivileged user can run `unshare -r -m -n` to enter a private **user + mount + network namespace** where the user has `CAP_NET_ADMIN` inside that isolated namespace without holding any privilege on the host:
1. `userns_run.sh` spawns 6 child network namespaces (`unshare -n sleep 3600 &`) and saves their PIDs in `$HARP_NETNS_DIR/<ns>.pid`.
2. [scripts/env.sh](scripts/env.sh)'s `ns()` helper checks `HARP_NETNS_DIR`: if set, it runs `nsenter -n -t <pid> ...`; if running as real root (`sudo`), it runs `ip netns exec <ns> ...`.
3. For unmodified `cake-autorate v3.2.1` (which reads `/sys/class/net/...` and writes `/var/run/cake-autorate` + `/var/log/`), `mount --make-rprivate /` + bind-mounting temporary `/run` and `/var/log` + `mount -t sysfs sysfs /sys` inside `harp_rtr` lets the upstream GPL-2.0 bash script run completely untouched!
4. When `userns_run.sh` exits, its `EXIT` trap kills the 6 `sleep` PIDs and removes the temp dir—**leaving zero trace on the host OS**.
5. **Note on `/sys` vs Netlink (`Real Bug #3`):** Inside `nsenter -n`, `/sys/class/net/` still shows the host's sysfs unless `/sys` is remounted! That is why [src/harp_qos/controller.py](src/harp_qos/controller.py) reads byte counters via **`ip -s -j link show dev <dev>`** (pure Netlink inside the target netns!).

---

# PART III — THE USER-SPACE CONTROL & POLICY ENGINE

---

## Chapter 7: Telemetry & Multi-Reflector Probing (`telemetry.py`, `probes.py`)

A controller is blind without trustworthy measurements.

### 7.1 Never Parse Guessed JSON (`telemetry.py`)

Earlier specs mentioned CAKE printing `pk_delay`, `av_delay`, and `sp_delay`. When we captured **real** `tc -s -j qdisc show` JSON from kernel `6.12.101` ([tests/fixtures/tc_cake_real.json](tests/fixtures/tc_cake_real.json)), we found the actual JSON keys are:
- `sent_bytes`, `sent_packets`, `backlog_bytes`, `drops`, `ecn_mark`
- `peak_delay_us`, `avg_delay_us`, **`base_delay_us`** (microseconds—`tc -s` text calls it `sp_delay`, JSON calls it `base_delay_us`!)
- Furthermore, `tc -s -j qdisc show dev ifb-wan` **omits** the `"dev"` key in the JSON object, whereas `tc -s -j qdisc show` includes `"dev"`.

`parse_cake_json(raw_json, dev=...)` maps the 4 `diffserv4` tins (`bulk`, `best_effort`, `video`, `voice`) into typed `TinStats` dataclasses and scales microseconds to milliseconds. Meanwhile, `TelemetryCollector.ingest()` tracks counter freshness:
- **`OK`**: counters advancing and probes valid.
- **`STALE`**: counters frozen for `>= stale_after_s` (`2.0 s` default) while traffic is expected active.
- **`PROBE_DEGRADED`**: `probe.valid` is `False` (fewer than `min_valid_reflectors=2` out of `>=3` reflectors responded, or inter-reflector spread exceeds `max_spread_ms=150 ms`).

### 7.2 Real Bug #4: Why Short Probe Timeouts Break Under Bufferbloat (`probes.py`)

During our first live S2 test (`100 -> 20 Mbps`), `controller.py` used a `60 ms` blocking socket timeout per `100 ms` window. The moment the ISP bottleneck dropped to `20 Mbps`, its `250 ms` buffer filled and real RTT jumped to **`270 ms`**. Every single probe timed out at `60 ms`, `probes.py` reported `PROBE_DEGRADED` (`rtt_ms = None`), and the controller froze instead of cutting rate!

**The Fix:** `MultiReflectorProber` now keeps **persistent non-blocking UDP sockets** open across 100 ms ticks (`30 Hz` across `>=3` reflectors: `10.0.2.2:5601`, `10.0.2.3:5602`, `10.0.2.4:5603`). Each 100 ms tick sends 3 probes and drains **all** replies arriving during that window—even delayed `250 ms` replies from two ticks earlier—recording `533/534` valid `OK` windows in our 45 s live S2 run!

---

## Chapter 8: Capacity Controller v2 (`capacity.py`, `controller.py`)

`CapacityController` runs **independently** for upload (`r-wan`) and download (`ifb-wan`) on every `100 ms` window sample `Sample(t, rtt_ms, load_mbps, goodput_mbps)`.

### 8.1 State Machine & Update Equations

States: `CALIBRATING -> ADAPT <-> STEADY`, plus `DEGRADED -> RECOVERY`.

1. **Baseline RTT (`baseline()`):** $p_{10}$ of RTT samples over the last `300 s` collected **only when `load < 0.20 * rate`** (never absorbs standing queue into the baseline!). Falls back to first 50 samples if cold-starting.
2. **Delay Excess:** $e = \text{median}(\text{RTT}) - \text{baseline}$.
   - High bloat alarm: $e > e_{\text{hi}}\ (20\text{ ms})$ in **2 of 3 consecutive windows** while active.
3. **Fast Goodput-Informed Decrease (`refractory_s = 0.2 s`):**
   Triggered on persistent bloat (with drain guard) **or** external capacity cap (`5` saturated windows where $G_{90} < 0.99 R$):
   $$R_{\text{next}} = \max\Big(R_{\min},\; \max\big(0.5 R,\; \min(0.95 R,\; 0.90\, G_{90})\big)\Big)$$
   where $G_{90}$ is the $p_{90}$ delivered goodput over the last 5 windows.
   - **Example (`100 -> 20 Mbps`):** `95 -> 47.5 -> 23.75 -> 18.0 Mbps` in **3 steps**!
   - **Drain guard:** If the last 3 windows' mean goodput is already $\ge 0.99 R$, our shaper is *not* what is holding the queue full (an upstream queue is simply draining), so do not cut again on RTT alone!
4. **Slow Accelerating Increase:**
   If saturated (`load >= 0.90 R`) and $e < e_{\text{lo}}\ (8\text{ ms})$ for `5` consecutive windows:
   $$R_{\text{next}} = R \times (1 + u)$$
   where $u$ starts at `2%`, doubles every `10` consecutive successes up to `8%`, and resets to `2%` on any decrease.
5. **Idle & `STEADY` Rules:**
   - When `load < 0.50 R`, hold rate; after `60 s` without bloat, drift `2%` toward `r_base` every `20 s`.
   - After `30 s` without changes and $e < 8\text{ ms}$, enter `STEADY`, where changes are capped at `<= 3/min`. (During `ADAPT`, no per-minute cap slows convergence!)
6. **Probe Failure (`DEGRADED` -> `B_safe`):**
   - Invalid probes (`rtt_ms is None`): hold rate initially; after `30 s` saturated without valid probes, drop to $B_{\text{safe}} = \max(R_{\min}, p_{10}(\text{recent STEADY rates}))$.

### 8.2 Real Bug #5: Asymmetric UL vs DL Saturation Detection (`min_bloat_load_frac`)

During seed `101` of `S1x`, we hit a subtle real-network bug:
- On **download**, an upstream ISP dropping from `100 -> 20 Mbps` throttles packets *before* they reach `r-wan`, so observed `dl_load` at `r-wan` is `20 / 95 = 21%`. To catch upstream DL drops, DL bloat detection must trigger above `20%` of $R$ (`min_bloat_load_frac = 0.20`).
- On **upload**, however, `r-wan` sees the **true** offered LAN load directly! When we temporarily used `load_mbps >= r_min` for *both* directions, a `2.5 Mbps` call on a `9.5 Mbps` UL link (`26%` UL load) triggered `ul_ctl` to blame upload for a **download** RTT spike—slashing `ul_rate` down to `2 Mbps` and starving the `2.5 Mbps` call in `r-wan`'s Voice tin (`316.7 ms` delay, `66` drops)!
- **The Fix:** Enforce `min_bloat_load_frac = 0.90` on `ul_ctl` (only cut UL when UL itself is saturated) and `0.20` on `dl_ctl` (catch external ISP DL drops). Confirmed immediately by unit test in [tests/test_controller.py](tests/test_controller.py) and all 6 paired seeds (`0.00%–0.04%` loss on A3!).

---

## Chapter 9: Metadata-Only Classification & Privacy (`classifier.py`, `features.py`)

Modern traffic uses TLS 1.3 with **ECH (Encrypted Client Hello, RFC 9849)** and **QUIC**. Deep Packet Inspection (DPI) and SNI sniffing fail—and Case Study 3 **strictly forbids payload decryption**.

### 9.1 Deterministic Baseline B1 (`classifier.py`)

`classify(Flow, min_packets=20, min_conf=0.8)` takes **only** transport/flow metadata (`proto`, `packets`, `duration_s`, `mean_pkt_bytes`, `pps`, `rate_mbps`, `down_up_ratio`)—**never** `device_id` or TCP/UDP port numbers (eliminating leakage!):
- `< 20` packets -> `UNKNOWN` (`0.0`, early packets stay Best Effort).
- `udp`, `pps >= 20`, `mean_pkt_bytes <= 300`, `rate_mbps <= 0.3` -> `INTERACTIVE_REALTIME` (`0.85`, voice/game-like).
- `udp`, `pps >= 20`, symmetric (`0.3 <= down_up_ratio <= 3.0`), `rate_mbps <= 8`, `mean_pkt_bytes <= 1300` -> `INTERACTIVE_REALTIME` (`0.80`, video call-like).
- `tcp`, `duration_s >= 10`, `rate_mbps >= 12` (one-way) or `>= 5` (`mean_pkt_bytes >= 1000`) -> `BULK` (`0.80`).
- `duration_s >= 10`, `down_up_ratio >= 5`, moderate rate -> `STREAMING` (`0.75` — note: below `min_conf=0.8` unless overridden).
- Anything ambiguous -> **`UNKNOWN`** (safe abstention -> Best Effort, mark `0`).

### 9.2 8-Bin Histograms & Privacy (`features.py`)

`build_histograms(packets)` extracts per-direction **8-bin packet-size** (`<128, <256, <384, <512, <768, <1024, <1280, >=1280` bytes) and **8-bin log-IAT** (`<0.25ms .. >=16ms`) histograms purely from `(ts_s, size_bytes, direction)`—matching the planned `tc`-eBPF map schema (`P9-4`) without ever touching payload bytes. `hash_device_id(raw_id, salt)` hashes MACs/identifiers with SHA-256 + salt for local-only storage.

### 9.3 Resolving Policy Marks (`resolve_policy_mark`)

Precedence order:
1. Active user correction override (`POST /v1/flows/{id}/correction`) wins first.
2. Active **`device`-scoped** lease promotes *all* flows from that device (explicitly labelled `"device"`).
3. `UNKNOWN` flows **always** stay `best_effort` (`mark = 0`) under class-scoped policy.
4. Active **`class`-scoped** lease promotes **only** flows whose classified label matches the lease profile (`interactive_realtime` -> `voice` mark `4`; bulk backup on the *same* laptop stays `bulk` mark `1`!).

---

## Chapter 10: Class-Scoped Intent Leases & The LAN API (`lease.py`, `api.py`)

When someone at home clicks *"Prioritize my work call for 15 minutes"*, HARP creates a **bounded, authenticated, auditable lease**:

1. **Profiles & Bounds ([lease.py](src/harp_qos/lease.py)):**
   - `interactive_realtime` -> `voice` (`25%` CAKE threshold)
   - `streaming_priority` -> `video` (`50%`)
   - `background` -> `bulk` (`6.25%`)
   - TTL strictly bounded to **`60..3600 s`** (default `900 s` = 15 min).
   - `MAX_PER_DEVICE = 2` concurrent leases; a 3rd lease or conflicting profile raises `ConflictError` -> **HTTP `409`** listing current `holders`.
2. **Authorization (Role != Device):**
   - `admin`: any enrolled device.
   - `member`: **only** their own enrolled devices (`devices[device_id] == caller`).
   - `guest`: `403 Forbidden` (cannot create leases or submit corrections).
3. **Reboot & NTP Clock-Step Safety:**
   - Every lease persists `boot_id` (`/proc/sys/kernel/random/boot_id`), `deadline_mono`, `created_wall`, and `expires_wall`.
   - **Same boot (`boot_id` matches):** uses `deadline_mono`, so an NTP clock jump forward/backward **cannot** extend or shorten an active lease!
   - **Across reboot (`boot_id` differs):** reconstructs conservative wall remainder (`expires_wall - now_wall`); if the wall clock jumped backward (`now_wall < created_wall`), expires immediately! Tested via `FakeClock` in [tests/test_core.py](tests/test_core.py).
4. **Hardened FastAPI Surface ([api.py](src/harp_qos/api.py)):**
   - Endpoints: `POST /v1/intents` (`201`), `GET /v1/intents` (`200`), `DELETE /v1/intents/{lease_id}` (`200`/`404`), `POST /v1/flows/{flow_id}/correction` (`201`, logs labelled metadata example with `retrained_online: false`).
   - Bearer token stored in a **`0600` file strictly outside the git repo** (`ensure_token_file` refuses paths inside the repo; `load_tokens` raises `TokenPermissionError` on `0644`; compared via constant-time `hmac.compare_digest`).
   - Sliding-window `RateLimiter` (`429`), wildcard-bind refusal (`0.0.0.0` rejected by `_validate_bind_host`), and JSONL audit log (`create`, `cancel`, `expire`).
   - *(Docs rule: never put real tokens in documentation; always write `Authorization: Bearer EXAMPLE-NOT-A-REAL-TOKEN`.)*

---

# PART IV — SAFETY, VERIFICATION & FAILURE ENGINEERING

---

## Chapter 11: Transactional Enforcement, Verifier v2 & The Independent Watchdog

Any automated daemon editing kernel `tc` and `nft` rules can break household internet if it crashes mid-update or pushes a bad shaper rate. HARP-QoS wraps dataplane updates in **three independent layers of defense**:

### 11.1 Layer 1 — Transactional Enforcer (`enforcer.py`)

`TransactionalEnforcer(netns="harp_rtr")` enforces strict invariants:
1. **Namespace Safety Fence (`SafetyError`):** `validate_command()` parses commands with `shlex.split` (never `shell=True`), rejects shell metacharacters (`;|&`>`<`), and refuses any command that does not begin with `ip netns exec harp_*` (except `modprobe ifb`). Passing `eth0` or `wlan0` immediately raises `SafetyError` before a subprocess ever spawns.
2. **Idempotent Skip:** Applying the exact same `plan` tuple twice skips execution cleanly (`skipped_idempotent=True`).
3. **Snapshot -> Apply -> Verify -> Rollback:**
   - Before executing a plan, `snapshot()` captures `tc qdisc show`, `tc filter show`, and `nft list ruleset`.
   - If any command returns non-zero (e.g., `tc qdisc replace ... invalid_option_xyz` in `P6-1`) or `verify_fn()` fails, `restore(snap)` rolls back the router's qdisc state and returns `ApplyResult(ok=False, rolled_back=True)`.
4. **Glitch-Free Rate Updates (`apply_rate_only`):** Uses `tc qdisc change dev ... root cake bandwidth <X>mbit` instead of `replace` so existing CAKE tin queues and COBALT state survive smoothly (measured `3.4–21.4 ms` per `tc change` call in live `S2`).

### 11.2 Layer 2 — SLO Guardrail Verifier v2 (`verifier.py`)

Remember **Judge Finding C4**: the runtime verifier does **not** claim causal attribution. It answers: *"After a change, do per-class SLOs still hold?"*

| Condition | Verdict | Action |
|---|---|---|
| First `1.0 s` after change (`ignore_s`) | `PENDING` | Settling period (let queues adjust). |
| `5.0 s` clean, no confounder | **`ACCEPT`** | Mark policy known-good; confirm commit-confirm timer. |
| `load_change_frac > 30%` or `flow_delta > 2` | **`INCONCLUSIVE`** | Confounder detected (e.g., TV started); extend window up to `2×` (`10 s`); never blame policy! |
| `slo_ok == False` sustained `>= 3.0 s`, or `bulk_share < 5%` for `>= 1.0 s`, or `!rate_bound_ok` | **`REVERT`** | Restore prior snapshot; hold that `change_type` on cooldown for `30 s`. |
| `> 2` reverts within `600 s` (10 min) | **`FREEZE`** | Lock into static known-good CAKE, disable dynamic policy, raise `RuntimeError` if `begin()` is retried. |

### 11.3 Layer 3 — Independent Supervised Watchdog (`watchdog_proc.py`)

What if the controller itself hits a bug or receives **`kill -9` (`SIGKILL`)**—just when it had temporarily raised the shaper or applied an experimental rule?
In-process `try/finally` handlers **do not run on `SIGKILL`**. Therefore, `watchdog_proc.py` runs as a **separate OS process** (`python -m harp_qos.watchdog_proc`):

1. **1 Hz Heartbeat (`heartbeat.json`):** The controller writes atomic `.tmp -> replace` heartbeats every `0.5–1.0 s`.
2. **State Machine (`WatchdogLogic`):**
   - `NORMAL` -> 1 missed beat -> `SUSPECT` -> 3 missed beats (`miss_limit=3`) -> **`FAILSAFE`**:
     - Emits `["restore_snapshot", "apply_b_safe", "disable_dynamic_policy"]`
     - Executes `--restore-cmd` inside `harp_rtr` (`tc qdisc change dev ifb-wan root cake bandwidth <B_safe>mbit`)
     - Logs transition to `events.jsonl` and writes `failsafe.json`.
   - `RECOVERY`: Requires `N=5` consecutive healthy heartbeats before returning to `NORMAL`.
3. **Commit-Confirm Timer (`confirm_s = 10.0 s`):** Before any material policy change, the enforcer arms `commit_confirm.json`. If the controller dies or fails to confirm before `10 s`, the watchdog automatically fires `restore_snapshot`.

**Live `P6-1` Measured Verification (`results/raw/p6_1_s5_f1_f4_*/fault_results.json`):**
- `SIGKILL` (`kill -9`) on live controller while `ifb-wan` was at `95 Mbit`: watchdog detected death and restored `ifb-wan` to `50 Mbit` (`B_safe`) in **`1.796 s`** (well under `<= 3.0 s` target), with **`0.0 s` unshaped interval** (`CAKE` never dropped).
- Malformed `tc` command inside `harp_rtr`: `malformed_tc_rolled_back: true`.
- Fault injections across 10 seeds: **F1** (call in Bulk tin) `10/10` reverted, **F2** (shaper 2× capacity) `10/10` reverted, **F3** (confounder TV starts) `10/10 INCONCLUSIVE`, **F4** (repeated bad changes) `10/10 FREEZE`.

---

# PART V — SCIENTIFIC EVALUATION, STATISTICS & MEASURED RESULTS

---

## Chapter 12: Experiment Matrix, Pre-Registration & Statistical Rigor

### 12.1 Arms & Scenarios ([configs/scenarios.yaml](configs/scenarios.yaml), [docs/09_EXPERIMENTS.md](docs/09_EXPERIMENTS.md))

| Arm | Definition | Why It Exists |
|---|---|---|
| **A0** | Unmanaged (`pfifo limit 1000p`) | Exposes raw ISP bufferbloat (`~250 ms`). |
| **A1** | Static CAKE (`0.95 C`) | Isolates pure AQM/FQ without markings or adaptation. |
| **A1s** | Static CAKE + static per-device `nft` marks (`h1=voice, h2=video, h3=bulk`) | Controls for static marking alone (**M1**). |
| **A2** | `cake-autorate v3.2.1` (unmodified external GPL-2.0 process, commit `7157e2fe`) | Strong adaptive-capacity prior-art baseline (**C1**). |
| **A2s** | `cake-autorate v3.2.1` + the exact same static marks as A1s | Strongest adaptive+marked baseline; **A3 vs A2s** isolates HARP's value (**H2**). |
| **A3** | HARP-QoS (Capacity v2 + B1 classifier + class-scoped leases + Verifier + Watchdog) | Primary proposed system. |
| **A4 / A5 / A3-H** | Optional ML (`H5` gate) / CAKE `autorate-ingress` / HTB bulk floor | `COULD` tier extensions. |

| Scenario | Link & Workload | Primary Purpose & Status |
|---|---|---|
| **S1-DL / S1-UL** | 100/20 Mbps, 20 ms RTT, 250 ms buffer; 4-stream TCP + call probe | P0-3 Calibration & P1-1 baseline (**DONE, `EMULATED`**). |
| **S1x** | Constrained 25/10 Mbps; 2.5 Mbps call canary + 8-flow TCP backup | Stress test for H2 & 5% bulk floor (**DONE: 6 paired seeds `101..106`, 36 runs**). |
| **S2** | 100 -> 20 -> 100 Mbps capacity step + 3 reflectors + TCP + canary | Capacity convergence vs `cake-autorate v3.2.1` (**DONE: A3 vs A2**). |
| **S4** | S1x + live `POST /v1/intents` lease mid-run | Lease time-to-effect (`<=2 s`) & Voice tin counters (**DONE: `0.038 s`**). |
| **S5** | `kill -9` controller + malformed `tc` + `F1..F4` | Watchdog restore (`<=3 s`) & rollback (**DONE: `1.796 s`, `10/10`**). |
| **S3 / S6 / S7** | 3 ABR TVs + gamer (`P9-2`); IPv6 temp-addr + NDP (`P9-1`); Physical NIC CPU (`P9-3`) | `SHOULD` tier (IPv6 ULA+IFB verified in `P2-1/P2-2`; full S3/S6/S7 pending). |

### 12.2 Anti-Leakage Pre-Registration & Call-Shaped Canary (`canary.py`)

1. **Seed Splitting ([configs/seeds.yaml](configs/seeds.yaml)):** `tuning: [1..5]`, `validation: [6..10]`, `test: [101..110]`.
2. **Pre-Registration (`prereg-v1`):** Before executing test seeds `101..106`, [scripts/preregister.sh](scripts/preregister.sh) tagged the frozen [configs/analysis_plan.yaml](configs/analysis_plan.yaml) (`SHA-256: 8e06df37...`) with git tag **`prereg-v1`**. [scripts/run_matrix.sh](scripts/run_matrix.sh) and [scripts/run_s1x_paired.sh](scripts/run_s1x_paired.sh) refuse `--mode test` unless `prereg-v1` exists!
3. **Why ICMP `ping` Is Not Enough (`canary.py`):** Capacity probes must stay **Best Effort**, whereas call QoE must be measured **inside the call's own tin**! `canary.py` sends real UDP packets shaped like a video conference (**50 pps / 160 B audio** + **30 fps video frame bursts** split into `<=1250 B` chunks) to `CanaryEchoServer`, computing `p50/p95/p99` RTT, consecutive-RTT jitter (`|rtt_i - rtt_{i-1}|`), loss fraction, and max consecutive loss burst.

### 12.3 Statistical Inference (`analysis.py`, `stats.py`)

Never bootstrap individual packets inside a run—packets 50 ms apart are **autocorrelated**! Always resample **whole runs** (**cluster bootstrap** over paired run-level differences `B - A`, `n = 10,000` deterministic resamples). Alongside 95% CIs, `stats.py` computes:
- **Exact Paired Wilcoxon Signed-Rank Test (`wilcoxon_signed_rank`):** Uses an integer dynamic-programming (`round(2 * rank)`) exact permutation distribution for `n <= 25` (handling ties exactly!) plus matched-pairs **rank-biserial correlation** $r = (W^+ - W^-) / (W^+ + W^-)$.
- **Holm-Bonferroni Step-Down Correction (`holm_adjust`):** Controls family-wise error rate across multiple primary endpoints (`p_adj_k = max_{j<=k} min(1, (m - j + 1) * p_(j))`).
- **Max-Min Demand-Normalized Satisfaction-Jain (`analysis.py`):**
  1. Compute equal-weight max-min fair share $x_i^* = \min(d_i, \lambda)$ such that $\sum x_i^* = \min(B, \sum d_i)$.
  2. Host satisfaction $s_i = \min(1, g_i / x_i^*)$.
  3. $\text{Satisfaction-Jain} = (\sum s_i)^2 / (n \sum s_i^2)$.

---

## Chapter 13: Every Measured Result & Honest Trade-Off

All numbers below come **directly** from real kernel executions under `results/raw/` and `results/summary/`, labelled **`EMULATED (unshare-userns)`**.

### 13.1 S2 Capacity Step (`100 -> 20 -> 100 Mbps`): HARP v2 (A3) vs `cake-autorate v3.2.1` (A2)

From [results/summary/p3_3_s2_comparison.md](results/summary/p3_3_s2_comparison.md):

| Metric | A2 (`cake-autorate v3.2.1`, `7157e2fe`) | A3 (`HARP Capacity v2`) | H1 Target / Interpretation |
|---|---|---|---|
| **Down-step to within 10% of $R^*=19\text{M}$** | `3.32 s` | **`0.74 s`** | **`<= 3.0 s` PASS** (goodput-informed drop) |
| **Canary RTT `p50 / p95 / p99`** | `45.74 / 201.04 / 312.61 ms` | **`39.19 / 100.21 / 138.73 ms`** | Much lower tail latency on A3 |
| **Mean canary excess delay** | `37.29 ms` | **`17.33 ms`** | **`0.46×` of A2** (`<= 1.10×` PASS) |
| **Min rate during 20M step (undershoot)** | `12.44 Mbps` | `10.83 Mbps` | Honest trade-off: A3 dipped during drain |
| **Max rate in 16 s up-window** | `138.46 Mbps` | `54.10 Mbps` | Full `>=30 s` up-step trace pending |
| **Canary loss / 2-stream TCP** | `3.37%` / `50.73 Mbps` | `11.37%` / `28.92 Mbps` | A3 conservative ramp traded throughput |

### 13.2 Pre-Registered Paired S1x Matrix (`n = 6` Test Seeds `101..106`, 36 Runs)

From [results/summary/p7_statistical_report.md](results/summary/p7_statistical_report.md):

| Arm | Added p99 Median (ms) | Range (ms) | Bulk DL Median (Mbps) | Mean Loss |
|---|---|---|---|---|
| **A0** (`pfifo`) | `258.86` | `247.52–301.41` | `20.94` | `0.3077%` |
| **A1** (Static CAKE, BE) | `22.33` | `12.83–47.48` | `18.69` | `0.0860%` |
| **A1s** (Static CAKE + Marks) | `76.47` | `76.28–155.85` | `19.03` | `0.0287%` |
| **A2** (`cake-autorate v3.2.1`) | `79.30` | `73.81–108.60` | `20.36` | `0.0573%` |
| **A2s** (`cake-autorate` + Marks) | `120.37` | `110.30–135.77` | `19.01` | `0.0143%` |
| **A3** (HARP-QoS) | **`77.47`** | `73.14–95.06` | **`19.52`** | **`0.0143%`** |

- **H2 (`A3 vs A2s`, primary pre-registered comparison): `PASS`**
  - Median paired difference = **`-42.02 ms` (`-34.9%`, target `>= 25%`)**
  - 95% cluster-bootstrap CI = **`[-51.85, -28.65] ms`** (strictly `< 0`)
  - Exact two-sided Wilcoxon `p = 0.03125` (Holm-adjusted `p = 0.12500` across `k=4`, rank-biserial $r = -1.00$ across all 6 seeds)
  - Bulk goodput ratio = **`103.0%`** of `A2s` (`>= 90%` target)
- **H4 (Safety & Watchdog): `PASS`** (`1.796 s` S5 restore `<= 3 s`, `0.0 s` unshaped, `F1–F4 10/10`)
- **Honest Non-Obvious Finding (`A1` vs `A1s`):** Plain `A1` (`22.33 ms`) beat static-marked `A1s` (`76.47 ms`) on `S1x`! Why? Because `A1` kept all 8 bulk TCP flows in `Best Effort` (where CAKE's `5 ms` CoDel target dropped packets early and held the upstream ISP `tbf` empty), whereas `A1s`/`A2s` moved bulk TCP into `Bulk` (`diffserv4` 6.25% threshold -> higher CoDel target), allowing slightly more upstream ISP buffering before backoff. That is a textbook example of why **never cutting out `A1` vs `A1s`** matters scientifically!

---

# PART VI — JUNIOR ONBOARDING & COMPLETE A–Z GLOSSARY

---

## Chapter 14: Day-1 Hands-On Lab & Codebase Map

### 14.1 Essential Commands Every Contributor Uses

```bash
# 1. Run all software, loopback UDP/HTTP, subprocess watchdog & dashboard tests
scripts/run_tests.sh

# 2. Run static linter (must always report "All checks passed!")
.venv/bin/ruff check src tests

# 3. Run real Linux kernel tests (P2-1 fwmark tins, P2-2 ctinfo->IFB, P4-1 tc change)
scripts/userns_run.sh bash -c 'scripts/testbed_up.sh >/dev/null && PYTHONPATH=src .venv/bin/pytest -m kernel -v'

# 4. Run the one-command judge demo (smoke S1x A0/A1/A3 + regenerate HTML dashboard)
scripts/judge_demo.sh

# 5. Dry-run the full randomized experiment matrix (no tc executed)
scripts/run_matrix.sh --mode smoke --tier must --dry-run

# 6. Regenerate the static 10-panel dashboard strictly from results/ on disk
PYTHONPATH=src .venv/bin/python -m harp_qos.report --results-dir results --out results/summary/dashboard.html
```

### 14.2 Ten Self-Check Questions (If You Can Answer All 10, You Are Ready!)

1. Why does a 100 Mbps link with a 3.125 MB ISP queue add ~250 ms latency during a Linux ISO download?
2. Why does shaping at `0.95 C` move the queue into your router, and how can `ifb-wan` slow down an upstream TCP server?
3. What is the difference between a CAKE `diffserv4` tin threshold (`25%` Voice) and an HTB minimum-rate guarantee?
4. Why did `tc filter ... ingress protocol all` break ARP on `r-wan`, and why does `ctinfo` need `action ct` before it?
5. Why is the capacity loop separated from the policy/classifier loop?
6. Why did a `60 ms` probe timeout freeze the capacity loop during a `100 -> 20 Mbps` step, and how did persistent non-blocking sockets fix it?
7. Why must `ul_ctl` use `min_bloat_load_frac = 0.90` while `dl_ctl` uses `0.20`?
8. Why does raw Jain index `0.875` fail to catch 1 starved host out of 8, and how does Satisfaction-Jain catch it?
9. Why does `watchdog_proc.py` run as a separate OS process rather than a thread inside `controller.py`?
10. Why did plain `A1` (`Best Effort`) get lower call p99 RTT than `A1s` (`Bulk` mark) on `S1x`, and why did `A3` still pass `H2` against `A2s`?

---

## Chapter 15: Complete A–Z Glossary of Every Keyword, Acronym & Term

Every technical term, kernel primitive, arm, scenario, and statistical concept used in HARP-QoS:

- **A0 / A1 / A1s / A2 / A2s / A3 / A4 / A5 / A3-H**: The 9 evaluation arms. `A0` = unmanaged `pfifo`; `A1` = static CAKE; `A1s` = static CAKE + static per-device `nft` marks; `A2` = unmodified `cake-autorate v3.2.1`; `A2s` = `A2` + same static marks; `A3` = HARP deterministic + leases + capacity v2 + verifier/watchdog; `A4` = HARP + ML (`COULD`); `A5` = CAKE `autorate-ingress` (`COULD`); `A3-H` = HTB strict bulk floor (`COULD`).
- **ABSTENTION (`UNKNOWN`)**: Deliberate classifier output when flow evidence is insufficient (`<20` packets) or confidence `< 0.8`. Safely defaults to `Best Effort` (`mark 0`) rather than risking a harmful wrong boost.
- **ACK (TCP Acknowledgment)**: Small return packets confirming received download bytes; shaping upload or dropping download packets alters ACK pacing and triggers sender congestion backoff.
- **`act_ct`**: Linux `tc` action that sends packets through Netfilter **conntrack** (attaching connection state/mark metadata to `skb`). Must run before `act_ctinfo` on WAN ingress.
- **`act_ctinfo` (`cpmark`)**: Linux `tc` action that copies the stored **conntrack mark** into `skb->mark` (or DSCP) on ingress packets.
- **`act_mirred` (`egress redirect`)**: Linux `tc` action that steals an ingress packet and injects it onto another device's egress path (used to feed `r-wan` ingress into `ifb-wan`).
- **AQM (Active Queue Management)**: Algorithms (CoDel, BLUE, COBALT, PIE) that drop or ECN-mark packets based on queue **sojourn delay** before buffers overflow.
- **ARP (Address Resolution Protocol, EtherType `0x0806`)**: L2 IP-to-MAC resolution protocol on IPv4 links; must NOT be hijacked by `protocol all` `tc` ingress redirect filters.
- **`B_safe`**: Safe fallback shaper rate computed from conservative history: $\max(R_{\min}, p_{10}(\text{recent STEADY rates}))$, applied by controller on prolonged probe failure or by watchdog on `FAILSAFE`.
- **Bandwidth-Delay Product (BDP)**: $\text{Rate} \times \text{RTT}$; the amount of data in flight needed to keep a pipe full without building excess queue.
- **Best Effort (`diffserv4` Tin 1)**: Default CAKE lane (`100%` threshold) for unclassified and `UNKNOWN` flows.
- **Bufferbloat**: Excessive packet queuing inside oversized buffers, turning high-bandwidth links into high-latency, jittery connections under load.
- **Bulk (`diffserv4` Tin 0)**: Lowest-priority CAKE lane (`6.25%` threshold) for backups, updates, and bulk TCP transfers.
- **CAKE (`sch_cake`)**: *Common Applications Kept Enhanced* — Linux kernel qdisc combining deficit shaping, COBALT AQM, DiffServ tins, and per-host/per-flow isolation.
- **`cake-autorate`**: Open-source (GPL-2.0) bash adaptive-bandwidth daemon (`v3.2.1`, commit `7157e2fe`) used strictly as an external reference baseline (`A2` / `A2s`).
- **Canary (`canary.py`)**: A call-shaped UDP echo stream (50 pps audio + 30 fps video frame bursts) traversing the exact same CAKE tin as a real call to measure end-to-end QoE.
- **`CAP_NET_ADMIN`**: Linux capability permitting network interface, routing, `tc`, and `nft` configuration (granted inside `unshare -r -n` without host root).
- **`clsact`**: Bi-directional rootless `tc` qdisc hook supporting both `ingress` and `egress` packet filters on a network interface.
- **Cluster Bootstrap**: Statistical resampling where **entire experimental runs** (not individual correlated packets) are resampled with replacement to build 95% confidence intervals.
- **COBALT**: CAKE's hybrid AQM combining **CoDel** (Controlled Delay, tracks packet sojourn time) and **BLUE** (drops/marks on sustained queue overflow).
- **Commit-Confirm**: Watchdog safety timer (`10 s` default) armed before material dataplane changes; auto-reverts to prior snapshot unless confirmed.
- **Confounder**: An external change during live observation (e.g., a TV starting or load shifting `>30%`), causing `Verifier` to output `INCONCLUSIVE` instead of falsely blaming policy.
- **Conntrack (`nf_conntrack`)**: Linux Netfilter stateful connection-tracking table storing per-5-tuple state and `ct mark` across forward and reply packets.
- **`ctl` / `dl_ctl` / `ul_ctl`**: Independent `CapacityController` instances for download and upload directions.
- **DAD (Duplicate Address Detection)**: IPv6 NDP check (`accept_dad=0` disables the 1–2 s tentative hold inside ephemeral testbed namespaces).
- **Drain Guard**: Rule in `capacity.py` (`shaper_is_cause`) preventing repeated rate cuts when delivered goodput is already `>= 0.99 R` while an upstream queue drains.
- **DRR++ (Deficit Round Robin++)**: CAKE's packet scheduler giving sparse/interactive flows quick burst service while keeping bulk flows fair.
- **DSCP (Differentiated Services Code Point)**: 6-bit IP header QoS field (`ToS` / `Traffic Class`); HARP `wash`es untrusted external DSCP and uses local `fwmark` instead.
- **`dual-srchost` / `dual-dsthost`**: CAKE host-isolation modes grouping flows by LAN source IP (upload) or LAN destination IP (download) so multi-stream apps cannot hog the link.
- **eBPF (Extended Berkeley Packet Filter)**: Safe sandboxed kernel bytecode (`tc-eBPF` planned in `P9-4` for 8-bin size/log-IAT histograms; user-space schema implemented in `features.py`).
- **ECE (Expected Calibration Error)**: Measures how closely classifier confidence probabilities match empirical accuracy (`<= 0.05` required for ML gate `H5`).
- **ECH (Encrypted Client Hello, RFC 9849)**: TLS extension encrypting the Server Name Indication (SNI), rendering DPI/SNI inspection obsolete and motivating metadata-only QoS.
- **ECN (Explicit Congestion Notification)**: IP header bits allowing AQM (CAKE/COBALT) to signal congestion to TCP endpoints without dropping packets.
- **`EMULATED`**: Provenance label for measurements from real Linux kernel code inside namespace/veth/TBF+netem emulation.
- **Enforcer (`enforcer.py`)**: Transactional module executing `tc`/`nft` updates inside `harp_*` namespaces with snapshot, verification, and automatic rollback.
- **F1 / F2 / F3 / F4**: Pre-registered fault-injection tests: `F1` call put in Bulk tin -> revert `<=3 s`; `F2` shaper at `2×` capacity -> revert `<=5 s`; `F3` TV starts -> `INCONCLUSIVE`; `F4` repeated bad changes -> `FREEZE`.
- **`fping`**: High-rate round-robin ICMP pinger (`cake-autorate` default; `cake-autorate` also supports `iputils-ping` via `pinger_binary=ping`).
- **`FREEZE`**: Watchdog/Verifier safety lockdown after `>2` reverts in 10 minutes, holding static known-good CAKE until operator intervention.
- **`fwmark MASK`**: CAKE option selecting tins via `skb->mark & MASK` (verified 1-based `1=Bulk, 2=BE, 3=Video, 4=Voice, 0=Default` under `0xff` on kernel `6.12.101`).
- **`G90`**: 90th-percentile delivered goodput over the last 5 `100 ms` windows; drives HARP's fast multiplicative decrease (`0.90 * G90`).
- **Goodput**: Useful application-layer payload rate delivered across the bottleneck (`ifb-wan` CAKE output on DL; `r-wan` TX on UL).
- **GRO / GSO / TSO**: Kernel packet-segmentation/coalescing offloads disabled (`OFFLOADS=off`) on `veth` testbed links to avoid distorting packet sizes and timing.
- **H1 / H2 / H3 / H4 / H5**: Pre-registered falsifiable hypotheses: `H1` capacity non-inferiority; `H2` policy superiority (`>=25%` call p99 reduction vs `A2s`, `bulk >=90%`); `H3` fairness (`Jain >=0.95`, `bulk >=5%`); `H4` safety (`restore <=3 s`, `F1/F2 10/10`); `H5` ML go/no-go gate.
- **Holm-Bonferroni (`holm_adjust`)**: Step-down multiple-comparison p-value adjustment controlling family-wise false-positive error across primary endpoints.
- **HTB (Hierarchical Token Bucket)**: Linux classful qdisc capable of strict minimum-rate guarantees (`A3-H` conditional variant).
- **IAT (Inter-Arrival Time)**: Time gap between consecutive packets in a flow; used in 8-bin log-IAT histograms (`features.py`).
- **ICMPv6 / NDP / RA**: IPv6 Neighbor Discovery (`NDP`) and Router Advertisement (`RA`) control traffic that must never be starved under saturation.
- **IFB (Intermediate Functional Block)**: Virtual Linux interface (`ifb-wan`) allowing ingress packets redirected via `mirred` to be shaped by an egress qdisc (`CAKE`).
- **`INCONCLUSIVE`**: Verifier verdict when a traffic confounder occurs during observation, preventing false causal attribution.
- **`ingress` (CAKE keyword)**: Instructs CAKE to include dropped packets in its bandwidth accounting because they already crossed the ISP link.
- **Intent Lease (`lease.py`, `api.py`)**: Authenticated, bounded (`60–3600 s`), class-scoped temporary policy elevating a device's interactive traffic to Voice (`25%` threshold) or Video (`50%`).
- **`iproute2`**: Standard Linux networking suite (`ip`, `tc`; version `6.15.0` with `libbpf 1.5.0` here).
- **Jitter**: Consecutive-packet RTT variation (`|rtt_i - rtt_{i-1}|`), reported at `p95` and `p99`.
- **Kernel Namespace (`netns`)**: Isolated Linux network stack (own interfaces, routes, `tc`, `nft`, `conntrack`); used to keep host interfaces completely untouched.
- **Macro-F1**: Unweighted mean of per-class F1 scores, preventing majority classes from hiding poor minority-class accuracy.
- **Max-Min Fairness**: Fair allocation giving small-demand flows everything they ask for and dividing remaining capacity equally among greedy flows.
- **Monotonic Clock (`time.monotonic()`)**: Steady kernel clock immune to NTP jumps or wall-clock resets; used for lease expiry within the same boot (`boot_id`).
- **NAT (`masquerade` + `nat` keyword)**: Network Address Translation rewriting private LAN IPs to the router's WAN IP; CAKE's `nat` flag peeks through conntrack to preserve per-host isolation.
- **`netem` (`sch_netem`)**: Linux qdisc emulating fixed one-way propagation delay (`10 ms` each way -> `20 ms` RTT) in `harp_isp`.
- **Netlink**: Kernel-userspace socket protocol used by `ip`, `tc`, and `ip -s -j link` (works cleanly inside `nsenter -n` without remounting `/sys`).
- **`nftables` (`nft`)**: Modern Linux packet-filtering and NAT framework (`v1.1.3`) used for masquerading and setting `ct mark` / `meta mark`.
- **OWD (One-Way Delay)**: Single-direction latency (UL vs DL); approximated as RTT/2 by ICMP pingers unless ICMP type 13 (`tsping`) is used.
- **`p10 / p50 / p95 / p99`**: 10th (baseline), 50th (median), 95th, and 99th (tail) percentiles of RTT or jitter.
- **`pfifo`**: Simple Packet FIFO queue (`pfifo limit 1000p`) pinned explicitly as unmanaged baseline `A0`.
- **Pre-registration (`prereg-v1`)**: Freezing parameters, endpoints, and `SHA-256` hashes in git *before* executing test seeds (`101..110`) to prevent p-hacking or tuning leakage.
- **`PREROUTING`**: Netfilter hook where destination NAT reversal happens—*after* `tc ingress` on `r-wan`, which is why `ctinfo` is required.
- **`PROBE_DEGRADED`**: Telemetry validity flag when `<2` reflectors respond or reflector disagreement exceeds threshold.
- **QUIC**: UDP-based encrypted transport protocol (HTTP/3); classified by `classifier.py` under `"udp"`.
- **$R^*$ (`0.95 C`)**: Target shaper ceiling set slightly below physical ISP capacity $C$ so queues form inside CAKE instead of the bloated ISP modem.
- **Rank-Biserial Correlation ($r$)**: Non-parametric paired effect size in `[-1, +1]` derived from Wilcoxon signed-rank sums (`-1.00` when every pair improves).
- **Reflector**: Independent target endpoint (`10.0.2.2/.3/.4` in `harp_srv`) echoing active capacity probes.
- **Refractory Period (`200 ms`)**: Minimum cooldown after a rate change before the capacity controller may trigger another step.
- **Rollback**: Atomic restoration of prior `tc`/`nft` state when an apply command fails, verification fails, or commit-confirm expires.
- **S1..S7**: Evaluation scenarios (`S1-DL/UL`, `S1x` 25/10M stress, `S2` 100->20->100M step, `S3` 3-TV+gamer, `S4` lease, `S5` `kill -9`, `S6` IPv6, `S7` physical hardware).
- **Satisfaction-Jain**: Jain's fairness index computed on max-min demand-normalized satisfaction $s_i = \min(1, g_i / x_i^*)$, catching starved hosts that raw Jain misses.
- **SLO (Service-Level Objective)**: Explicit latency/loss/bulk-share guardrail monitored continuously by `Verifier`.
- **`SO_MARK`**: Linux socket option (`36`) attaching a `fwmark` to packets generated by a local socket (`canary.py`, `loadgen.py`).
- **`STALE`**: Telemetry validity state when interface byte/packet counters freeze under expected active load.
- **`SYNTHETIC`**: Label for software-in-the-loop mathematical models (`synthetic.py`) or unit-test fixtures (`synthetic_*`).
- **TBF (`sch_tbf`, Token Bucket Filter)**: Linux qdisc emulating a hard rate ceiling and byte buffer (`limit`, `burst`) in `harp_isp`.
- **`tc` (Traffic Control)**: Linux `iproute2` CLI configuring qdiscs (`cake`, `tbf`, `netem`, `clsact`), filters (`matchall`), and actions (`ct`, `ctinfo`, `mirred`).
- **`tc qdisc change` vs `replace`**: `change` updates CAKE's bandwidth in-place while preserving queue/flow state; `replace` rebuilds the qdisc structurally.
- **Tin**: One of CAKE's DiffServ priority lanes (`Bulk`, `Best Effort`, `Video`, `Voice`).
- **TTL (Time-To-Live)**: Bounded lease or correction-override duration (`60..3600 s`) tracked monotonically.
- **ULA (`fd00::/64`)**: IPv6 Unique Local Address range used inside the emulated testbed (`fd00:10::/64`, `fd00:1::/64`, `fd00:2::/64`).
- **`unshare` / `nsenter`**: Linux utilities enabling unprivileged user+mount+network namespace isolation (`scripts/userns_run.sh`) without modifying the host.
- **Verifier (`verifier.py`)**: Safety guardrail engine deciding `ACCEPT`, `INCONCLUSIVE`, `REVERT`, or `FREEZE`.
- **`veth`**: Virtual Ethernet packet-pipe pair connecting two Linux network namespaces.
- **Video (`diffserv4` Tin 2)**: `50%` priority-sharing threshold lane for streaming traffic.
- **Voice (`diffserv4` Tin 3)**: Highest-priority `25%` threshold lane for interactive calls and gaming.
- **`wash`**: CAKE option clearing untrusted external DSCP bits so remote senders cannot spoof local priority.
- **Watchdog (`watchdog_proc.py`)**: Independent OS supervision process protecting household internet via 1 Hz heartbeats, commit-confirm, and `B_safe`.
- **Wilcoxon Signed-Rank Test**: Non-parametric paired statistical test comparing matched baseline vs treatment runs without assuming normality.

---

*End of `olinOne.md`. Every file path, symbol, command, and measured number in this manual corresponds directly to committed code and raw outputs in this repository (`HARP-QoS`).*
