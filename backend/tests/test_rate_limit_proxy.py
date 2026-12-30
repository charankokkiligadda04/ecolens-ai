from types import SimpleNamespace

import main
from app.config import settings
from app.security import (
    DistributedLoginThrottle,
    DistributedSlidingWindowLimiter,
    client_ip_from_request,
    hash_key,
)


class _FakeRequest:
    def __init__(self, peer="10.0.0.5", headers=None):
        self.client = SimpleNamespace(host=peer)
        self.headers = headers or {}


def test_trusted_proxy_hops_control_forwarded_for(monkeypatch):
    req = _FakeRequest(peer="10.0.0.5", headers={"x-forwarded-for": "203.0.113.9, 198.51.100.7"})

    monkeypatch.setattr(settings, "trusted_proxy_hops", 0)
    assert client_ip_from_request(req) == "10.0.0.5"

    # One trusted proxy: right-most entry is the real client (spoofed prefix is ignored).
    monkeypatch.setattr(settings, "trusted_proxy_hops", 1)
    assert client_ip_from_request(req) == "198.51.100.7"

    monkeypatch.setattr(settings, "trusted_proxy_hops", 2)
    assert client_ip_from_request(req) == "203.0.113.9"

    # Invalid forwarded value falls back to the peer address.
    monkeypatch.setattr(settings, "trusted_proxy_hops", 1)
    bad = _FakeRequest(headers={"x-forwarded-for": "not-an-ip"})
    assert client_ip_from_request(bad) == "10.0.0.5"


class _RecordingLimiter:
    backend = "memory"

    def __init__(self):
        self.keys = []
        self.allow = True

    def check(self, key):
        self.keys.append(key)
        return (self.allow, 0 if self.allow else 42)


def test_ai_rate_limit_keys_by_verified_user_and_ignores_spoofed_client_id(client, monkeypatch):
    email_a = "rl-a@example.com"
    email_b = "rl-b@example.com"
    client.post("/api/auth/signup", json={"name": "User A", "email": email_a, "password": "password123"})
    client.post("/api/auth/signup", json={"name": "User B", "email": email_b, "password": "password123"})
    token_a1 = client.post("/api/auth/login", json={"email": email_a, "password": "password123"}).json()["token"]
    token_a2 = client.post("/api/auth/login", json={"email": email_a, "password": "password123"}).json()["token"]
    token_b = client.post("/api/auth/login", json={"email": email_b, "password": "password123"}).json()["token"]

    recorder = _RecordingLimiter()
    monkeypatch.setattr(main, "ai_rate_limiter", recorder)

    # Same account, two different valid tokens -> same key (cannot bypass by re-login).
    for tok in (token_a1, token_a2):
        client.post("/api/voice/speak", json={"text": "hi", "language": "en"}, headers={"Authorization": f"Bearer {tok}"})
    assert len(recorder.keys) == 2
    assert recorder.keys[0] == recorder.keys[1] == hash_key(f"user:{_user_id(client, token_a1)}")

    # Different account -> different key.
    client.post("/api/voice/speak", json={"text": "hi", "language": "en"}, headers={"Authorization": f"Bearer {token_b}"})
    assert recorder.keys[2] != recorder.keys[0]

    # Unauthenticated calls with changing X-Client-Id and spoofed XFF share one IP bucket.
    before = len(recorder.keys)
    client.post("/api/chat", json={"message": "hi"}, headers={"X-Client-Id": "spoof-1", "X-Forwarded-For": "1.1.1.1"})
    client.post("/api/chat", json={"message": "hi"}, headers={"X-Client-Id": "spoof-2", "X-Forwarded-For": "2.2.2.2"})
    anon_keys = recorder.keys[before:]
    assert len(anon_keys) == 2 and anon_keys[0] == anon_keys[1]
    assert anon_keys[0] == hash_key(f"ip:{client_ip_from_request(_FakeRequest(peer='testclient'))}")


def _user_id(client, token: str) -> str:
    return client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).json()["id"]


def test_rate_limited_response_returns_429_with_retry_after(client, monkeypatch):
    recorder = _RecordingLimiter()
    recorder.allow = False
    monkeypatch.setattr(main, "ai_rate_limiter", recorder)
    res = client.post("/api/chat", json={"message": "hello"})
    assert res.status_code == 429
    assert res.json()["code"] == "RATE_LIMITED"
    assert res.headers.get("Retry-After") == "42"


class _FakePipeline:
    def __init__(self, state):
        self.state = state

    def zremrangebyscore(self, *a):
        return self

    def zadd(self, *a):
        self.state["count"] += 1
        return self

    def zcard(self, *a):
        return self

    def expire(self, *a):
        return self

    def execute(self):
        return [None, None, self.state["count"], None]


class _FakeRedis:
    def __init__(self, fail=False):
        self.state = {"count": 0}
        self.fail = fail
        self.removed = []

    def pipeline(self):
        if self.fail:
            raise ConnectionError("redis down")
        return _FakePipeline(self.state)

    def zrem(self, key, member):
        self.removed.append(member)
        return 1

    def zrange(self, *a, **kw):
        return []

    def zremrangebyscore(self, *a):
        return 0

    def zcard(self, key):
        return self.state["count"]

    def zadd(self, key, mapping):
        self.state["count"] += 1
        return 1

    def expire(self, *a):
        return True

    def delete(self, *a):
        return 1


def test_redis_limiter_enforces_shared_limit_and_falls_back_on_failure():
    limiter = DistributedSlidingWindowLimiter(max_events=2, window_seconds=60.0, redis_url="")
    limiter._redis = _FakeRedis()
    assert limiter.backend == "redis"
    assert limiter.check("k") == (True, 0)
    assert limiter.check("k") == (True, 0)
    blocked, retry_after = limiter.check("k")
    assert blocked is False and retry_after >= 1
    assert limiter._redis.removed  # blocked request is not left counted

    # Redis outage falls back to the in-memory limiter instead of failing open.
    broken = DistributedSlidingWindowLimiter(max_events=2, window_seconds=60.0, redis_url="")
    broken._redis = _FakeRedis(fail=True)
    assert broken.check("z")[0] is True
    assert broken._redis_failed_at > 0
    assert broken.check("z")[0] is True
    assert broken.check("z")[0] is False


def test_distributed_login_throttle_memory_and_redis_paths():
    # No Redis configured: local fallback enforces lock after 5 failures.
    throttle = DistributedLoginThrottle(max_failures=2, window_seconds=60.0, redis_url="")
    assert throttle.backend == "memory"
    throttle.record_failure("user@example.com")
    assert throttle.is_locked("user@example.com")[0] is False
    throttle.record_failure("user@example.com")
    locked, retry = throttle.is_locked("user@example.com")
    assert locked is True and retry >= 1
    throttle.reset("user@example.com")
    assert throttle.is_locked("user@example.com")[0] is False

    redis_throttle = DistributedLoginThrottle(max_failures=2, window_seconds=60.0, redis_url="")
    redis_throttle._redis = _FakeRedis()
    assert redis_throttle.backend == "redis"
    assert redis_throttle.is_locked("u@example.com")[0] is False
    redis_throttle.record_failure("u@example.com")
    assert redis_throttle.is_locked("u@example.com")[0] is False
    redis_throttle.record_failure("u@example.com")
    assert redis_throttle.is_locked("u@example.com")[0] is True
