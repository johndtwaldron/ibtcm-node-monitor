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
import secrets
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
