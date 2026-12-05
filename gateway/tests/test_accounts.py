import time
from datetime import timedelta

from sqlalchemy import select

import accounts
from conftest import LOG_FILE, STRONG, register
from db import ResetToken, SessionLocal, User, now


def stored_user(email):
    with SessionLocal() as db:
        return db.scalar(select(User).where(User.email == email))


def test_register_hashes_password_and_signs_in(client):
    response = register(client)
    assert response.status_code == 201
    assert response.json()["user"]["game_id"].startswith("GG-")
    user = stored_user("kid@example.com")
    assert user.password_hash.startswith("$argon2")
    assert STRONG not in user.password_hash
    assert client.get("/api/me").status_code == 200
    assert STRONG not in response.text and user.password_hash not in response.text


def test_password_never_in_logs(client):
    register(client)
    client.post("/api/auth/login", json={"email": "kid@example.com", "password": STRONG})
    with open(LOG_FILE, encoding="utf-8") as handle:
        logs = handle.read()
    assert STRONG not in logs
    assert "kid@example.com" not in logs


def test_weak_passwords_refused(client):
    for password, code in [("short", "password_short"), ("password123", "password_common"),
                           ("detective_kid", "password_is_username"), ("x" * 257, "password_long")]:
        response = register(client, password=password)
        assert response.status_code == 400, password
        assert response.json()["error"]["code"] == code
    response = register(client, email="longname@example.com", username="longusername1", password="longusername1")
    assert response.json()["error"]["code"] == "password_is_username"
    response = register(client, email="abcdefghij@x.io", username="someone", password="abcdefghij@x.io")
    assert response.json()["error"]["code"] == "password_is_email"


def test_passwords_must_match(client):
    assert register(client, again="something else 1").json()["error"]["code"] == "password_mismatch"


def test_email_and_username_rules(client):
    assert register(client, email="not-an-email").json()["error"]["code"] == "email_invalid"
    assert register(client, username="ab").json()["error"]["code"] == "username_invalid"
    assert register(client, username="bad name!").json()["error"]["code"] == "username_invalid"
    assert register(client, username="Admin").json()["error"]["code"] == "username_reserved"
    assert register(client, username="shithead").json()["error"]["code"] == "username_offensive"


def test_email_stored_trimmed_lowercase_and_unique_ignoring_case(client, make_client):
    assert register(client, email="  Kid@Example.COM ").status_code == 201
    assert stored_user("kid@example.com") is not None
    other = make_client()
    duplicate = register(other, email="KID@example.com", username="someone_else")
    assert duplicate.status_code == 409
    assert register(other, email="new@example.com", username="DETECTIVE_KID").status_code == 409


def test_database_enforces_case_insensitive_unique():
    with SessionLocal() as db:
        db.add(User(email="a@b.co", username="abc", game_id="GG-1", password_hash="x"))
        db.commit()
        db.add(User(email="A@B.CO", username="other", game_id="GG-2", password_hash="x"))
        try:
            db.commit()
            raised = False
        except Exception:
            raised = True
        assert raised


def test_wrong_password_and_unknown_email_look_the_same(client, make_client):
    register(client)
    other = make_client()
    started = time.perf_counter()
    wrong = other.post("/api/auth/login", json={"email": "kid@example.com", "password": "wrong password 123"})
    middle = time.perf_counter()
    unknown = other.post("/api/auth/login", json={"email": "nobody@example.com", "password": "wrong password 123"})
    ended = time.perf_counter()
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json() == {"error": {"code": "login_failed", "message": accounts.LOGIN_FAILED}}
    slow, fast = max(middle - started, ended - middle), min(middle - started, ended - middle)
    assert slow < fast * 4


def test_forgot_password_reply_is_always_the_same(client):
    register(client)
    known = client.post("/api/auth/forgot", json={"email": "kid@example.com"})
    unknown = client.post("/api/auth/forgot", json={"email": "ghost@example.com"})
    assert known.status_code == unknown.status_code == 200
    assert known.json() == unknown.json()


def _reset_token(email):
    with SessionLocal() as db:
        return accounts.request_reset(db, email)


def test_reset_token_works_once_and_kills_old_sessions(client):
    register(client)
    assert client.get("/api/me").status_code == 200
    old_access = client.cookies.get("gigsy_access")
    token = _reset_token("kid@example.com")
    with SessionLocal() as db:
        row = db.get(ResetToken, accounts.digest(token))
        assert row is not None and token not in row.token_hash
    first = client.post("/api/auth/reset", json={"token": token, "password": "brand new password 9"})
    assert first.status_code == 200
    second = client.post("/api/auth/reset", json={"token": token, "password": "another new password 9"})
    assert second.status_code == 400
    client.cookies.set("gigsy_access", old_access)
    assert client.get("/api/me").status_code == 401
    assert client.post("/api/auth/login", json={"email": "kid@example.com", "password": "brand new password 9"}).status_code == 200


def test_expired_reset_token_fails(client):
    register(client)
    token = _reset_token("kid@example.com")
    with SessionLocal() as db:
        row = db.get(ResetToken, accounts.digest(token))
        row.expires_at = now() - timedelta(minutes=1)
        db.commit()
    assert client.post("/api/auth/reset", json={"token": token, "password": "brand new password 9"}).status_code == 400


def test_reset_follows_password_rules(client):
    register(client)
    token = _reset_token("kid@example.com")
    assert client.post("/api/auth/reset", json={"token": token, "password": "short"}).status_code == 400


def test_change_password_and_username_need_current_password(client):
    register(client)
    wrong = client.post("/api/me/username", json={"current_password": "nope nope nope", "username": "new_name"})
    assert wrong.status_code == 403
    assert client.post("/api/me/username", json={"current_password": STRONG, "username": "new_name"}).status_code == 200
    bad = client.post("/api/me/password", json={"current_password": "nope", "new_password": "a fresh password 1", "password_again": "a fresh password 1"})
    assert bad.status_code == 403
    good = client.post("/api/me/password", json={"current_password": STRONG, "new_password": "a fresh password 1", "password_again": "a fresh password 1"})
    assert good.status_code == 200
    assert client.get("/api/me").status_code == 401


def test_validation_errors_never_echo_input(client):
    response = client.post("/api/auth/register", json={"email": "x@y.z", "password": "my secret words here"})
    assert response.status_code == 422
    assert "my secret words here" not in response.text
