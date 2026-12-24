"""Custom Prometheus LLM metrics powering the 5-panel Grafana dashboard (PPT Slide 98)."""

from __future__ import annotations

from prometheus_client import REGISTRY, Counter, Histogram


def _get_or_create_histogram(name: str, doc: str, buckets: tuple[float, ...]) -> Histogram:
    if name in REGISTRY._names_to_collectors:
        return REGISTRY._names_to_collectors[name]  # type: ignore[return-value]
    return Histogram(name, doc, buckets=buckets)


def _get_or_create_counter(name: str, doc: str, labelnames: list[str]) -> Counter:
    if name in REGISTRY._names_to_collectors:
        return REGISTRY._names_to_collectors[name]  # type: ignore[return-value]
    return Counter(name, doc, labelnames=labelnames)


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
