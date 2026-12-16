"""Registration, login, and protected routes."""

from conftest import register_and_login


def test_register_and_login(client):
    r = client.post("/auth/register", json={"username": "anthony", "password": "studyhard123"})
    assert r.status_code == 201
    assert r.json()["username"] == "anthony"
    assert "hashed_password" not in r.json()

    r = client.post("/auth/token", data={"username": "anthony", "password": "studyhard123"})
    assert r.status_code == 200
    assert r.json()["token_type"] == "bearer"


def test_duplicate_username_is_rejected(client):
    client.post("/auth/register", json={"username": "anthony", "password": "studyhard123"})
    r = client.post("/auth/register", json={"username": "anthony", "password": "different123"})
    assert r.status_code == 400


def test_wrong_password_returns_401(client):
    client.post("/auth/register", json={"username": "anthony", "password": "studyhard123"})
    r = client.post("/auth/token", data={"username": "anthony", "password": "wrongpass1"})
    assert r.status_code == 401


def test_protected_route_needs_a_token(client):
    assert client.get("/auth/me").status_code == 401
    assert client.get("/documents").status_code == 401
    assert client.get("/documents", headers={"Authorization": "Bearer not-a-real-token"}).status_code == 401


def test_me_returns_the_logged_in_user(client):
    headers = register_and_login(client, "maria")
    r = client.get("/auth/me", headers=headers)
    assert r.status_code == 200
    assert r.json()["username"] == "maria"


def test_short_password_returns_422(client):
    r = client.post("/auth/register", json={"username": "anthony", "password": "short"})
    assert r.status_code == 422
