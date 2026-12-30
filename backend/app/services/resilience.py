"""Resilience helpers: retry with exponential backoff and circuit breakers.

Pure standard library so it adds no runtime dependencies on Render's free tier.
"""

from __future__ import annotations

import logging
import random
import threading
import time
from typing import Any, Callable, TypeVar

logger = logging.getLogger(__name__)

T = TypeVar("T")


class CircuitOpenError(RuntimeError):
    """Raised when a circuit breaker is open and calls are short-circuited."""


class CircuitBreaker:
    """Thread-safe circuit breaker with closed / open / half-open states."""

    def __init__(
        self,
        name: str,
        failure_threshold: int = 5,
        recovery_timeout: float = 30.0,
        half_open_max_calls: int = 1,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self.name = name
        self.failure_threshold = max(1, int(failure_threshold))
        self.recovery_timeout = float(recovery_timeout)
        self.half_open_max_calls = max(1, int(half_open_max_calls))
        self._clock = clock or time.monotonic
        self._lock = threading.Lock()
        self._state = "closed"
        self._failure_count = 0
        self._opened_at = 0.0
        self._half_open_inflight = 0

    @property
    def state(self) -> str:
        with self._lock:
            self._refresh_state()
            return self._state

    def _refresh_state(self) -> None:
        if self._state == "open" and (self._clock() - self._opened_at) >= self.recovery_timeout:
            self._state = "half_open"
            self._half_open_inflight = 0

    def allow(self) -> bool:
        with self._lock:
            self._refresh_state()
            if self._state == "closed":
                return True
            if self._state == "open":
                return False
            # half_open: allow a limited number of probe calls
            if self._half_open_inflight < self.half_open_max_calls:
                self._half_open_inflight += 1
                return True
            return False

    def record_success(self) -> None:
        with self._lock:
            self._state = "closed"
            self._failure_count = 0
            self._half_open_inflight = 0

    def record_failure(self) -> None:
        with self._lock:
            self._failure_count += 1
            if self._state == "half_open" or self._failure_count >= self.failure_threshold:
                self._state = "open"
                self._opened_at = self._clock()
                self._half_open_inflight = 0

    def reset(self) -> None:
        with self._lock:
            self._state = "closed"
            self._failure_count = 0
            self._opened_at = 0.0
            self._half_open_inflight = 0

    def call(self, fn: Callable[..., T], *args: Any, **kwargs: Any) -> T:
        if not self.allow():
            raise CircuitOpenError(f"Circuit '{self.name}' is open.")
        try:
            result = fn(*args, **kwargs)
            self.record_success()
            return result
        except Exception:
            self.record_failure()
            raise


_breakers_lock = threading.Lock()
_breakers: dict[str, CircuitBreaker] = {}


def get_circuit_breaker(
    name: str, failure_threshold: int = 5, recovery_timeout: float = 30.0
) -> CircuitBreaker:
    """Return a shared circuit breaker by name (created once)."""
    with _breakers_lock:
        breaker = _breakers.get(name)
        if breaker is None:
            breaker = CircuitBreaker(
                name=name,
                failure_threshold=failure_threshold,
                recovery_timeout=recovery_timeout,
            )
            _breakers[name] = breaker
        return breaker


def retry_call(
    fn: Callable[[], T],
    *,
    retries: int = 2,
    base_delay: float = 0.25,
    max_delay: float = 4.0,
    jitter: float = 0.1,
    retry_on: tuple[type[BaseException], ...] = (Exception,),
    on_retry: Callable[[int, BaseException], None] | None = None,
) -> T:
    """Call `fn` with bounded retries and exponential backoff (with small jitter)."""
    attempt = 0
    while True:
        try:
            return fn()
        except retry_on as exc:
            if attempt >= retries:
                raise
            delay = min(max_delay, base_delay * (2 ** attempt))
            if jitter > 0:
                delay += random.uniform(0, jitter * delay)
            if on_retry:
                on_retry(attempt + 1, exc)
            logger.warning("Retrying after error (%s), attempt %d in %.2fs", exc, attempt + 1, delay)
            time.sleep(delay)
            attempt += 1
