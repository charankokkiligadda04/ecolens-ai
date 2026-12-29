import pytest

from app.services.resilience import (
    CircuitBreaker,
    CircuitOpenError,
    get_circuit_breaker,
    retry_call,
)


def test_circuit_breaker_opens_half_opens_and_closes():
    now = [0.0]
    breaker = CircuitBreaker(
        "test", failure_threshold=2, recovery_timeout=10.0, clock=lambda: now[0]
    )
    assert breaker.allow() is True
    breaker.record_failure()
    assert breaker.state == "closed"
    breaker.record_failure()
    assert breaker.state == "open"
    assert breaker.allow() is False

    with pytest.raises(CircuitOpenError):
        breaker.call(lambda: 1)

    now[0] = 11.0
    assert breaker.state == "half_open"
    assert breaker.allow() is True
    # Only one probe call allowed while half-open by default.
    assert breaker.allow() is False
    breaker.record_success()
    assert breaker.state == "closed"
    assert breaker.allow() is True


def test_circuit_breaker_reopens_on_half_open_failure():
    now = [0.0]
    breaker = CircuitBreaker("reopen", failure_threshold=1, recovery_timeout=5.0, clock=lambda: now[0])
    breaker.record_failure()
    assert breaker.state == "open"
    now[0] = 6.0
    assert breaker.allow() is True
    breaker.record_failure()
    assert breaker.state == "open"


def test_retry_call_retries_then_succeeds_and_gives_up():
    attempts = {"n": 0}

    def flaky():
        attempts["n"] += 1
        if attempts["n"] < 3:
            raise RuntimeError("transient")
        return "ok"

    assert retry_call(flaky, retries=2, base_delay=0.001, jitter=0) == "ok"
    assert attempts["n"] == 3

    calls = {"n": 0}

    def always_fail():
        calls["n"] += 1
        raise ValueError("permanent")

    with pytest.raises(ValueError):
        retry_call(always_fail, retries=1, base_delay=0.001, jitter=0, retry_on=(ValueError,))
    assert calls["n"] == 2

    # Non-matching error type is not retried.
    calls["n"] = 0
    with pytest.raises(KeyError):
        retry_call(lambda: (_ for _ in ()).throw(KeyError("x")), retries=3, base_delay=0.001, retry_on=(ValueError,))


def test_get_circuit_breaker_returns_shared_instance():
    a = get_circuit_breaker("shared-test")
    b = get_circuit_breaker("shared-test")
    assert a is b
