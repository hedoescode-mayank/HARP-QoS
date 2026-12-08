"""LAN-bound Intent API & misclassification correction surface (docs/06_LEASES_API.md).

Contracts:
- Wraps LeaseManager without modifying its pure logic.
- Reads bearer token(s) from a 0600 file located OUTSIDE the git repository.
- Supports POST/GET/DELETE /v1/intents and POST /v1/flows/{flow_id}/correction.
- Fails loudly on missing or overly permissive token files (mode & 0o077 != 0).
"""
from __future__ import annotations

import hmac
import ipaddress
import json
import logging
import os
import secrets
import stat
from collections import deque
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import Depends, FastAPI, Header, HTTPException, Request, status
from pydantic import BaseModel, Field

from .classifier import CLASSES
from .lease import TTL_DEFAULT, TTL_MAX, TTL_MIN, AuthError, ConflictError, Lease, LeaseManager

LOG = logging.getLogger(__name__)

_REPO_ROOT = Path(__file__).resolve().parents[2]


class TokenPermissionError(PermissionError):
    """Raised when a bearer token file has permissions looser than 0600."""


def _assert_outside_repo(path: Path) -> None:
    resolved = path.resolve()
    if resolved == _REPO_ROOT or _REPO_ROOT in resolved.parents:
        raise ValueError(f"token path {resolved} must live OUTSIDE repository {_REPO_ROOT}")


def ensure_token_file(path: str | Path) -> str:
    """Create a 0600 bearer token file outside the repository if absent; return token string."""
    p = Path(path)
    _assert_outside_repo(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists():
        tokens = load_tokens(p)
        return next(iter(tokens))
    token = secrets.token_urlsafe(32)
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        os.write(fd, (token + "\n").encode("utf-8"))
    finally:
        os.close(fd)
    os.chmod(p, 0o600)
    LOG.info("created 0600 bearer token file at %s", p)
    return token


def load_tokens(path: str | Path) -> dict[str, tuple[str, str]]:
    """Load bearer token(s) -> {token: (caller_id, role)} after enforcing 0600 permissions."""
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError(f"token file not found: {p}")
    mode = stat.S_IMODE(p.stat().st_mode)
    if mode & 0o077:
        raise TokenPermissionError(f"token file {p} has insecure mode {oct(mode)}; require 0600")
    raw = p.read_text(encoding="utf-8").strip()
    if not raw:
        raise ValueError(f"token file {p} is empty")
    if raw.startswith("{"):
        parsed = json.loads(raw)
        if not isinstance(parsed, dict) or not parsed:
            raise ValueError(f"invalid token map in {p}")
        out: dict[str, tuple[str, str]] = {}
        for tok, meta in parsed.items():
            caller = str(meta["caller"])
            role = str(meta["role"])
            out[str(tok)] = (caller, role)
        return out
    return {raw: ("admin", "admin")}


class RateLimiter:
    """Fixed-window/sliding-window per-caller request rate limiter using injectable clock."""

    def __init__(self, max_requests: int, window_s: float, clock: Any):
        self.max_requests = max_requests
        self.window_s = window_s
        self.clock = clock
        self._hits: dict[str, deque[float]] = {}

    def allow(self, key: str) -> bool:
        now = self.clock.monotonic()
        q = self._hits.setdefault(key, deque())
        while q and now - q[0] >= self.window_s:
            q.popleft()
        if len(q) >= self.max_requests:
            return False
        q.append(now)
        return True


class CorrectionStore:
    """Stores flow classification TTL overrides and labelled metadata examples (never retrains)."""

    def __init__(self, clock: Any, output_file: str | Path | None = None):
        self.clock = clock
        self.output_file = Path(output_file) if output_file else None
        self.overrides: dict[str, tuple[str, float]] = {}

    def add(
        self,
        flow_id: str,
        label: str,
        ttl_seconds: int,
        caller: str,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        if label not in CLASSES or label == "UNKNOWN":
            raise ValueError(f"invalid correction class {label!r}")
        if not TTL_MIN <= ttl_seconds <= TTL_MAX:
            raise ValueError(f"ttl_seconds must be {TTL_MIN}..{TTL_MAX}")
        now_m = self.clock.monotonic()
        now_w = self.clock.wall()
        self.overrides[flow_id] = (label, now_m + ttl_seconds)
        expires_iso = datetime.fromtimestamp(now_w + ttl_seconds, tz=timezone.utc).isoformat()
        record = {
            "ts": now_w,
            "flow_id": flow_id,
            "label": label,
            "ttl_seconds": ttl_seconds,
            "caller": caller,
            "metadata": metadata or {},
        }
        if self.output_file:
            self.output_file.parent.mkdir(parents=True, exist_ok=True)
            with self.output_file.open("a", encoding="utf-8") as f:
                f.write(json.dumps(record) + "\n")
        return {
            "flow_id": flow_id,
            "class": label,
            "ttl_seconds": ttl_seconds,
            "expires_at": expires_iso,
            "retrained_online": False,
        }

    def active_override(self, flow_id: str) -> str | None:
        item = self.overrides.get(flow_id)
        if not item:
            return None
        label, deadline = item
        if self.clock.monotonic() >= deadline:
            del self.overrides[flow_id]
            return None
        return label


class IntentCreateRequest(BaseModel):
    device_id: str = Field(min_length=1, max_length=64)
    profile: str
    scope: str = "class"
    ttl_seconds: int = TTL_DEFAULT


class FlowCorrectionRequest(BaseModel):
    label: str = Field(alias="class")
    ttl_seconds: int = 1800
    metadata: dict[str, Any] | None = None

    model_config = {"populate_by_name": True}


def _lease_dict(ls: Lease) -> dict[str, Any]:
    d = asdict(ls)
    d["expires_at"] = datetime.fromtimestamp(ls.expires_wall, tz=timezone.utc).isoformat()
    d["applied"] = {"tin": ls.tin, "threshold_pct": ls.threshold_pct}
    return d


def create_app(
    lease_manager: LeaseManager,
    token_path: str | Path,
    correction_file: str | Path | None = None,
    rate_limit: int = 60,
    rate_window_s: float = 60.0,
) -> FastAPI:
    """Build the FastAPI Intent API app backed by LeaseManager and a 0600 bearer token file."""
    tokens = load_tokens(token_path)
    limiter = RateLimiter(rate_limit, rate_window_s, lease_manager.clock)
    corrections = CorrectionStore(lease_manager.clock, correction_file)
    app = FastAPI(title="HARP-QoS Intent API", version="0.1.0")
    app.state.lease_manager = lease_manager
    app.state.corrections = corrections

    def authenticate(
        request: Request,
        authorization: str | None = Header(default=None),
    ) -> tuple[str, str]:
        if not authorization or not authorization.startswith("Bearer "):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="missing bearer token",
            )
        presented = authorization.removeprefix("Bearer ").strip()
        matched: tuple[str, str] | None = None
        for tok, identity in tokens.items():
            if hmac.compare_digest(presented, tok):
                matched = identity
                break
        if matched is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="invalid bearer token",
            )
        client_host = request.client.host if request.client else "unknown"
        if not limiter.allow(f"{matched[0]}:{client_host}"):
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="rate limit exceeded",
            )
        return matched

    @app.post("/v1/intents", status_code=status.HTTP_201_CREATED)
    def create_intent(
        req: IntentCreateRequest,
        identity: tuple[str, str] = Depends(authenticate),
    ) -> dict[str, Any]:
        caller, role = identity
        try:
            ls = lease_manager.create(
                caller=caller,
                role=role,
                device_id=req.device_id,
                profile=req.profile,
                scope=req.scope,
                ttl=req.ttl_seconds,
            )
        except AuthError as exc:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
        except ConflictError as exc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={"message": str(exc), "holders": exc.holders},
            ) from exc
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
            ) from exc
        return _lease_dict(ls)

    @app.get("/v1/intents")
    def list_intents(
        device_id: str | None = None,
        _identity: tuple[str, str] = Depends(authenticate),
    ) -> dict[str, Any]:
        return {"intents": [_lease_dict(ls) for ls in lease_manager.active(device_id)]}

    @app.delete("/v1/intents/{lease_id}")
    def delete_intent(
        lease_id: str,
        identity: tuple[str, str] = Depends(authenticate),
    ) -> dict[str, Any]:
        caller, role = identity
        try:
            lease_manager.cancel(lease_id, caller=caller, role=role)
        except KeyError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail=f"lease {lease_id} not found"
            ) from exc
        except AuthError as exc:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
        return {"cancelled": lease_id}

    @app.post("/v1/flows/{flow_id}/correction", status_code=status.HTTP_201_CREATED)
    def correct_flow(
        flow_id: str,
        req: FlowCorrectionRequest,
        identity: tuple[str, str] = Depends(authenticate),
    ) -> dict[str, Any]:
        caller, role = identity
        if role == "guest":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="guests cannot submit flow corrections",
            )
        try:
            return corrections.add(
                flow_id=flow_id,
                label=req.label,
                ttl_seconds=req.ttl_seconds,
                caller=caller,
                metadata=req.metadata,
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
            ) from exc

    return app


def _validate_bind_host(host: str) -> None:
    ip = ipaddress.ip_address(host)
    if ip.is_unspecified:
        raise ValueError(f"refusing wildcard bind {host!r}; bind to LAN or loopback address")


def serve(
    lease_manager: LeaseManager,
    token_path: str | Path,
    host: str = "127.0.0.1",
    port: int = 8443,
    correction_file: str | Path | None = None,
) -> None:
    """Start the LAN-bound HTTP Intent API server."""
    _validate_bind_host(host)
    app = create_app(lease_manager, token_path=token_path, correction_file=correction_file)
    uvicorn.run(app, host=host, port=port, log_level="info")
