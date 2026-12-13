#!/usr/bin/env python3
"""Guided Linux D2 real-app capture orchestrator (Section 7 Parts A, B, C, D).

Captures:
- explicit --iface only (never guesses)
- snaplen=80 header-only PCAPNG/PCAP with own-host BPF filter
- 1-second endpoint socket->process polling (ss -H -tunap)
- automated UTC session boundaries & guided countdowns
"""
from __future__ import annotations

import argparse
import json
import re
import signal
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from d2_preflight import run_preflight  # type: ignore[import-not-found]

from harp_qos.d2_pipeline import SESSION_PLAN, UNSEEN_SESSION_TEMPLATES

_PROC_RE = re.compile(r'users:\(\("([^"]+)"')
_CURL_TEST_URL = "https://ash-speed.hetzner.com/1GB.bin"
_CURL_TEMP_FILE = "/tmp/harp_curl_test.bin"


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_ss_addr(addr: str) -> tuple[str, int]:
    addr = addr.strip()
    if addr.startswith("["):
        ip_part, _, port_part = addr[1:].rpartition("]:")
        return ip_part.split("%", 1)[0], (int(port_part) if port_part.isdigit() else 0)
    ip_part, _, port_part = addr.rpartition(":")
    if not ip_part:
        return "", 0
    return ip_part.split("%", 1)[0], (int(port_part) if port_part.isdigit() else 0)


def sample_ss_sockets(out_fh: Any, stop_evt: threading.Event) -> None:
    """Poll host TCP/UDP sockets via `ss` every 1.0s and append JSONL records."""
    while not stop_evt.is_set():
        ts_utc = _utc_now_iso()
        res = subprocess.run(
            ["ss", "-H", "-n", "-t", "-u", "-a", "-p"],
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
        for line in (res.stdout or "").splitlines():
            parts = line.split()
            if len(parts) < 6:
                continue
            proto = parts[0].lower()
            if proto not in ("tcp", "udp"):
                continue
            lip, lport = _parse_ss_addr(parts[4])
            rip, rport = _parse_ss_addr(parts[5])
            m = _PROC_RE.search(line)
            pname = m.group(1) if m else ""
            if lport <= 0 or not pname:
                continue
            rec = {
                "ts_utc": ts_utc,
                "proto": proto,
                "local_ip": lip,
                "local_port": lport,
                "remote_ip": "" if rip == "*" else rip,
                "remote_port": rport,
                "process_name": pname,
            }
            out_fh.write(json.dumps(rec) + "\n")
        out_fh.flush()
        stop_evt.wait(1.0)


def _host_bpf_filter(ips: list[str]) -> str:
    clauses = []
    for ip in ips:
        clauses.append(f"host {ip}")
    return " or ".join(clauses)


def run_one_session(
    spec: dict[str, Any],
    iface: str,
    local_ips: list[str],
    cap_bin: str,
    out_root: Path,
    duration_s: int,
    non_interactive: bool,
) -> Path:
    sid = spec["id"]
    print("\n" + "=" * 72)
    print(f"SESSION {sid}  |  Label: {spec['label']}  |  Duration: {duration_s}s ({duration_s/60:.1f} min)")
    print(f"  1. OPEN      : {spec['open_app']}")
    print(f"  2. CLOSE     : {spec['close_apps']}")
    if sid in ("S3", "M1", "M2"):
        print("  3. DOWNLOAD  : Run in another terminal:")
        print(f"     while true; do curl -L -o {_CURL_TEMP_FILE} {_CURL_TEST_URL} || break; done")
        print(f"     (Test file ~1 GB public test asset; delete {_CURL_TEMP_FILE} when done)")
    print(f"  4. ACTIVITY  : {spec['activity']}")
    print("=" * 72)

    if not non_interactive:
        input(f"[{sid}] Confirm apps are ready, then press ENTER to START {duration_s}s capture...")

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    session_id = f"{sid}_{stamp}"
    sdir = out_root / session_id
    sdir.mkdir(parents=True, exist_ok=True)

    bpf = _host_bpf_filter(local_ips)
    if Path(cap_bin).name == "dumpcap":
        pcap_file = sdir / "packets.pcapng"
        cap_cmd = [cap_bin, "-q", "-i", iface, "-s", "80", "-f", bpf, "-w", str(pcap_file)]
    else:
        pcap_file = sdir / "packets.pcap"
        cap_cmd = [cap_bin, "-q", "-i", iface, "-s", "80", "-nn", "-w", str(pcap_file), bpf]

    socks_path = sdir / "sockets_1s.jsonl"
    stop_evt = threading.Event()
    start_utc = _utc_now_iso()
    cap_proc: subprocess.Popen[str] | None = None
    sock_thread: threading.Thread | None = None

    with socks_path.open("w", encoding="utf-8") as sock_fh:
        try:
            cap_proc = subprocess.Popen(cap_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
            sock_thread = threading.Thread(target=sample_ss_sockets, args=(sock_fh, stop_evt), daemon=True)
            sock_thread.start()
            t_end = time.monotonic() + duration_s
            while time.monotonic() < t_end:
                rem = max(0, round(t_end - time.monotonic()))
                print(f"\r[{sid}] Capturing... {rem:3d}s remaining ", end="", flush=True)
                time.sleep(min(1.0, max(0.05, t_end - time.monotonic())))
            print(f"\r[{sid}] Interval complete! Stopping capture...        ")
        except KeyboardInterrupt:
            print(f"\n[{sid}] Interrupted; cleanly stopping capture...")
        finally:
            stop_evt.set()
            if sock_thread is not None:
                sock_thread.join(timeout=3.0)
            if cap_proc is not None and cap_proc.poll() is None:
                cap_proc.send_signal(signal.SIGTERM)
                try:
                    cap_proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    cap_proc.kill()
                    cap_proc.wait(timeout=3)

    stop_utc = _utc_now_iso()
    meta = {
        "session_id": session_id,
        "iface": iface,
        "local_ips": local_ips,
        "start_utc": start_utc,
        "stop_utc": stop_utc,
        "snaplen": 80,
        "bpf_filter": bpf,
        "session_spec": spec,
    }
    (sdir / "session_meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    print(f"[{sid}] STOP your activity now. Cleanly saved temporary session to {sdir}")
    if sid in ("S3", "M1", "M2"):
        print(f"     Stop curl (Ctrl+C) and delete {_CURL_TEMP_FILE} before next session.")
    return sdir


def main() -> int:
    ap = argparse.ArgumentParser(description="Guided Linux D2 capture runner (Section 7).")
    ap.add_argument("--iface", required=True, help="Explicit host network interface name")
    ap.add_argument("--out-root", default=".tmp_d2_sessions")
    ap.add_argument("--duration-s", type=int, default=300)
    ap.add_argument("--sessions", nargs="*", help="Subset of session IDs (default: S1 S2 S3 S4 M1 M2)")
    ap.add_argument("--include-unseen", action="store_true", help="Also run unseen U1 and U2 evaluation sessions")
    ap.add_argument("--non-interactive", action="store_true")
    args = ap.parse_args()

    out_root = Path(args.out_root)
    pf = run_preflight(args.iface, out_root)
    if not pf["ready"]:
        print("Preflight BLOCKED — cannot capture cleanly on this machine:")
        for b in pf["blockers"]:
            print(f"  - {b}")
        return 1

    print("Capture ready. Ab ye steps follow karo.")
    iface_info = pf["checks"]["interface"]["detail"]
    local_ips = list(iface_info["ips"])
    cap_bin = str(pf["checks"]["capture_permission"]["binary"])

    plan = list(SESSION_PLAN) + (list(UNSEEN_SESSION_TEMPLATES) if args.include_unseen else [])
    if args.sessions:
        wanted = set(args.sessions)
        plan = [s for s in plan if s["id"] in wanted]

    for spec in plan:
        run_one_session(spec, args.iface, local_ips, cap_bin, out_root, args.duration_s, args.non_interactive)

    print("\nAll scheduled capture sessions complete.")
    print("Next step: extract sanitized flow metadata & purge raw PCAPs:")
    print(f"  PYTHONPATH=src .venv/bin/python scripts/d2_extract_and_eval.py --sessions-dir {out_root}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
