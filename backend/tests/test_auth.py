def test_signup_login_and_me_flow(client):
    signup_res = client.post(
        "/api/auth/signup",
        json={
            "name": "Charan Eco",
            "email": "charan@example.com",
            "password": "password123",
            "preferred_language": "te",
        },
    )
    assert signup_res.status_code == 200
    data = signup_res.json()
    token = data["token"]
    assert data["user"]["email"] == "charan@example.com"
    assert data["user"]["preferred_language"] == "te"

    # Duplicate email rejected
    dup = client.post(
        "/api/auth/signup",
        json={"name": "Other", "email": "charan@example.com", "password": "password123"},
    )
    assert dup.status_code == 409

    # Wrong password rejected
    bad_login = client.post(
        "/api/auth/login",
        json={"email": "charan@example.com", "password": "wrongpassword"},
    )
    assert bad_login.status_code == 401

    # Valid login works
    login_res = client.post(
        "/api/auth/login",
        json={"email": "charan@example.com", "password": "password123"},
    )
    assert login_res.status_code == 200
    assert login_res.json()["user"]["id"] == data["user"]["id"]

    # /me verifies bearer token
    me_res = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_res.status_code == 200
    assert me_res.json()["name"] == "Charan Eco"

    # Missing/invalid token rejected
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer bad.tok.en"}).status_code == 401
