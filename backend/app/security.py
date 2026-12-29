"""Security helpers: distributed rate limiting, login throttling, trusted-proxy
client IP detection, password policy, upload signature checks, and security headers.

Rate limiting and login throttling use Redis when REDIS_URL is configured, so
limits hold across several backend processes. Without Redis they use bounded
in-memory windows (single-process only; free-tier fallback).
"""

from __future__ import annotations

import hashlib
import ipaddress
import logging
import re
import threading
import time
import uuid
from collections import deque

from app.config import settings

logger = logging.getLogger(__name__)


def hash_key(value: str) -> str:
    """Hash a limiter key so emails/tokens are never stored in Redis or logs."""
    return hashlib.sha256((value or "").encode("utf-8", errors="ignore")).hexdigest()[:32]


class SlidingWindowLimiter:
    """Thread-safe in-memory sliding-window rate limiter keyed by identity."""

    def __init__(self, max_events: int, window_seconds: float, max_keys: int = 20000) -> None:
        self._max_events = max_events
        self._window = window_seconds
        self._max_keys = max_keys
        self._lock = threading.Lock()
        self._hits: dict[str, deque[float]] = {}

    def check(self, key: str) -> tuple[bool, int]:
        """Return (allowed, retry_after_seconds)."""
        now = time.monotonic()
        cutoff = now - self._window
        with self._lock:
            bucket = self._hits.get(key)
            if bucket is None:
                if len(self._hits) >= self._max_keys:
                    # Drop the oldest idle keys to keep memory bounded.
                    for stale in list(self._hits)[: self._max_keys // 4]:
                        self._hits.pop(stale, None)
                bucket = deque()
                self._hits[key] = bucket
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= self._max_events:
                retry = int(self._window - (now - bucket[0])) + 1
                return False, max(1, retry)
            bucket.append(now)
            return True, 0


class DistributedSlidingWindowLimiter:
    """Redis-backed sliding-window limiter with in-memory fallback.

    Uses a Redis sorted set per key: score = timestamp in milliseconds.
    Falls back to the local limiter if Redis is not configured or unreachable,
    so a Redis outage does not block requests.
    """

    def __init__(self, max_events: int, window_seconds: float, redis_url: str = "") -> None:
        self._max_events = max_events
        self._window = window_seconds
        self._fallback = SlidingWindowLimiter(max_events, window_seconds)
        self._redis_url = redis_url
        self._redis = None
        self._redis_failed_at = 0.0
        if redis_url:
            self._connect()

    def _connect(self) -> None:
        try:
            import redis  # type: ignore[import-not-found]

            client = redis.Redis.from_url(
                self._redis_url, socket_timeout=0.35, socket_connect_timeout=0.35
            )
            client.ping()
            self._redis = client
            logger.info("Distributed rate limiter connected to Redis.")
        except Exception as exc:
            logger.warning("Redis rate limiter unavailable (%s); using in-memory fallback.", exc)
            self._redis = None

    @property
    def backend(self) -> str:
        return "redis" if self._redis is not None else "memory"

    def check(self, key: str) -> tuple[bool, int]:
        client = self._redis
        if client is None or (time.monotonic() - self._redis_failed_at) < 15.0:
            return self._fallback.check(key)
        bucket_key = f"ecolens:rl:{key}"
        now_ms = int(time.time() * 1000)
        window_ms = int(self._window * 1000)
        member = f"{now_ms}-{uuid.uuid4().hex[:8]}"
        try:
            pipe = client.pipeline()
            pipe.zremrangebyscore(bucket_key, 0, now_ms - window_ms)
            pipe.zadd(bucket_key, {member: now_ms})
            pipe.zcard(bucket_key)
            pipe.expire(bucket_key, int(self._window) + 5)
            _, _, count, _ = pipe.execute()
            if int(count) > self._max_events:
                # Remove the request we just counted so a blocked call does not extend the window.
                tool = client.zrem(bucket_key, member)
                del tool
                oldest = client.zrange(bucket_key, 0, 0, withscores=True)
                retry = 1
                if oldest:
                    oldest_ms = int(oldest[0][1])
                    retry = max(1, int((oldest_ms + window_ms - now_ms) / 1000) + 1)
                return False, retry
            return True, 0
        except Exception as exc:
            logger.warning("Redis rate limit check failed (%s); using in-memory fallback.", exc)
            self._redis_failed_at = time.monotonic()
            return self._fallback.check(key)


class LoginThrottle:
    """Blocks repeated failed login attempts against one account (in-memory)."""

    def __init__(self, max_failures: int = 5, window_seconds: float = 900.0) -> None:
        self._max_failures = max_failures
        self._window = window_seconds
        self._lock = threading.Lock()
        self._failures: dict[str, list[float]] = {}

    def is_locked(self, key: str) -> tuple[bool, int]:
        now = time.monotonic()
        cutoff = now - self._window
        with self._lock:
            attempts = [t for t in self._failures.get(key, []) if t >= cutoff]
            if attempts:
                self._failures[key] = attempts
            else:
                self._failures.pop(key, None)
            if len(attempts) >= self._max_failures:
                retry = int(self._window - (now - attempts[0])) + 1
                return True, max(1, retry)
            return False, 0

    def record_failure(self, key: str) -> None:
        with self._lock:
            self._failures.setdefault(key, []).append(time.monotonic())

    def reset(self, key: str) -> None:
        with self._lock:
            self._failures.pop(key, None)


class DistributedLoginThrottle(LoginThrottle):
    """Login throttle that shares failure counts across processes through Redis."""

    def __init__(
        self,
        max_failures: int = 5,
        window_seconds: float = 900.0,
        redis_url: str = "",
    ) -> None:
        super().__init__(max_failures=max_failures, window_seconds=window_seconds)
        self._redis_url = redis_url
        self._redis = None
        self._redis_failed_at = 0.0
        if redis_url:
            self._connect()

    def _connect(self) -> None:
        try:
            import redis  # type: ignore[import-not-found]

            client = redis.Redis.from_url(
                self._redis_url, socket_timeout=0.35, socket_connect_timeout=0.35
            )
            client.ping()
            self._redis = client
            logger.info("Distributed login throttle connected to Redis.")
        except Exception as exc:
            logger.warning("Redis login throttle unavailable (%s); using in-memory fallback.", exc)
            self._redis = None

    @property
    def backend(self) -> str:
        return "redis" if self._redis is not None else "memory"

    def _bucket(self, key: str) -> str:
        return f"ecolens:login:{hash_key(key)}"

    def _use_redis(self) -> bool:
        return self._redis is not None and (time.monotonic() - self._redis_failed_at) >= 15.0

    def is_locked(self, key: str) -> tuple[bool, int]:
        if not self._use_redis():
            return self._fallback_locked(key)
        now_ms = int(time.time() * 1000)
        window_ms = int(self._window * 1000)
        try:
            client = self._redis
            assert client is not None
            bucket = self._bucket(key)
            client.zremrangebyscore(bucket, 0, now_ms - window_ms)
            count = int(client.zcard(bucket))
            if count >= self._max_failures:
                oldest = client.zrange(bucket, 0, 0, withscores=True)
                retry = 1
                if oldest:
                    retry = max(1, int((int(oldest[0][1]) + window_ms - now_ms) / 1000) + 1)
                return True, retry
            return False, 0
        except Exception as exc:
            logger.warning("Redis login throttle check failed (%s); using memory.", exc)
            self._redis_failed_at = time.monotonic()
            return self._fallback_locked(key)

    def _fallback_locked(self, key: str) -> tuple[bool, int]:
        return super().is_locked(key)

    def record_failure(self, key: str) -> None:
        if not self._use_redis():
            super().record_failure(key)
            return
        now_ms = int(time.time() * 1000)
        try:
            client = self._redis
            assert client is not None
            bucket = self._bucket(key)
            client.zadd(bucket, {f"{now_ms}-{uuid.uuid4().hex[:6]}": now_ms})
            client.expire(bucket, int(self._window) + 5)
        except Exception as exc:
            logger.warning("Redis login throttle write failed (%s); using memory.", exc)
            self._redis_failed_at = time.monotonic()
            super().record_failure(key)

    def reset(self, key: str) -> None:
        super().reset(key)
        if not self._use_redis():
            return
        try:
            client = self._redis
            assert client is not None
            client.delete(self._bucket(key))
        except Exception as exc:
            logger.warning("Redis login throttle reset failed (%s).", exc)


def client_ip_from_request(request) -> str:  # type: ignore[no-untyped-def]
    """Resolve the client IP, honouring X-Forwarded-For only for trusted proxies.

    TRUSTED_PROXY_HOPS = 0 (default): use the direct peer address and ignore
    X-Forwarded-For, so clients cannot spoof their IP.
    TRUSTED_PROXY_HOPS = 1: one trusted proxy appends the client IP, so take the
    right-most X-Forwarded-For entry (ignoring any client-supplied prefix).
    """
    peer = request.client.host if getattr(request, "client", None) else "unknown"
    try:
        hops = max(0, min(10, int(settings.trusted_proxy_hops)))
    except (TypeError, ValueError):
        hops = 0
    if hops <= 0:
        return peer
    raw = request.headers.get("x-forwarded-for") or ""
    parts = [p.strip() for p in raw.split(",") if p.strip()]
    if not parts:
        return peer
    index = len(parts) - hops
    candidate = parts[index] if 0 <= index < len(parts) else parts[0]
    try:
        ipaddress.ip_address(candidate)
        return candidate
    except ValueError:
        return peer


# 60 AI calls per minute per signed-in account; generous for normal use, stops abuse.
ai_rate_limiter = DistributedSlidingWindowLimiter(
    max_events=60, window_seconds=60.0, redis_url=settings.redis_url
)
# Authentication endpoints per client IP (signup, login, reset).
auth_rate_limiter = DistributedSlidingWindowLimiter(
    max_events=120, window_seconds=60.0, redis_url=settings.redis_url
)
# Password-reset emails per account (keyed by hashed email).
password_reset_limiter = DistributedSlidingWindowLimiter(
    max_events=5, window_seconds=900.0, redis_url=settings.redis_url
)
login_throttle = DistributedLoginThrottle(
    max_failures=5, window_seconds=900.0, redis_url=settings.redis_url
)

_WEAK_PASSWORDS = {
    "password", "password1", "123456", "1234567", "12345678",
    "123456789", "qwerty", "qwerty123", "letmein", "admin", "admin123",
    "welcome", "iloveyou", "abc123", "111111", "000000", "654321",
}

PASSWORD_MIN_LENGTH = 8


def validate_password(password: str) -> str | None:
    """Return an error message if the password is too weak, else None."""
    value = password or ""
    if len(value) < PASSWORD_MIN_LENGTH:
        return f"Password must be at least {PASSWORD_MIN_LENGTH} characters long."
    if value.lower() in _WEAK_PASSWORDS:
        return "That password is too common. Please choose a stronger password."
    if not re.search(r"[A-Za-z]", value) or not re.search(r"\d", value):
        return "Password must contain at least one letter and one number."
    return None


IMAGE_SIGNATURES: tuple[tuple[bytes, str], ...] = (
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"\x89PNG\r\n\x1a\n", "image/png"),
)


def sniff_image_mime(data: bytes) -> str | None:
    """Detect the real image type from magic bytes (JPEG, PNG, WebP)."""
    if not data:
        return None
    for signature, mime in IMAGE_SIGNATURES:
        if data.startswith(signature):
            return mime
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


ALLOWED_AUDIO_TYPES = {
    "audio/webm", "audio/ogg", "audio/wav", "audio/x-wav", "audio/mpeg", "audio/mp4", "audio/m4a",
}


def validate_audio_upload(data: bytes, declared_type: str | None) -> str | None:
    """Return an error message when an audio upload looks unsafe/unsupported."""
    declared = (declared_type or "").lower().split(";")[0].strip()
    if declared and declared not in ALLOWED_AUDIO_TYPES:
        return "Unsupported audio format. Please record voice as WebM, OGG, WAV, or MP3."
    if not data or len(data) < 16:
        return "Uploaded audio recording is empty or too short."
    return None


SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(self), microphone=(self), geolocation=()",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
    "Cache-Control": "no-store",
}
