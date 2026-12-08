"""Tests for the LAN-bound Intent API (docs/06_LEASES_API.md, SWARM_PLAN T-A)."""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from harp_qos.api import TokenPermissionError, create_app, ensure_token_file, load_tokens
from harp_qos.lease import FakeClock, LeaseManager


def _make_token_file(tmp_path: Path, content: str, mode: int = 0o600) -> Path:
    p = tmp_path / "api.token"
    p.write_text(content, encoding="utf-8")
    os.chmod(p, mode)
    return p


def _make_client(tmp_path: Path, *, rate_limit: int = 60):
    clock = FakeClock()
    mgr = LeaseManager(
        clock=clock,
        devices={"laptop": "alice", "tv": "bob"},
        state_file=str(tmp_path / "leases.json"),
        audit_file=str(tmp_path / "audit.jsonl"),
        boot_id="boot-test",
    )
    tok_file = _make_token_file(
        tmp_path,
        json.dumps({
            "tok-admin-ex": {"caller": "admin", "role": "admin"},
            "tok-alice-ex": {"caller": "alice", "role": "member"},
            "tok-bob-ex": {"caller": "bob", "role": "member"},
            "tok-guest-ex": {"caller": "guest1", "role": "guest"},
        }),
        mode=0o600,
    )
    app = create_app(
        mgr,
        token_path=tok_file,
        correction_file=tmp_path / "corrections.jsonl",
        rate_limit=rate_limit,
        rate_window_s=60.0,
    )
    return TestClient(app), mgr, clock, tmp_path


def test_token_permissions_and_repo_guard(tmp_path: Path):
    bad = _make_token_file(tmp_path, "example-token-value\n", mode=0o644)
    with pytest.raises(TokenPermissionError):
        load_tokens(bad)

    good = ensure_token_file(tmp_path / "generated.token")
    assert len(good) >= 32
    assert (os.stat(tmp_path / "generated.token").st_mode & 0o777) == 0o600

    repo_root = Path(__file__).resolve().parents[1]
    with pytest.raises(ValueError):
        ensure_token_file(repo_root / "bad.token")


def test_intent_lifecycle_auth_and_409_conflict(tmp_path: Path):
    client, _mgr, clock, _ = _make_client(tmp_path)

    # Missing or invalid bearer token -> 401
    assert client.get("/v1/intents").status_code == 401
    assert client.get("/v1/intents", headers={"Authorization": "Bearer wrong"}).status_code == 401

    # Guest cannot create leases -> 403
    r = client.post(
        "/v1/intents",
        headers={"Authorization": "Bearer tok-guest-ex"},
        json={"device_id": "laptop", "profile": "interactive_realtime", "ttl_seconds": 120},
    )
    assert r.status_code == 403

    # Bob cannot lease Alice's device -> 403
    r = client.post(
        "/v1/intents",
        headers={"Authorization": "Bearer tok-bob-ex"},
        json={"device_id": "laptop", "profile": "interactive_realtime", "ttl_seconds": 120},
    )
    assert r.status_code == 403

    # Alice leases her laptop -> 201
    r1 = client.post(
        "/v1/intents",
        headers={"Authorization": "Bearer tok-alice-ex"},
        json={"device_id": "laptop", "profile": "interactive_realtime", "ttl_seconds": 120},
    )
    assert r1.status_code == 201
    body1 = r1.json()
    assert body1["applied"] == {"tin": "voice", "threshold_pct": 25.0}
    assert body1["scope"] == "class"
    lid1 = body1["lease_id"]

    # Conflicting profile on same device -> 409 with holder IDs
    r_conf = client.post(
        "/v1/intents",
        headers={"Authorization": "Bearer tok-alice-ex"},
        json={"device_id": "laptop", "profile": "background", "ttl_seconds": 120},
    )
    assert r_conf.status_code == 409
    assert lid1 in r_conf.json()["detail"]["holders"]

    # Second same-profile lease allowed (MAX_PER_DEVICE == 2)
    r2 = client.post(
        "/v1/intents",
        headers={"Authorization": "Bearer tok-alice-ex"},
        json={"device_id": "laptop", "profile": "interactive_realtime", "ttl_seconds": 120},
    )
    assert r2.status_code == 201
    lid2 = r2.json()["lease_id"]

    # Third concurrent lease -> 409 listing both holders
    r3 = client.post(
        "/v1/intents",
        headers={"Authorization": "Bearer tok-admin-ex"},
        json={"device_id": "laptop", "profile": "interactive_realtime", "ttl_seconds": 120},
    )
    assert r3.status_code == 409
    assert set(r3.json()["detail"]["holders"]) == {lid1, lid2}

    # GET lists active leases
    gl = client.get("/v1/intents", headers={"Authorization": "Bearer tok-alice-ex"})
    assert gl.status_code == 200
    assert {x["lease_id"] for x in gl.json()["intents"]} == {lid1, lid2}

    # Bob cannot cancel Alice's lease -> 403; Alice can cancel -> 200
    assert client.delete(
        f"/v1/intents/{lid1}", headers={"Authorization": "Bearer tok-bob-ex"}
    ).status_code == 403
    assert client.delete(
        f"/v1/intents/{lid1}", headers={"Authorization": "Bearer tok-alice-ex"}
    ).status_code == 200
    assert client.delete(
        f"/v1/intents/{lid1}", headers={"Authorization": "Bearer tok-alice-ex"}
    ).status_code == 404

    # Advance fake clock past TTL -> second lease expires cleanly
    clock.advance(121.0)
    gl2 = client.get("/v1/intents", headers={"Authorization": "Bearer tok-admin-ex"})
    assert gl2.json()["intents"] == []
    events = [json.loads(line)["event"] for line in (tmp_path / "audit.jsonl").read_text().splitlines()]
    assert "create" in events and "cancel" in events and "expire" in events


def test_flow_correction_endpoint_and_rate_limit(tmp_path: Path):
    client, _, clock, _ = _make_client(tmp_path, rate_limit=3)
    h = {"Authorization": "Bearer tok-admin-ex"}

    rc = client.post(
        "/v1/flows/flow-abc123/correction",
        headers=h,
        json={"class": "BULK", "ttl_seconds": 1800, "metadata": {"proto": "udp", "pps": 40}},
    )
    assert rc.status_code == 201
    data = rc.json()
    assert data["flow_id"] == "flow-abc123"
    assert data["class"] == "BULK"
    assert data["retrained_online"] is False

    # Persisted labelled example for offline eval
    saved = [json.loads(x) for x in (tmp_path / "corrections.jsonl").read_text().splitlines()]
    assert len(saved) == 1 and saved[0]["label"] == "BULK"

    # Rate limit triggers 429 after 3 requests within window
    assert client.get("/v1/intents", headers=h).status_code == 200
    assert client.get("/v1/intents", headers=h).status_code == 200
    assert client.get("/v1/intents", headers=h).status_code == 429
    clock.advance(61.0)
    assert client.get("/v1/intents", headers=h).status_code == 200
