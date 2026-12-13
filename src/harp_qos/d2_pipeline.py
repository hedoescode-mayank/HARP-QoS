"""D2 human-assisted capture parser, privacy scrubber, and B0/B1/ML evaluator (Section 7).

Contracts:
- Parses ONLY L2-L4 headers inside snaplen <= 80 PCAP/PCAPNG captures (no payload ever stored).
- Correlates 5-tuples against 1-second endpoint socket->process snapshots, discarding ambiguous flows.
- Persists ONLY salted SHA-256 session/flow IDs, PacketMeta-derived histograms/summaries, and class labels.
- Refuses H5/ML generalization claims whenever any class has <40 flows or lacks 2-day session-grouped holdout.
"""
from __future__ import annotations

import hashlib
import ipaddress
import json
import os
import shutil
import socket
import statistics
import struct
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .classifier import CLASSES, Flow, classify
from .features import PacketMeta, build_histograms, flow_from_packets, hash_device_id

SESSION_PLAN: tuple[dict[str, Any], ...] = (
    {
        "id": "S1",
        "kind": "single",
        "label": "INTERACTIVE_REALTIME",
        "duration_s": 300,
        "open_app": "Google Chrome (Google Meet video call with another consenting participant; camera + mic ON)",
        "close_apps": "YouTube/Firefox/Edge, curl.exe downloads, OS updates",
        "activity": "Keep video + audio call active for the full 5 minutes.",
        "allowed_procs": ("chrome", "chromium"),
    },
    {
        "id": "S2",
        "kind": "single",
        "label": "STREAMING",
        "duration_s": 300,
        "open_app": "Firefox or Edge (YouTube video locked to 1080p, separate browser from Chrome Meet)",
        "close_apps": "Google Chrome / Meet, downloads, updates",
        "activity": "Play a continuous 1080p YouTube video (no scrubbing or idle pause) for 5 minutes.",
        "allowed_procs": ("firefox", "msedge"),
    },
    {
        "id": "S3",
        "kind": "single",
        "label": "BULK",
        "duration_s": 300,
        "open_app": "PowerShell / terminal curl.exe (or curl -L) downloading legitimate test binary to temp file",
        "close_apps": "Meet, YouTube, updates",
        "activity": "Run the supplied curl.exe test download continuously for the full 5 minutes.",
        "allowed_procs": ("curl", "curl.exe"),
    },
    {
        "id": "S4",
        "kind": "single",
        "label": "BEST_EFFORT",
        "duration_s": 300,
        "open_app": "Normal web browsing (docs/news tabs) or standard OS/app background metadata sync",
        "close_apps": "Meet calls, 1080p video streams, large curl downloads",
        "activity": "Browse normal web pages calmly (clicking a few pages every ~15-20s) for 5 minutes.",
        "allowed_procs": ("firefox", "msedge", "chrome", "apt", "apt-get", "winget", "svchost"),
    },
    {
        "id": "M1",
        "kind": "mixed",
        "label": "MIXED",
        "duration_s": 300,
        "open_app": "Chrome (Google Meet active call) AND PowerShell/curl.exe (large test download simultaneously)",
        "close_apps": "Firefox/Edge YouTube",
        "activity": "Run active Meet call + continuous curl download concurrently for 5 minutes.",
        "proc_map": {
            "chrome": "INTERACTIVE_REALTIME",
            "chromium": "INTERACTIVE_REALTIME",
            "curl": "BULK",
            "curl.exe": "BULK",
        },
    },
    {
        "id": "M2",
        "kind": "mixed",
        "label": "MIXED",
        "duration_s": 300,
        "open_app": "Firefox/Edge (YouTube 1080p) AND PowerShell/curl.exe (large download/update simultaneously)",
        "close_apps": "Chrome Meet",
        "activity": "Play 1080p YouTube + run curl download concurrently for 5 minutes.",
        "proc_map": {
            "firefox": "STREAMING",
            "msedge": "STREAMING",
            "curl": "BULK",
            "curl.exe": "BULK",
        },
    },
)

UNSEEN_SESSION_TEMPLATES: tuple[dict[str, Any], ...] = (
    {
        "id": "U1",
        "kind": "unseen",
        "label": "UNKNOWN",
        "duration_s": 300,
        "open_app": "Alternative unseen video-call app (e.g., Zoom / Teams / Jitsi, NEVER Chrome Meet)",
        "close_apps": "All S1-M2 training apps",
        "activity": "Hold a 5-minute call in an unseen call app (kept strictly for UNKNOWN / unseen holdout eval).",
    },
    {
        "id": "U2",
        "kind": "unseen",
        "label": "UNKNOWN",
        "duration_s": 300,
        "open_app": "Alternative unseen chat, streaming, or file-sync app (e.g., Slack/Discord/Syncthing/rclone)",
        "close_apps": "All S1-M2 training apps",
        "activity": "Use the unseen app normally for 5 minutes (unseen-app generalization evaluation only).",
    },
)


@dataclass(frozen=True)
class HeaderPacket:
    ts_s: float
    wire_len: int
    proto: str         # "tcp" | "udp"
    src_ip: str
    src_port: int
    dst_ip: str
    dst_port: int


def _parse_ethernet_l3_l4(frame: bytes, ts_s: float, wire_len: int) -> HeaderPacket | None:
    """Decode L2/L3/L4 headers strictly within captured frame bytes; ignore payload completely."""
    if len(frame) < 14:
        return None
    ethertype = struct.unpack_from("!H", frame, 12)[0]
    offset = 14
    if ethertype == 0x8100 and len(frame) >= 18:  # 802.1Q VLAN tag
        ethertype = struct.unpack_from("!H", frame, 16)[0]
        offset = 18

    if ethertype == 0x0800:  # IPv4
        if len(frame) < offset + 20:
            return None
        ihl = (frame[offset] & 0x0F) * 4
        if ihl < 20 or len(frame) < offset + ihl + 4:
            return None
        ip_proto = frame[offset + 9]
        src_ip = socket.inet_ntop(socket.AF_INET, frame[offset + 12 : offset + 16])
        dst_ip = socket.inet_ntop(socket.AF_INET, frame[offset + 16 : offset + 20])
        l4_off = offset + ihl
    elif ethertype == 0x86DD:  # IPv6
        if len(frame) < offset + 40 + 4:
            return None
        ip_proto = frame[offset + 6]
        src_ip = socket.inet_ntop(socket.AF_INET6, frame[offset + 8 : offset + 24])
        dst_ip = socket.inet_ntop(socket.AF_INET6, frame[offset + 24 : offset + 40])
        l4_off = offset + 40
    else:
        return None

    if ip_proto == 6:
        proto = "tcp"
    elif ip_proto == 17:
        proto = "udp"
    else:
        return None

    sport, dport = struct.unpack_from("!HH", frame, l4_off)
    return HeaderPacket(
        ts_s=ts_s,
        wire_len=wire_len,
        proto=proto,
        src_ip=src_ip,
        src_port=sport,
        dst_ip=dst_ip,
        dst_port=dport,
    )


def iter_pcap_packet_headers(path: str | Path) -> list[HeaderPacket]:
    """Read classic `.pcap` or `.pcapng` packet headers (`snaplen<=80` safe), returning no payload."""
    data = Path(path).read_bytes()
    if len(data) < 24:
        return []
    magic = data[:4]
    packets: list[HeaderPacket] = []

    if magic in (b"\xd4\xc3\xb2\xa1", b"\xa1\xb2\xc3\xd4", b"\x4d\x3c\xb2\xa1", b"\xa1\xb2\x3c\x4d"):
        endian = "<" if magic in (b"\xd4\xc3\xb2\xa1", b"\x4d\x3c\xb2\xa1") else ">"
        ns_res = magic in (b"\x4d\x3c\xb2\xa1", b"\xa1\xb2\x3c\x4d")
        pos = 24
        while pos + 16 <= len(data):
            ts_sec, ts_frac, incl_len, orig_len = struct.unpack_from(f"{endian}IIII", data, pos)
            pos += 16
            if pos + incl_len > len(data):
                break
            ts_s = ts_sec + (ts_frac / 1e9 if ns_res else ts_frac / 1e6)
            pkt = _parse_ethernet_l3_l4(data[pos : pos + incl_len], ts_s, orig_len)
            if pkt is not None:
                packets.append(pkt)
            pos += incl_len
        return packets

    if magic == b"\x0a\x0d\x0d\x0a":  # PCAPNG
        endian = "<" if data[8:12] == b"\x4d\x3c\x2b\x1a" else ">"
        pos = 0
        if_tsresol = 1e6
        while pos + 12 <= len(data):
            blk_type, blk_len = struct.unpack_from(f"{endian}II", data, pos)
            if blk_len < 12 or pos + blk_len > len(data):
                break
            body = data[pos + 8 : pos + blk_len - 4]
            if blk_type == 0x00000001 and len(body) >= 8:  # Interface Description Block
                # Scan options for if_tsresol (opt code 9) starting at offset 8
                opt_pos = 8
                while opt_pos + 4 <= len(body):
                    ocode, olen = struct.unpack_from(f"{endian}HH", body, opt_pos)
                    opt_pos += 4
                    if ocode == 0:
                        break
                    if ocode == 9 and olen >= 1 and opt_pos < len(body):
                        val = body[opt_pos]
                        if_tsresol = float(2 ** (val & 0x7F)) if (val & 0x80) else float(10 ** val)
                    opt_pos += ((olen + 3) // 4) * 4
            elif blk_type == 0x00000006 and len(body) >= 20:  # Enhanced Packet Block
                _if_id, ts_hi, ts_lo, cap_len, orig_len = struct.unpack_from(f"{endian}IIIII", body, 0)
                ts_s = ((ts_hi << 32) | ts_lo) / if_tsresol
                if 20 + cap_len <= len(body):
                    pkt = _parse_ethernet_l3_l4(body[20 : 20 + cap_len], ts_s, orig_len)
                    if pkt is not None:
                        packets.append(pkt)
            elif blk_type == 0x00000003 and len(body) >= 4:  # Simple Packet Block
                orig_len = struct.unpack_from(f"{endian}I", body, 0)[0]
                pkt = _parse_ethernet_l3_l4(body[4:], 0.0, orig_len)
                if pkt is not None:
                    packets.append(pkt)
            pos += blk_len
        return packets

    raise ValueError(f"Unsupported capture format magic={magic.hex()} in {path}")


def _b0_port_baseline(proto: str, remote_port: int, n_packets: int) -> str:
    if n_packets < 20:
        return "UNKNOWN"
    if proto == "udp" and remote_port in (3478, 3479, 5500, 19302):
        return "INTERACTIVE_REALTIME"
    if proto == "tcp" and remote_port in (80, 443):
        return "BEST_EFFORT"
    return "UNKNOWN"


def _normalize_proc(name: str) -> str:
    base = Path(name.strip().lower()).name
    return base.removesuffix(".exe")


def _label_for_socket(session_spec: dict[str, Any], proc_names: set[str]) -> tuple[str | None, bool]:
    """Return (label, is_ambiguous) from observed endpoint process names."""
    norms = {_normalize_proc(p) for p in proc_names if p}
    if not norms:
        return None, True
    kind = session_spec.get("kind", "single")
    if kind == "unseen":
        return "UNKNOWN", False
    if kind == "single":
        allowed = {_normalize_proc(p) for p in session_spec.get("allowed_procs", ())}
        matched = norms & allowed
        other = norms - allowed
        # Ambiguous if non-trivial competing foreground class process owns the same tuple
        if matched and not other:
            return str(session_spec["label"]), False
        return None, True
    if kind == "mixed":
        pmap = {_normalize_proc(k): v for k, v in session_spec.get("proc_map", {}).items()}
        unmapped = norms - set(pmap.keys())
        labels = {pmap[n] for n in norms if n in pmap}
        if len(labels) == 1 and not unmapped:
            return next(iter(labels)), False
        return None, True
    return None, True


def extract_and_purge_session(
    session_dir: str | Path,
    out_jsonl: str | Path,
    salt: bytes,
    delete_raw: bool = True,
) -> dict[str, Any]:
    """Extract sanitized D2 flow features from one session dir, verify output, then delete raw captures."""
    sdir = Path(session_dir)
    meta = json.loads((sdir / "session_meta.json").read_text(encoding="utf-8"))
    local_ips = {ipaddress.ip_address(ip).compressed for ip in meta.get("local_ips", []) if ip}
    session_id = str(meta["session_id"])
    spec = meta["session_spec"]
    capture_day = str(meta.get("start_utc", ""))[:10]

    # Load 1-second endpoint socket->process samples
    # Keyed by (proto, local_port, remote_ip, remote_port) -> set of process names
    sock_procs: dict[tuple[str, int, str, int], set[str]] = defaultdict(set)
    socks_path = sdir / "sockets_1s.jsonl"
    if socks_path.is_file():
        for ln in socks_path.read_text(encoding="utf-8").splitlines():
            if not ln.strip():
                continue
            row = json.loads(ln)
            proto = str(row.get("proto", "")).lower()
            lport = int(row.get("local_port", 0))
            rip = str(row.get("remote_ip", "")).strip()
            rport = int(row.get("remote_port", 0))
            pname = str(row.get("process_name", "")).strip()
            if rip:
                try:
                    rip = ipaddress.ip_address(rip).compressed
                except ValueError:
                    pass
            if proto and lport > 0 and pname:
                sock_procs[(proto, lport, rip, rport)].add(pname)
                sock_procs[(proto, lport, "*", 0)].add(pname)  # connected/unconnected UDP fallback

    pcap_candidates = [sdir / "packets.pcapng", sdir / "packets.pcap"]
    pcap_path = next((p for p in pcap_candidates if p.is_file()), None)
    if pcap_path is None:
        raise FileNotFoundError(f"No packets.pcap or packets.pcapng found in {sdir}")

    hdr_pkts = iter_pcap_packet_headers(pcap_path)
    grouped: dict[tuple[str, str, int, str, int], list[PacketMeta]] = defaultdict(list)
    for hp in hdr_pkts:
        try:
            sip = ipaddress.ip_address(hp.src_ip).compressed
            dip = ipaddress.ip_address(hp.dst_ip).compressed
        except ValueError:
            continue
        if sip in local_ips and dip not in local_ips:
            direction = 0
            lip, lport, rip, rport = sip, hp.src_port, dip, hp.dst_port
        elif dip in local_ips and sip not in local_ips:
            direction = 1
            lip, lport, rip, rport = dip, hp.dst_port, sip, hp.src_port
        else:
            continue
        grouped[(hp.proto, lip, lport, rip, rport)].append(
            PacketMeta(ts_s=hp.ts_s, size_bytes=hp.wire_len, direction=direction)
        )

    session_hash = hash_device_id(session_id, salt)
    ambiguous_discarded = 0
    written_rows: list[dict[str, Any]] = []
    class_counts: Counter[str] = Counter()

    for (proto, lip, lport, rip, rport), pmeta in grouped.items():
        if len(pmeta) < 5:
            continue
        procs = sock_procs.get((proto, lport, rip, rport)) or sock_procs.get((proto, lport, "*", 0)) or set()
        label, ambig = _label_for_socket(spec, procs)
        if ambig or label is None:
            ambiguous_discarded += 1
            continue

        hist = build_histograms(pmeta)
        full_flow = flow_from_packets(proto, pmeta)
        # Extract N=20/50/100 truncation prefixes strictly from header metadata
        prefix_flows = {}
        ordered = sorted(pmeta, key=lambda item: item.ts_s)
        for k_n in (20, 50, 100):
            if len(ordered) >= k_n:
                sub = ordered[:k_n]
                pf = flow_from_packets(proto, sub)
                prefix_flows[str(k_n)] = {
                    "b0_pred": _b0_port_baseline(proto, rport, k_n),
                    "b1_pred": classify(pf).label,
                    "flow": asdict(pf),
                }

        flow_key = f"{session_id}:{proto}:{lip}:{lport}->{rip}:{rport}"
        row = {
            "label": label,
            "session_kind": spec.get("kind", "single"),
            "session_hash": session_hash,
            "flow_hash": hash_device_id(flow_key, salt),
            "capture_day": capture_day,
            "is_unseen_app": spec.get("kind") == "unseen",
            "b0_full_pred": _b0_port_baseline(proto, rport, len(pmeta)),
            "flow": asdict(full_flow),
            "histograms": asdict(hist),
            "prefixes": prefix_flows,
        }
        written_rows.append(row)
        class_counts[label] += 1

    out_p = Path(out_jsonl)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    with out_p.open("a", encoding="utf-8") as f:
        for r in written_rows:
            f.write(json.dumps(r) + "\n")

    # Verify serialized JSONL integrity BEFORE removing temporary raw captures
    if written_rows:
        recheck = out_p.read_text(encoding="utf-8").splitlines()
        if len(recheck) < len(written_rows):
            raise RuntimeError("Feature output verification failed; preserving raw captures")

    purged: list[str] = []
    if delete_raw:
        for raw_f in (pcap_path, socks_path):
            if raw_f is not None and raw_f.is_file():
                raw_f.unlink()
                purged.append(raw_f.name)
        meta_path = sdir / "session_meta.json"
        if meta_path.is_file():
            sanitized_meta = {
                "session_hash": session_hash,
                "session_kind": spec.get("kind"),
                "capture_day": capture_day,
                "flows_extracted": len(written_rows),
                "ambiguous_flows_discarded": ambiguous_discarded,
                "purged_raw_files": purged,
            }
            meta_path.write_text(json.dumps(sanitized_meta, indent=2) + "\n", encoding="utf-8")

    return {
        "session_hash": session_hash,
        "session_kind": spec.get("kind"),
        "capture_day": capture_day,
        "packets_parsed": len(hdr_pkts),
        "flows_extracted": len(written_rows),
        "ambiguous_flows_discarded": ambiguous_discarded,
        "class_counts": dict(class_counts),
        "purged_raw_files": purged,
    }


def purge_temp_directory(tmp_dir: str | Path) -> None:
    """Safely remove residual temporary D2 raw captures once extracted & verified."""
    p = Path(tmp_dir)
    if p.exists():
        shutil.rmtree(p)


def _confusion_stats(pairs: list[tuple[str, str]]) -> dict[str, Any]:
    """Compute INTERACTIVE_REALTIME precision, coverage, macro-F1, and confusion matrix."""
    if not pairs:
        return {"n": 0, "coverage": 0.0, "interactive_precision": None, "macro_f1": None, "matrix": {}}
    matrix: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for yt, yp in pairs:
        matrix[yt][yp] += 1
    known_preds = [yp for _, yp in pairs]
    cov = sum(1 for p in known_preds if p != "UNKNOWN") / len(pairs)

    ir_tp = matrix["INTERACTIVE_REALTIME"]["INTERACTIVE_REALTIME"]
    ir_fp = sum(matrix[yt]["INTERACTIVE_REALTIME"] for yt in matrix if yt != "INTERACTIVE_REALTIME")
    ir_prec = (ir_tp / (ir_tp + ir_fp)) if (ir_tp + ir_fp) > 0 else None

    f1s: list[float] = []
    present_classes = [c for c in CLASSES if c != "UNKNOWN" and sum(matrix[c].values()) > 0]
    for cls in present_classes:
        tp = matrix[cls][cls]
        fp = sum(matrix[yt][cls] for yt in matrix if yt != cls)
        fn = sum(matrix[cls][yp] for yp in matrix[cls] if yp != cls)
        prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1s.append((2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0)

    return {
        "n": len(pairs),
        "coverage": round(cov, 4),
        "interactive_precision": round(ir_prec, 4) if ir_prec is not None else None,
        "macro_f1": round(statistics.mean(f1s), 4) if f1s else None,
        "matrix": {k: dict(v) for k, v in matrix.items()},
    }


def evaluate_d2_dataset(
    features_jsonl: str | Path,
    session_summaries: list[dict[str, Any]] | None = None,
    min_flows_per_class: int = 40,
    target_flows_per_class: int = 150,
) -> dict[str, Any]:
    """Evaluate B0 vs B1 (and session/day holdout validity) on sanitized D2 JSONL."""
    p = Path(features_jsonl)
    rows = [json.loads(ln) for ln in p.read_text(encoding="utf-8").splitlines() if ln.strip()] if p.is_file() else []
    train_eval_rows = [r for r in rows if not r.get("is_unseen_app")]
    unseen_rows = [r for r in rows if r.get("is_unseen_app")]

    class_counts = Counter(r["label"] for r in train_eval_rows)
    days = sorted({r.get("capture_day", "") for r in train_eval_rows if r.get("capture_day")})
    sessions_single = len({r["session_hash"] for r in train_eval_rows if r.get("session_kind") == "single"})
    sessions_mixed = len({r["session_hash"] for r in train_eval_rows if r.get("session_kind") == "mixed"})
    unseen_sessions = len({r["session_hash"] for r in unseen_rows})
    discarded = sum(s.get("ambiguous_flows_discarded", 0) for s in (session_summaries or []))

    # Full-flow B0 vs B1 metrics
    b0_pairs = [(r["label"], r["b0_full_pred"]) for r in train_eval_rows]
    b1_pairs = [(r["label"], classify(Flow(**r["flow"])).label) for r in train_eval_rows]
    unseen_b1_unknown_rate = (
        sum(1 for r in unseen_rows if classify(Flow(**r["flow"])).label == "UNKNOWN") / len(unseen_rows)
        if unseen_rows
        else None
    )

    # Prefix N=20, 50, 100 accuracy/coverage + time-to-decision
    prefix_eval = {}
    for k in ("20", "50", "100"):
        sub_b0 = [(r["label"], r["prefixes"][k]["b0_pred"]) for r in train_eval_rows if k in r.get("prefixes", {})]
        sub_b1 = [(r["label"], r["prefixes"][k]["b1_pred"]) for r in train_eval_rows if k in r.get("prefixes", {})]
        spans = [r["prefixes"][k]["flow"]["duration_s"] for r in train_eval_rows if k in r.get("prefixes", {})]
        prefix_eval[f"N={k}"] = {
            "count": len(sub_b1),
            "median_time_to_decision_s": round(statistics.median(spans), 3) if spans else None,
            "b0": _confusion_stats(sub_b0),
            "b1": _confusion_stats(sub_b1),
        }

    # Check minimum sample & multi-day holdout requirements for ML gate (H5)
    core_classes = ("INTERACTIVE_REALTIME", "STREAMING", "BULK", "BEST_EFFORT")
    min_cls_count = min((class_counts.get(c, 0) for c in core_classes), default=0)
    enough_min = min_cls_count >= min_flows_per_class
    enough_target = min_cls_count >= target_flows_per_class
    two_days_ok = len(days) >= 2
    two_unseen_ok = unseen_sessions >= 2
    ml_gate_valid = bool(enough_min and two_days_ok and two_unseen_ok)

    reasons: list[str] = []
    if not enough_min:
        reasons.append(f"min class flow count is {min_cls_count} (< {min_flows_per_class} minimum required)")
    if not two_days_ok:
        reasons.append(f"captured on {len(days)} day(s) (< 2 required for two-day holdout)")
    if not two_unseen_ok:
        reasons.append(f"only {unseen_sessions} unseen app session(s) tested (< 2 required)")

    return {
        "total_sanitized_flows": len(rows),
        "flows_per_class": dict(class_counts),
        "single_sessions": sessions_single,
        "mixed_sessions": sessions_mixed,
        "ambiguous_flows_discarded": discarded,
        "unseen_sessions": unseen_sessions,
        "unseen_flows": len(unseen_rows),
        "unseen_b1_unknown_rate": round(unseen_b1_unknown_rate, 4) if unseen_b1_unknown_rate is not None else None,
        "capture_days": days,
        "two_day_holdout_satisfied": two_days_ok,
        "target_150_per_class_met": enough_target,
        "ml_gate_valid": ml_gate_valid,
        "ml_gate_block_reasons": reasons,
        "b0_full": _confusion_stats(b0_pairs),
        "b1_full": _confusion_stats(b1_pairs),
        "by_packet_prefix": prefix_eval,
        "ephemeral_salt_used": os.environ.get("HARP_D2_SALT") is None,
    }


def make_default_salt() -> bytes:
    """Return process salt for hashing raw IDs (never persisted cleanly with PII)."""
    env = os.environ.get("HARP_D2_SALT")
    return hashlib.sha256(env.encode("utf-8")).digest() if env else os.urandom(16)
