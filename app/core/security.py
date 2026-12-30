from __future__ import annotations

import hashlib
import hmac
import secrets
import time
from collections import defaultdict
from typing import Optional

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

SESSION_COOKIE_NAME = "pharma_session"
SESSION_MAX_AGE_SECONDS = 60 * 60 * 12  # 12 hours
CSRF_MAX_AGE_SECONDS = 60 * 60 * 12
PBKDF2_ITERATIONS = 260_000


def hash_password(password: str) -> str:
    """Hash a plaintext password using PBKDF2-HMAC-SHA256 with a random salt."""
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored PBKDF2-HMAC-SHA256 hash."""
    try:
        scheme, iter_str, salt, hex_digest = stored_hash.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        iterations = int(iter_str)
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), iterations)
        return hmac.compare_digest(dk.hex(), hex_digest)
    except (ValueError, TypeError):
        return False


def password_version(password_hash: str) -> str:
    """Short version fingerprint so password changes invalidate older sessions."""
    return hashlib.sha256(password_hash.encode("utf-8")).hexdigest()[:12]


def _serializer(secret_key: str, salt: str) -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(secret_key=secret_key, salt=salt)


def create_session_token(secret_key: str, username: str, pw_ver: str = "") -> str:
    return _serializer(secret_key, "admin-session").dumps({"u": username, "v": pw_ver})


def verify_session_token(secret_key: str, token: Optional[str]) -> Optional[tuple[str, str]]:
    if not token:
        return None
    try:
        data = _serializer(secret_key, "admin-session").loads(token, max_age=SESSION_MAX_AGE_SECONDS)
        username = data.get("u")
        if not username:
            return None
        return str(username), str(data.get("v", ""))
    except (BadSignature, SignatureExpired):
        return None


def create_csrf_token(secret_key: str, session_token: str = "") -> str:
    nonce = secrets.token_urlsafe(16)
    session_fp = hashlib.sha256(session_token.encode()).hexdigest()[:16]
    return _serializer(secret_key, "csrf-token").dumps({"n": nonce, "s": session_fp})


def verify_csrf_token(secret_key: str, csrf_token: Optional[str], session_token: str = "") -> bool:
    if not csrf_token:
        return False
    try:
        data = _serializer(secret_key, "csrf-token").loads(csrf_token, max_age=CSRF_MAX_AGE_SECONDS)
        expected_s = hashlib.sha256(session_token.encode()).hexdigest()[:16]
        return hmac.compare_digest(str(data.get("s", "")), expected_s)
    except (BadSignature, SignatureExpired):
        return False


class SlidingWindowRateLimiter:
    """In-memory sliding-window rate limiter per key (e.g. client IP)."""

    def __init__(self, max_attempts: int = 8, window_seconds: int = 300) -> None:
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self._attempts: dict[str, list[float]] = defaultdict(list)

    def _prune(self, key: str, now: float) -> None:
        cutoff = now - self.window_seconds
        self._attempts[key] = [ts for ts in self._attempts[key] if ts > cutoff]

    def is_blocked(self, key: str) -> bool:
        now = time.monotonic()
        self._prune(key, now)
        return len(self._attempts[key]) >= self.max_attempts

    def record(self, key: str) -> None:
        now = time.monotonic()
        if len(self._attempts) > 10_000:
            self._attempts.clear()
        self._prune(key, now)
        self._attempts[key].append(now)

    def allow(self, key: str) -> bool:
        """Check and record an attempt in one step; returns False if rate limit exceeded."""
        if self.is_blocked(key):
            return False
        self.record(key)
        return True

    def reset(self, key: str) -> None:
        self._attempts.pop(key, None)
