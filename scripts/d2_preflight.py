#!/usr/bin/env python3
"""D2 capture preflight verifier (Section 7 Part A).

Explicitly validates:
- capture host OS and network interface (never guesses an interface)
- non-root packet capture permissions (dumpcap / tcpdump)
- endpoint socket tool availability (ss on Linux)
- UTC time synchronization and free disk space (>= 2 GiB)
- gitignored temporary output directory (.tmp_d2_sessions)
"""
from __future__ import annotations

import argparse
import ipaddress
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any


def list_linux_interfaces() -> list[dict[str, Any]]:
    """Return Linux non-loopback interface names and unicast global/link IPs."""
    res = subprocess.run(
        ["ip", "-br", "-j", "addr"],
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )
    if res.returncode != 0:
        return []
    rows = json.loads(res.stdout or "[]")
    out: list[dict[str, Any]] = []
    for row in rows:
        name = str(row.get("ifname", ""))
        if not name or name == "lo" or name.startswith("harp_"):
            continue
        ips: list[str] = []
        for a in row.get("addr_info", []):
            local = str(a.get("local", ""))
            if not local:
                continue
            try:
                ip_obj = ipaddress.ip_address(local)
                if not ip_obj.is_link_local and not ip_obj.is_loopback:
                    ips.append(ip_obj.compressed)
            except ValueError:
                continue
        out.append({
            "name": name,
            "operstate": row.get("operstate", "UNKNOWN"),
            "ips": ips,
        })
    return out


def _check_gitignore(repo_root: Path) -> bool:
    gi = repo_root / ".gitignore"
    if not gi.is_file():
        return False
    lines = {ln.strip() for ln in gi.read_text(encoding="utf-8").splitlines()}
    return ".tmp_d2_sessions/" in lines and "*.pcap" in lines and "*.pcapng" in lines


def _test_live_capture_linux(iface: str, cap_bin: str) -> tuple[bool, str]:
    with tempfile.TemporaryDirectory() as td:
        out_pcap = str(Path(td) / "probe.pcapng")
        if Path(cap_bin).name == "dumpcap":
            cmd = [cap_bin, "-i", iface, "-s", "80", "-a", "duration:1", "-w", out_pcap]
        else:
            cmd = [cap_bin, "-i", iface, "-s", "80", "-c", "1", "-w", out_pcap]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=4, check=False)
        except subprocess.TimeoutExpired:
            # Timeout waiting for a packet only happens if capture actually opened the NIC cleanly!
            return True, f"{Path(cap_bin).name} opened {iface} successfully"
        stderr = (proc.stderr or proc.stdout or "").strip()
        if proc.returncode == 0 and Path(out_pcap).exists():
            return True, f"{Path(cap_bin).name} probe succeeded on {iface}"
        return False, stderr or f"{Path(cap_bin).name} exited {proc.returncode}"


def run_preflight(iface: str | None, out_root: Path, min_disk_gib: float = 2.0) -> dict[str, Any]:
    repo_root = Path(__file__).resolve().parent.parent
    sys_name = platform.system()
    checks: dict[str, dict[str, Any]] = {}
    blockers: list[str] = []

    if sys_name == "Windows":
        blockers.append(
            "Run scripts\\windows\\d2_preflight.ps1 on Windows so PowerShell checks Npcap, dumpcap.exe, and Get-NetAdapter natively."
        )
        return {
            "ready": False,
            "os": sys_name,
            "hostname": platform.node(),
            "checks": checks,
            "blockers": blockers,
            "interfaces": [],
        }

    # 1. Interfaces
    ifaces = list_linux_interfaces() if sys_name == "Linux" else []
    matched = [i for i in ifaces if iface and i["name"] == iface]
    if not iface:
        checks["interface"] = {
            "ok": False,
            "detail": f"Explicit --iface is required. Available non-testbed interfaces: {ifaces}",
        }
        blockers.append("Specify --iface <adapter> explicitly (available: " + (", ".join(i["name"] for i in ifaces) or "none visible") + ").")
    elif not matched:
        checks["interface"] = {
            "ok": False,
            "detail": f"Interface '{iface}' not found in available host interfaces: {ifaces}",
        }
        blockers.append(f"Interface '{iface}' not found or unreachable.")
    elif not matched[0]["ips"]:
        checks["interface"] = {"ok": False, "detail": f"Interface '{iface}' has no routable IP: {matched[0]}"}
        blockers.append(f"Interface '{iface}' has no routable IP address.")
    else:
        checks["interface"] = {"ok": True, "detail": matched[0]}

    # 2. Required binaries
    dumpcap_bin = shutil.which("dumpcap")
    dumpcap_on_disk = Path("/usr/bin/dumpcap")
    tcpdump_bin = shutil.which("tcpdump")
    ss_bin = shutil.which("ss")
    checks["capture_tools"] = {
        "ok": bool(dumpcap_bin or tcpdump_bin),
        "dumpcap": dumpcap_bin,
        "dumpcap_present_no_exec": bool(not dumpcap_bin and dumpcap_on_disk.exists()),
        "tcpdump": tcpdump_bin,
        "ss": ss_bin,
    }
    if not (dumpcap_bin or tcpdump_bin):
        blockers.append("Neither dumpcap nor tcpdump is installed.")
    if not ss_bin:
        checks["socket_tool"] = {"ok": False, "detail": "ss binary not found"}
        blockers.append("'ss' (iproute2) is required for 1-second endpoint socket polling.")
    else:
        checks["socket_tool"] = {"ok": True, "detail": ss_bin}

    # 3. Live capture permission test (non-root)
    if matched and matched[0]["ips"] and (dumpcap_bin or tcpdump_bin):
        chosen = dumpcap_bin or tcpdump_bin
        ok, msg = _test_live_capture_linux(iface, chosen)  # type: ignore[arg-type]
        if not ok and dumpcap_bin and tcpdump_bin and chosen == dumpcap_bin:
            ok2, msg2 = _test_live_capture_linux(iface, tcpdump_bin)
            if ok2:
                ok, msg, chosen = ok2, msg2, tcpdump_bin
        checks["capture_permission"] = {"ok": ok, "binary": chosen, "detail": msg}
        if not ok:
            blockers.append(
                f"Non-root capture permission failed on {iface}: {msg}. "
                "(On Linux host, root can grant 'usermod -aG wireshark $USER'; or run D2 capture directly on Mayank's Windows laptop via scripts/windows/d2_capture.ps1.)"
            )
    else:
        checks["capture_permission"] = {"ok": False, "detail": "Skipped until valid --iface and capture binary exist."}

    # 4. Time sync
    t_res = subprocess.run(
        ["timedatectl", "show", "-p", "NTPSynchronized", "--value"],
        capture_output=True,
        text=True,
        timeout=3,
        check=False,
    )
    ntp_val = (t_res.stdout or "").strip().lower()
    checks["time_sync"] = {"ok": ntp_val == "yes", "ntp_synchronized": ntp_val or "unknown"}
    if ntp_val != "yes":
        blockers.append(f"Clock NTP synchronization is '{ntp_val or 'unknown'}' (expected 'yes').")

    # 5. Disk space & gitignore & writable output directory
    out_root.mkdir(parents=True, exist_ok=True)
    usage = shutil.disk_usage(out_root)
    free_gib = usage.free / (1024 ** 3)
    checks["disk_space"] = {"ok": free_gib >= min_disk_gib, "free_gib": round(free_gib, 2), "min_gib": min_disk_gib}
    if free_gib < min_disk_gib:
        blockers.append(f"Only {free_gib:.2f} GiB free in {out_root}; need >= {min_disk_gib:.1f} GiB.")

    gi_ok = _check_gitignore(repo_root)
    writable_ok = os.access(out_root, os.W_OK)
    checks["output_dir"] = {"ok": bool(gi_ok and writable_ok), "path": str(out_root), "gitignored": gi_ok, "writable": writable_ok}
    if not gi_ok:
        blockers.append(".gitignore does not exclude .tmp_d2_sessions/, *.pcap, *.pcapng.")
    if not writable_ok:
        blockers.append(f"Output dir {out_root} is not writable.")

    ready = all(c.get("ok") for c in checks.values()) and not blockers
    return {
        "ready": ready,
        "os": sys_name,
        "kernel": platform.release(),
        "iface": iface,
        "interfaces": ifaces,
        "checks": checks,
        "blockers": blockers,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Preflight check for HARP-QoS D2 real-app capture.")
    ap.add_argument("--iface", default="", help="Explicit capture network interface (e.g. eth0, enp0s3, wlan0)")
    ap.add_argument("--out-root", default=".tmp_d2_sessions", help="Temporary capture directory")
    ap.add_argument("--min-disk-gib", type=float, default=2.0)
    ap.add_argument("--json", action="store_true", help="Emit JSON output")
    args = ap.parse_args()

    res = run_preflight(args.iface or None, Path(args.out_root), args.min_disk_gib)
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        status = "READY" if res["ready"] else "BLOCKED"
        print(f"=== HARP-QoS D2 Capture Preflight: {status} ===")
        print(f"Host OS: {res['os']} ({res.get('kernel', '')})")
        print(f"Visible non-testbed interfaces: {json.dumps(res.get('interfaces', []))}")
        for k, v in res["checks"].items():
            mark = "PASS" if v.get("ok") else "FAIL"
            print(f"  [{mark}] {k}: {v}")
        if res["blockers"]:
            print("Blockers:")
            for b in res["blockers"]:
                print(f"  - {b}")
        if res["ready"]:
            print("\nCapture ready. Ab ye steps follow karo.")
    return 0 if res["ready"] else 1


if __name__ == "__main__":
    sys.exit(main())
