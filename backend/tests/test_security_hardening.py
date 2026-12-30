from app.config import settings


def _signup(client, email="sec@example.com", password="password123"):
    res = client.post(
        "/api/auth/signup",
        json={"name": "Security Tester", "email": email, "password": password},
    )
    assert res.status_code == 200, res.text
    return res.json()


def test_security_headers_request_id_and_validation_error(client):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.headers.get("X-Content-Type-Options") == "nosniff"
    assert res.headers.get("X-Frame-Options") == "DENY"
    assert res.headers.get("X-Request-ID")

    bad = client.post("/api/auth/signup", json={"name": "A", "email": "x", "password": "1"})
    assert bad.status_code == 422
    body = bad.json()
    assert body["code"] == "VALIDATION_ERROR"
    assert body["errors"]


def test_password_policy_rejects_weak_passwords(client):
    no_digit = client.post(
        "/api/auth/signup",
        json={"name": "Weak User", "email": "weak1@example.com", "password": "abcdef"},
    )
    assert no_digit.status_code == 400
    common = client.post(
        "/api/auth/signup",
        json={"name": "Weak User", "email": "weak2@example.com", "password": "123456"},
    )
    assert common.status_code == 400


def test_password_recovery_single_use_and_revokes_tokens(client, monkeypatch):
    data = _signup(client, "recover@example.com", "password123")
    old_token = data["token"]
    monkeypatch.setattr(settings, "allow_dev_reset_token", True)

    forgot = client.post("/api/auth/forgot-password", json={"email": "recover@example.com"})
    assert forgot.status_code == 200
    reset_token = forgot.json().get("dev_reset_token")
    assert reset_token

    # Unknown email returns the same generic success without a token.
    unknown = client.post("/api/auth/forgot-password", json={"email": "nobody@example.com"})
    assert unknown.status_code == 200
    assert "dev_reset_token" not in unknown.json()

    reset = client.post(
        "/api/auth/reset-password",
        json={"token": reset_token, "new_password": "newpass456"},
    )
    assert reset.status_code == 200

    # Token is single-use.
    reuse = client.post(
        "/api/auth/reset-password",
        json={"token": reset_token, "new_password": "another789"},
    )
    assert reuse.status_code == 400

    # Old session token is revoked by the password change.
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {old_token}"}).status_code == 401
    # Old password no longer works, new one does.
    assert client.post("/api/auth/login", json={"email": "recover@example.com", "password": "password123"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "recover@example.com", "password": "newpass456"}).status_code == 200


def test_change_password_returns_new_token_and_logout_all_revokes(client):
    data = _signup(client, "change@example.com", "password123")
    token = data["token"]
    headers = {"Authorization": f"Bearer {token}"}
    changed = client.post(
        "/api/auth/change-password",
        json={"current_password": "password123", "new_password": "changed456"},
        headers=headers,
    )
    assert changed.status_code == 200
    new_token = changed.json().get("token")
    assert new_token and new_token != token
    assert client.get("/api/auth/me", headers=headers).status_code == 401
    new_headers = {"Authorization": f"Bearer {new_token}"}
    assert client.get("/api/auth/me", headers=new_headers).status_code == 200

    assert client.post("/api/auth/logout-all", headers=new_headers).status_code == 200
    assert client.get("/api/auth/me", headers=new_headers).status_code == 401


def test_upload_signature_validation_rejects_spoofed_image(client, auth_headers):
    res = client.post(
        "/api/classify/image",
        files={"file": ("fake.png", b"this is not an image at all", "image/png")},
        data={"language": "en"},
        headers=auth_headers,
    )
    assert res.status_code == 400
    assert "valid" in res.json()["detail"].lower()
