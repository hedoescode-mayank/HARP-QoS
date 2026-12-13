"""Unit tests for the D2 capture header parser, privacy scrubber, preflight, and evaluator."""
from __future__ import annotations

import json
import socket
import struct
import subprocess
import sys
from pathlib import Path

from harp_qos.d2_pipeline import (
    evaluate_d2_dataset,
    extract_and_purge_session,
    iter_pcap_packet_headers,
    purge_temp_directory,
)


def _eth_ipv4_l4_frame(proto_num: int, src_ip: str, sport: int, dst_ip: str, dport: int, payload: bytes) -> tuple[bytes, int]:
    eth = b"\x00\x11\x22\x33\x44\x55\x66\x77\x88\x99\xaa\xbb\x08\x00"
    if proto_num == 6:  # TCP header (20B)
        l4 = struct.pack("!HHIIHHHH", sport, dport, 1, 0, 5 << 12, 65535, 0, 0)
    else:  # UDP header (8B)
        l4 = struct.pack("!HHHH", sport, dport, 8 + len(payload), 0)
    total_len = 20 + len(l4) + len(payload)
    ip_hdr = struct.pack(
        "!BBHHHBBH4s4s",
        0x45,
        0,
        total_len,
        1,
        0,
        64,
        proto_num,
        0,
        socket.inet_aton(src_ip),
        socket.inet_aton(dst_ip),
    )
    frame = eth + ip_hdr + l4 + payload
    # Simulate real snaplen=80 truncation on wire
    return frame[:80], len(frame)


def _eth_ipv6_udp_frame(src_ip: str, sport: int, dst_ip: str, dport: int, payload: bytes) -> tuple[bytes, int]:
    eth = b"\x00\x11\x22\x33\x44\x55\x66\x77\x88\x99\xaa\xbb\x86\xdd"
    l4 = struct.pack("!HHHH", sport, dport, 8 + len(payload), 0)
    ip6 = struct.pack(
        "!IHBB16s16s",
        0x60000000,
        len(l4) + len(payload),
        17,
        64,
        socket.inet_pton(socket.AF_INET6, src_ip),
        socket.inet_pton(socket.AF_INET6, dst_ip),
    )
    frame = eth + ip6 + l4 + payload
    return frame[:80], len(frame)


def _write_pcap(path: Path, records: list[tuple[float, bytes, int]]) -> None:
    buf = bytearray(struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, 80, 1))
    for ts_s, cap_bytes, wire_len in records:
        sec = int(ts_s)
        usec = round((ts_s - sec) * 1_000_000)
        buf.extend(struct.pack("<IIII", sec, usec, len(cap_bytes), wire_len))
        buf.extend(cap_bytes)
    path.write_bytes(bytes(buf))


def _pcapng_block(blk_type: int, body: bytes) -> bytes:
    pad = (-len(body)) % 4
    padded = body + (b"\x00" * pad)
    total_len = 12 + len(padded)
    return struct.pack("<II", blk_type, total_len) + padded + struct.pack("<I", total_len)


def _write_pcapng(path: Path, records: list[tuple[float, bytes, int]]) -> None:
    shb_body = struct.pack("<IHHq", 0x1A2B3C4D, 1, 0, -1)
    idb_body = struct.pack("<HHI", 1, 0, 80)  # LinkType=1 (Ethernet), snaplen=80
    out = bytearray(_pcapng_block(0x0A0D0D0A, shb_body) + _pcapng_block(0x00000001, idb_body))
    for ts_s, cap_bytes, wire_len in records:
        ts_us = round(ts_s * 1_000_000)
        ts_hi = (ts_us >> 32) & 0xFFFFFFFF
        ts_lo = ts_us & 0xFFFFFFFF
        epb_hdr = struct.pack("<IIIII", 0, ts_hi, ts_lo, len(cap_bytes), wire_len)
        out.extend(_pcapng_block(0x00000006, epb_hdr + cap_bytes))
    path.write_bytes(bytes(out))


def test_parse_pcap_and_pcapng_snaplen80_no_payload(tmp_path: Path) -> None:
    p4_cap, p4_wire = _eth_ipv4_l4_frame(17, "192.0.2.10", 51000, "198.51.100.20", 443, b"SECRET_PAYLOAD_DO_NOT_LEAK" + b"X" * 200)
    p6_cap, p6_wire = _eth_ipv6_udp_frame("2001:db8::1", 52000, "2001:4860:4860::8888", 19302, b"SECRET_V6" + b"Y" * 120)
    recs = [(100.25, p4_cap, p4_wire), (100.5, p6_cap, p6_wire)]

    pcap_f = tmp_path / "test.pcap"
    pcapng_f = tmp_path / "test.pcapng"
    _write_pcap(pcap_f, recs)
    _write_pcapng(pcapng_f, recs)

    for f in (pcap_f, pcapng_f):
        pkts = iter_pcap_packet_headers(f)
        assert len(pkts) == 2
        assert pkts[0].proto == "udp"
        assert pkts[0].src_ip == "192.0.2.10"
        assert pkts[0].dst_port == 443
        assert pkts[0].wire_len == p4_wire
        assert pkts[1].proto == "udp"
        assert pkts[1].src_ip == "2001:db8::1"
        assert pkts[1].dst_port == 19302


def test_extract_correlates_purges_raw_and_strips_pii(tmp_path: Path) -> None:
    sroot = tmp_path / "sessions"
    sdir = sroot / "M1_20261213T120000Z"
    sdir.mkdir(parents=True)
    local_ip = "192.0.2.10"

    records: list[tuple[float, bytes, int]] = []
    # Flow 1: Meet (chrome UDP, 30 bidirectional packets on high random port)
    for i in range(30):
        ts = 1000.0 + i * 0.02
        if i % 2 == 0:
            cap, wlen = _eth_ipv4_l4_frame(17, local_ip, 55111, "198.51.100.10", 49152, b"SECRET_MEET_" + b"A" * 120)
        else:
            cap, wlen = _eth_ipv4_l4_frame(17, "198.51.100.10", 49152, local_ip, 55111, b"SECRET_MEET_" + b"B" * 120)
        records.append((ts, cap, wlen))

    # Flow 2: Curl download (curl.exe TCP, 120 heavy inbound packets)
    for i in range(120):
        ts = 1000.0 + i * 0.1
        if i % 5 == 0:
            cap, wlen = _eth_ipv4_l4_frame(6, local_ip, 55222, "203.0.113.50", 443, b"SECRET_ACK_" + b"C" * 10)
        else:
            cap, wlen = _eth_ipv4_l4_frame(6, "203.0.113.50", 443, local_ip, 55222, b"SECRET_DL_" + b"D" * 1300)
        records.append((ts, cap, wlen))

    # Flow 3: Ambiguous flow (port 55999 owned by conflicting apps chrome + firefox -> MUST BE DISCARDED)
    for i in range(12):
        ts = 1001.0 + i * 0.05
        cap, wlen = _eth_ipv4_l4_frame(17, local_ip, 55999, "198.51.100.99", 443, b"SECRET_AMBIG_" + b"Z" * 100)
        records.append((ts, cap, wlen))

    _write_pcapng(sdir / "packets.pcapng", records)

    sock_rows = [
        {"ts_utc": "2026-12-13T12:00:01Z", "proto": "udp", "local_ip": local_ip, "local_port": 55111, "remote_ip": "*", "remote_port": 0, "process_name": "chrome.exe"},
        {"ts_utc": "2026-12-13T12:00:01Z", "proto": "tcp", "local_ip": local_ip, "local_port": 55222, "remote_ip": "203.0.113.50", "remote_port": 443, "process_name": "curl.exe"},
        {"ts_utc": "2026-12-13T12:00:01Z", "proto": "udp", "local_ip": local_ip, "local_port": 55999, "remote_ip": "*", "remote_port": 0, "process_name": "chrome.exe"},
        {"ts_utc": "2026-12-13T12:00:01Z", "proto": "udp", "local_ip": local_ip, "local_port": 55999, "remote_ip": "*", "remote_port": 0, "process_name": "firefox.exe"},
    ]
    (sdir / "sockets_1s.jsonl").write_text("\n".join(json.dumps(r) for r in sock_rows) + "\n", encoding="utf-8")

    meta = {
        "session_id": "M1_20261213T120000Z",
        "iface": "Wi-Fi",
        "local_ips": [local_ip],
        "start_utc": "2026-12-13T12:00:00Z",
        "stop_utc": "2026-12-13T12:05:00Z",
        "session_spec": {
            "id": "M1",
            "kind": "mixed",
            "label": "MIXED",
            "proc_map": {"chrome": "INTERACTIVE_REALTIME", "curl": "BULK", "curl.exe": "BULK"},
        },
    }
    (sdir / "session_meta.json").write_text(json.dumps(meta), encoding="utf-8")

    out_jsonl = tmp_path / "sanitized.jsonl"
    summary = extract_and_purge_session(sdir, out_jsonl, salt=b"unit-test-salt-1234", delete_raw=True)
    assert summary["flows_extracted"] == 2
    assert summary["ambiguous_flows_discarded"] == 1
    assert summary["class_counts"] == {"INTERACTIVE_REALTIME": 1, "BULK": 1}
    assert set(summary["purged_raw_files"]) == {"packets.pcapng", "sockets_1s.jsonl"}
    assert not (sdir / "packets.pcapng").exists()
    assert not (sdir / "sockets_1s.jsonl").exists()

    text = out_jsonl.read_text(encoding="utf-8")
    meta_after = (sdir / "session_meta.json").read_text(encoding="utf-8")
    for forbidden in (local_ip, "198.51.100.", "203.0.113.", "chrome", "curl", "SECRET_", "M1_20261213"):
        assert forbidden not in text
        assert forbidden not in meta_after

    eval_res = evaluate_d2_dataset(out_jsonl, session_summaries=[summary])
    assert eval_res["total_sanitized_flows"] == 2
    assert eval_res["mixed_sessions"] == 1
    assert eval_res["ambiguous_flows_discarded"] == 1
    assert eval_res["ml_gate_valid"] is False
    assert len(eval_res["ml_gate_block_reasons"]) == 3
    assert eval_res["by_packet_prefix"]["N=20"]["count"] == 2
    assert eval_res["by_packet_prefix"]["N=100"]["count"] == 1

    purge_temp_directory(sroot)
    assert not sroot.exists()


def test_ml_gate_validates_two_days_and_min_40_per_class(tmp_path: Path) -> None:
    out_jsonl = tmp_path / "full.jsonl"
    rows = []
    classes = ["INTERACTIVE_REALTIME", "STREAMING", "BULK", "BEST_EFFORT"]
    for idx in range(42):
        day = "2026-12-13" if idx % 2 == 0 else "2026-12-14"
        for cls in classes:
            rows.append({
                "label": cls,
                "session_kind": "single",
                "session_hash": f"s_{cls}_{day}",
                "flow_hash": f"f_{cls}_{idx}",
                "capture_day": day,
                "is_unseen_app": False,
                "b0_full_pred": "BEST_EFFORT",
                "flow": {
                    "proto": "udp" if cls == "INTERACTIVE_REALTIME" else "tcp",
                    "packets": 60,
                    "duration_s": 5.0 if cls == "INTERACTIVE_REALTIME" else 12.0,
                    "mean_pkt_bytes": 180.0 if cls == "INTERACTIVE_REALTIME" else 1250.0,
                    "pps": 12.0 if cls == "INTERACTIVE_REALTIME" else 5.0,
                    "rate_mbps": 0.2 if cls == "INTERACTIVE_REALTIME" else 12.0,
                    "down_up_ratio": 1.0 if cls == "INTERACTIVE_REALTIME" else 12.0,
                },
                "prefixes": {},
            })
    for uid in ("U1", "U2"):
        rows.append({
            "label": "UNKNOWN",
            "session_kind": "unseen",
            "session_hash": f"unseen_{uid}",
            "flow_hash": f"uf_{uid}",
            "capture_day": "2026-12-14",
            "is_unseen_app": True,
            "b0_full_pred": "UNKNOWN",
            "flow": {"proto": "tcp", "packets": 15, "duration_s": 1.0, "mean_pkt_bytes": 100.0, "pps": 15.0, "rate_mbps": 0.01, "down_up_ratio": 1.0},
            "prefixes": {},
        })
    out_jsonl.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    res = evaluate_d2_dataset(out_jsonl)
    assert res["two_day_holdout_satisfied"] is True
    assert res["ml_gate_valid"] is True
    assert res["target_150_per_class_met"] is False
    assert res["unseen_sessions"] == 2
    assert res["unseen_b1_unknown_rate"] == 1.0


def test_preflight_blocks_without_explicit_iface() -> None:
    proc = subprocess.run(
        [sys.executable, "scripts/d2_preflight.py"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode != 0
    assert "BLOCKED" in proc.stdout
    assert "Capture ready. Ab ye steps follow karo." not in proc.stdout
