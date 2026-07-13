from tests.conftest import signup_and_login


def test_first_signup_becomes_admin(client):
    res = client.post(
        "/auth/signup",
        json={"email": "ceo@corp.com", "password": "password123", "name": "대표"},
    )
    assert res.status_code == 201
    body = res.json()
    assert body["is_admin"] is True
    assert body["rank_label"] == "임원"


def test_second_signup_is_staff(client):
    res = client.post(
        "/auth/signup",
        json={"email": "staff@corp.com", "password": "password123", "name": "신입"},
    )
    assert res.status_code == 201
    body = res.json()
    assert body["is_admin"] is False
    assert body["rank_label"] == "사원"


def test_duplicate_email_rejected(client):
    res = client.post(
        "/auth/signup",
        json={"email": "ceo@corp.com", "password": "password123", "name": "중복"},
    )
    assert res.status_code == 409


def test_login_and_me(client):
    res = client.post("/auth/login", data={"username": "ceo@corp.com", "password": "password123"})
    assert res.status_code == 200
    token = res.json()["access_token"]
    me = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "ceo@corp.com"


def test_wrong_password_rejected(client):
    res = client.post("/auth/login", data={"username": "ceo@corp.com", "password": "wrongpass1"})
    assert res.status_code == 401


def test_unauthenticated_access_blocked(client):
    assert client.get("/documents").status_code == 401
    assert client.post("/chat", json={"message": "hi"}).status_code == 401
