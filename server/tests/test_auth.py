from tests.conftest import signup_and_login


def test_signup_login_and_me(client):
    headers = signup_and_login(client, nickname="테니스", skill_level="beginner")
    me = client.get("/api/v1/users/me", headers=headers).json()
    assert me["email"] == "a@test.com"
    assert me["skill_level"] == "beginner"
    assert "password_hash" not in me


def test_duplicate_email_and_wrong_password(client):
    signup_and_login(client)
    r = client.post("/api/v1/auth/signup", json={"email": "A@test.com", "password": "password123"})
    assert r.status_code == 409
    r = client.post("/api/v1/auth/login", json={"email": "a@test.com", "password": "wrongpass1"})
    assert r.status_code == 401


def test_short_password_rejected(client):
    r = client.post("/api/v1/auth/signup", json={"email": "b@test.com", "password": "short"})
    assert r.status_code == 422


def test_requires_token(client):
    assert client.get("/api/v1/users/me").status_code == 401
    bad = {"Authorization": "Bearer not-a-token"}
    assert client.get("/api/v1/users/me", headers=bad).status_code == 401


def test_swagger_token_form(client):
    signup_and_login(client)
    r = client.post("/api/v1/auth/token", data={"username": "a@test.com", "password": "password123"})
    assert r.status_code == 200 and r.json()["token_type"] == "bearer"


def test_update_me(client, auth):
    r = client.patch("/api/v1/users/me", headers=auth,
                     json={"dominant_hand": "left", "skill_level": "intermediate", "height_cm": 175})
    assert r.status_code == 200
    body = r.json()
    assert (body["dominant_hand"], body["skill_level"], body["height_cm"]) == ("left", "intermediate", 175)
    r = client.patch("/api/v1/users/me", headers=auth, json={"skill_level": "pro"})
    assert r.status_code == 422


def test_db_url_uses_psycopg_driver():
    from app.config import _normalize_db_url

    assert _normalize_db_url("postgresql://u:p@h/db") == "postgresql+psycopg://u:p@h/db"
    assert _normalize_db_url("sqlite:///x.db") == "sqlite:///x.db"


def test_too_long_korean_password_is_rejected_nicely(client):
    r = client.post("/api/v1/auth/signup", json={"email": "long@test.com", "password": "가" * 30})
    assert r.status_code == 422  # 전에는 서버 오류(500)
