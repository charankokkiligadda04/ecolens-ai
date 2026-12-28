"""Dependency-free security helpers: rate limiting, login throttling, security headers."""

from __future__ import annotations

import threading
import time
from collections import deque


class SlidingWindowLimiter:
    """Thread-safe sliding-window rate limiter keyed by user/client identity."""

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


class LoginThrottle:
    """Blocks repeated failed login attempts against one account."""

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


# 60 AI calls per minute per signed-in account; generous for normal use, stops abuse.
ai_rate_limiter = SlidingWindowLimiter(max_events=60, window_seconds=60.0)
login_throttle = LoginThrottle(max_failures=5, window_seconds=900.0)

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(self), microphone=(self), geolocation=()",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
}
