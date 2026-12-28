"""Custom Prometheus LLM, Active-User, and RAG metrics powering the Grafana dashboards."""

from __future__ import annotations

import hashlib
import threading
import time

from prometheus_client import REGISTRY, Counter, Gauge, Histogram


def _get_or_create_histogram(name: str, doc: str, buckets: tuple[float, ...]) -> Histogram:
    if name in REGISTRY._names_to_collectors:
        return REGISTRY._names_to_collectors[name]  # type: ignore[return-value]
    return Histogram(name, doc, buckets=buckets)


def _get_or_create_counter(name: str, doc: str, labelnames: list[str]) -> Counter:
    if name in REGISTRY._names_to_collectors:
        return REGISTRY._names_to_collectors[name]  # type: ignore[return-value]
    return Counter(name, doc, labelnames=labelnames)


def _get_or_create_gauge(name: str, doc: str) -> Gauge:
    if name in REGISTRY._names_to_collectors:
        return REGISTRY._names_to_collectors[name]  # type: ignore[return-value]
    return Gauge(name, doc)


LLM_REQUEST_DURATION = _get_or_create_histogram(
    "llm_request_duration_seconds",
    "Latency of Groq LLM/Vision/Whisper calls in seconds",
    buckets=(0.25, 0.5, 1.0, 2.0, 4.0, 8.0, 15.0, 30.0, 60.0),
)

LLM_TOKENS_TOTAL = _get_or_create_counter(
    "llm_tokens_total",
    "Total LLM tokens consumed by direction (input/output)",
    labelnames=["type"],
)

LLM_ERRORS_TOTAL = _get_or_create_counter(
    "llm_errors_total",
    "Total failed LLM API calls grouped by status/category",
    labelnames=["status"],
)

# --- Live Active Users (5-minute anonymous sliding window) ---
ACTIVE_USERS = _get_or_create_gauge(
    "ecolens_active_users",
    "Unique anonymous users active in the last 5 minutes",
)

TOTAL_USERS = _get_or_create_gauge(
    "ecolens_total_users",
    "Total registered (signed-up) users stored in MongoDB users collection",
)

UNIQUE_VISITORS = _get_or_create_gauge(
    "ecolens_unique_visitors",
    "Unique browsers/devices that opened the website since server startup",
)

# --- RAG Performance Metrics ---
RAG_RETRIEVAL_DURATION = _get_or_create_histogram(
    "rag_retrieval_duration_seconds",
    "Latency of RAG knowledge-base retrieval in seconds",
    buckets=(0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5),
)

RAG_RETRIEVALS_TOTAL = _get_or_create_counter(
    "rag_retrievals_total",
    "Total RAG knowledge-base searches by active retrieval mode",
    labelnames=["mode"],
)

RAG_TOP_SCORE = _get_or_create_gauge(
    "rag_top_similarity_score",
    "Top retrieval similarity score (0..1) from the latest RAG search",
)

_ACTIVE_WINDOW_S = 300.0
_MAX_TRACKED_KEYS = 5000
_MAX_VISITOR_KEYS = 50000
_active_lock = threading.Lock()
_active_seen: dict[str, float] = {}
_all_visitors: set[str] = set()
_total_users_val: int = 0


def set_total_users(count: int) -> int:
    """Update the registered (existing) users gauge."""
    global _total_users_val
    with _active_lock:
        _total_users_val = max(0, int(count))
        val = _total_users_val
    TOTAL_USERS.set(val)
    return val


def increment_total_users() -> int:
    """Atomically increment the registered users gauge without an extra DB count query."""
    global _total_users_val
    with _active_lock:
        _total_users_val += 1
        val = _total_users_val
    TOTAL_USERS.set(val)
    return val


def get_total_users_cached() -> int:
    return _total_users_val


def record_active_user(raw_key: str) -> int:
    """Track an anonymous user hash over a 5-minute window and update active/visitor gauges."""
    now = time.monotonic()
    digest = hashlib.sha256(raw_key.encode("utf-8", errors="ignore")).hexdigest()[:16]
    cutoff = now - _ACTIVE_WINDOW_S
    with _active_lock:
        _active_seen[digest] = now
        if len(_all_visitors) < _MAX_VISITOR_KEYS:
            _all_visitors.add(digest)
        stale = [k for k, ts in _active_seen.items() if ts < cutoff]
        for k in stale:
            _active_seen.pop(k, None)
        if len(_active_seen) > _MAX_TRACKED_KEYS:
            oldest = sorted(_active_seen.items(), key=lambda kv: kv[1])[: len(_active_seen) - _MAX_TRACKED_KEYS]
            for k, _ in oldest:
                _active_seen.pop(k, None)
        count = len(_active_seen)
        visitors = len(_all_visitors)
    ACTIVE_USERS.set(count)
    UNIQUE_VISITORS.set(visitors)
    return count


def get_active_users_count() -> int:
    """Return current 5-minute active user count and prune stale entries."""
    now = time.monotonic()
    cutoff = now - _ACTIVE_WINDOW_S
    with _active_lock:
        stale = [k for k, ts in _active_seen.items() if ts < cutoff]
        for k in stale:
            _active_seen.pop(k, None)
        count = len(_active_seen)
    ACTIVE_USERS.set(count)
    return count


def get_unique_visitors_count() -> int:
    with _active_lock:
        return len(_all_visitors)
