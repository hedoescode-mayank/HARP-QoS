# THIRD_PARTY.md — Third-Party Software & Licenses (docs/13_LICENSES_SECURITY.md)

| Component | SPDX License | Version / Pin | How Used in HARP-QoS |
|---|---|---|---|
| Linux kernel (`sch_cake`, `ifb`, `sch_netem`, `sch_tbf`, `act_ct`, `act_ctinfo`, `cls_bpf`) | GPL-2.0-only | `6.12.101+deb13-amd64` | Kernel qdisc/shaping/netem/conntrack execution inside `harp_*` namespaces only |
| `iproute2` (`ip`, `tc`) | GPL-2.0-or-later | `6.15.0` (`libbpf 1.5.0`) | Namespace, interface, qdisc, and filter management |
| `nftables` (`nft`) | GPL-2.0-only | `1.1.3` | NAT masquerade and conntrack mark rules in `harp_rtr` |
| `cake-autorate` (prior-art baseline A2/A2s) | GPL-2.0-only | `v3.2.1` (commit `7157e2fe3e90e5feee78d55fee8593d08a56f3a1`) | Executed strictly as a separate external reference process (requires `fping` or `tsping`); no code copied into HARP-QoS |
| `iperf3` | BSD-3-Clause | system package (pending `01_install_deps.sh`) | Bulk TCP/UDP workload generator in testbed scenarios |
| `iputils-ping` / `fping` | BSD-3-Clause / custom permissive | system package | Baseline/probe RTT measurement |
| `FastAPI` / `Starlette` / `Uvicorn` | MIT / BSD-3-Clause | Python `.venv` (`fastapi 0.165.2`, `uvicorn 0.56.0`) | Local LAN-bound Intent API HTTP server (`api.py`) |
| `PyYAML` | MIT | Python `.venv` (`6.0.4`) | Configuration and analysis-plan YAML parsing |
| `pytest` / `ruff` / `httpx` | MIT / BSD-3-Clause | Python `.venv` (`pytest 9.2.0`, `ruff 0.17.6`, `httpx 0.29.0`) | Automated test suite, API test client, and static linting |
| `scikit-learn` / `scipy` / `numpy` | BSD-3-Clause | system / optional evaluation | Offline statistical/ML gate evaluation only (if H5 evaluated) |
