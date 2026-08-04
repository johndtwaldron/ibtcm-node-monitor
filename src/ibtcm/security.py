"""Small, dependency-free capability tokens for the bounded demo API.

These tokens are not user accounts. They prevent blind cross-site job submission
and expire quickly; the server still enforces a global one-job-at-a-time lock and
an allowlist of non-configurable scenarios.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import threading
import time
from dataclasses import dataclass, field


def _encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")


def _decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


@dataclass
class SessionAuthority:
    """Issues short-lived signed capabilities for starting demo jobs."""

    ttl_seconds: int = 900
    secret: bytes = field(default_factory=lambda: secrets.token_bytes(32))

    @classmethod
    def from_environment(cls, ttl_seconds: int = 900) -> "SessionAuthority":
        configured = os.getenv("IBTCM_SESSION_SECRET")
        if configured is None:
            return cls(ttl_seconds=ttl_seconds)
        secret = configured.encode("utf-8")
        if len(secret) < 32:
            raise ValueError("IBTCM_SESSION_SECRET must contain at least 32 UTF-8 bytes")
        return cls(ttl_seconds=ttl_seconds, secret=secret)

    def issue(self, now: int | None = None) -> dict:
        issued_at = int(time.time() if now is None else now)
        payload = {
            "iat": issued_at,
            "exp": issued_at + self.ttl_seconds,
            "nonce": secrets.token_urlsafe(12),
            "scope": "job:start",
        }
        encoded = _encode(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8"))
        signature = _encode(hmac.new(self.secret, encoded.encode("ascii"), hashlib.sha256).digest())
        return {"token": f"{encoded}.{signature}", "expires_at": payload["exp"]}

    def verify(self, token: str | None, now: int | None = None) -> bool:
        if not token or token.count(".") != 1:
            return False
        encoded, supplied = token.split(".", 1)
        expected = _encode(hmac.new(self.secret, encoded.encode("ascii"), hashlib.sha256).digest())
        if not hmac.compare_digest(supplied, expected):
            return False
        try:
            payload = json.loads(_decode(encoded))
            current = int(time.time() if now is None else now)
            return payload["scope"] == "job:start" and payload["iat"] <= current <= payload["exp"]
        except (ValueError, KeyError, TypeError, json.JSONDecodeError):
            return False


@dataclass
class JobAdmissionGate:
    """Small in-memory per-client cooldown in addition to the global job lock."""

    cooldown_seconds: int = 120
    max_clients: int = 2048
    _accepted_at: dict[str, float] = field(default_factory=dict, init=False, repr=False)
    _lock: threading.Lock = field(default_factory=threading.Lock, init=False, repr=False)

    def retry_after(self, client_id: str, now: float | None = None) -> int:
        current = time.monotonic() if now is None else now
        with self._lock:
            accepted = self._accepted_at.get(client_id)
            if accepted is None:
                return 0
            remaining = self.cooldown_seconds - (current - accepted)
            return max(0, int(remaining + 0.999))

    def record(self, client_id: str, now: float | None = None) -> None:
        current = time.monotonic() if now is None else now
        with self._lock:
            if len(self._accepted_at) >= self.max_clients:
                oldest = min(self._accepted_at, key=self._accepted_at.get)
                del self._accepted_at[oldest]
            self._accepted_at[client_id] = current
