import base64
import hashlib
import hmac
import json
import time
import uuid

from app.config import settings
from app.db import db, utcnow
from app.routers import auth


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _sign(header: dict, payload: dict, secret: str | None = None) -> str:
    h = _b64url(json.dumps(header, separators=(",", ":")).encode())
    p = _b64url(json.dumps(payload, separators=(",", ":")).encode())
    signing_input = f"{h}.{p}".encode("ascii")
    sig = hmac.new((secret or settings.jwt_secret).encode(), signing_input, hashlib.sha256).digest()
    return f"{h}.{p}.{_b64url(sig)}"


def _unique_email(prefix="auth") -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8]}@example.com"


def test_password_hash_format_and_legacy_upgrade_on_login(client):
    current = auth._hash_password("StrongPass123")
    assert current.startswith("pbkdf2_sha256$600000$")
    assert auth._verify_password("StrongPass123", current)
    assert not auth._verify_password("WrongPass123", current)
    assert auth._needs_rehash(current) is False

    # Legacy 120k unsalted-format hash still verifies but is flagged for rehash.
    salt = "legacysalt1234"
    dk = hashlib.pbkdf2_hmac("sha256", b"LegacyPass123", salt.encode(), 120_000).hex()
    legacy = f"{salt}${dk}"
    assert auth._verify_password("LegacyPass123", legacy)
    assert auth._needs_rehash(legacy) is True
    assert not auth._verify_password("LegacyPass123", "")

    # Login upgrades the stored hash without revoking the issued token.
    email = _unique_email("legacy")
    signup = client.post(
        "/api/auth/signup",
        json={"name": "Legacy User", "email": email, "password": "LegacyPass123"},
    )
    assert signup.status_code == 200
    user = db.get_user_by_email(email)
    db.set_password_hash(user["id"], legacy)
    old_version = int(user.get("token_version", 0))

    login = client.post("/api/auth/login", json={"email": email, "password": "LegacyPass123"})
    assert login.status_code == 200
    token = login.json()["token"]
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 200
    stored = db.get_user_by_email(email)["password_hash"]
    assert stored.startswith("pbkdf2_sha256$600000$")
    assert int(db.get_user_by_email(email).get("token_version", 0)) == old_version


def test_minimum_password_length_is_eight(client):
    res = client.post(
        "/api/auth/signup",
        json={"name": "Short Pw", "email": _unique_email("short"), "password": "abc1234"},
    )
    assert res.status_code == 400
    assert "8" in res.json()["detail"]


def test_jwt_claims_and_tamper_rejection(client):
    email = _unique_email("jwt")
    signup = client.post(
        "/api/auth/signup",
        json={"name": "JWT User", "email": email, "password": "StrongPass123"},
    )
    assert signup.status_code == 200
    token = signup.json()["token"]
    claims = auth._decode_jwt(token)
    assert claims["iss"] == auth.JWT_ISSUER
    assert claims["aud"] == auth.JWT_AUDIENCE
    assert claims["sub"] and claims["jti"] and claims["iat"] and claims["tv"] == 0
    assert claims["exp"] > int(time.time())

    header_b64, payload_b64, sig_b64 = token.split(".")
    payload = json.loads(base64.urlsafe_b64decode(payload_b64 + "=="))
    tampered_payload = dict(payload, sub="someone-else")
    tampered = f"{header_b64}.{_b64url(json.dumps(tampered_payload).encode())}.{sig_b64}"
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {tampered}"}).status_code == 401

    # Wrong signing secret
    wrong_secret = _sign({"alg": "HS256", "typ": "JWT"}, payload, secret="wrong-secret")
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {wrong_secret}"}).status_code == 401

    # Missing issuer/audience
    no_aud = {k: v for k, v in payload.items() if k not in ("iss", "aud")}
    no_aud_token = _sign({"alg": "HS256", "typ": "JWT"}, no_aud)
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {no_aud_token}"}).status_code == 401

    # alg=none must be rejected
    none_token = f"{_b64url(json.dumps({'alg': 'none', 'typ': 'JWT'}).encode())}.{payload_b64}."
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {none_token}"}).status_code == 401

    # Expired token
    expired = dict(payload, exp=int(time.time()) - 10)
    expired_token = _sign({"alg": "HS256", "typ": "JWT"}, expired)
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {expired_token}"}).status_code == 401


def test_expired_password_reset_token_is_rejected(client, monkeypatch):
    email = _unique_email("expired")
    signup = client.post(
        "/api/auth/signup",
        json={"name": "Expired Reset", "email": email, "password": "StrongPass123"},
    )
    assert signup.status_code == 200
    user = db.get_user_by_email(email)
    raw_token = "expired-reset-token-value-1234567890"
    token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
    from datetime import timedelta

    db.create_password_reset(user["id"], email, token_hash, utcnow() - timedelta(minutes=1))
    res = client.post(
        "/api/auth/reset-password",
        json={"token": raw_token, "new_password": "NewStrongPass123"},
    )
    assert res.status_code == 400


def test_forgot_password_rate_limit_per_account(client, monkeypatch):
    monkeypatch.setattr(settings, "allow_dev_reset_token", True)
    email = _unique_email("rl")
    signup = client.post(
        "/api/auth/signup",
        json={"name": "Rate User", "email": email, "password": "StrongPass123"},
    )
    assert signup.status_code == 200
    statuses = []
    for _ in range(6):
        res = client.post("/api/auth/forgot-password", json={"email": email})
        statuses.append(res.status_code)
    assert statuses[:5] == [200] * 5
    assert statuses[5] == 429
