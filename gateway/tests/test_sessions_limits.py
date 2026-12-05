import time

import jwt

import config
import limits
from conftest import STRONG, register


def test_sixth_wrong_password_is_429_then_works_after_wait(client, monkeypatch):
    register(client)
    monkeypatch.setitem(config.LIMITS, "login", (5, 2))
    for _ in range(5):
        assert client.post("/api/auth/login", json={"email": "kid@example.com", "password": "wrong guess 12345"}).status_code == 401
    blocked = client.post("/api/auth/login", json={"email": "kid@example.com", "password": STRONG})
    assert blocked.status_code == 429
    assert int(blocked.headers["Retry-After"]) >= 1
    time.sleep(2.1)
    assert client.post("/api/auth/login", json={"email": "kid@example.com", "password": STRONG}).status_code == 200


def test_register_is_rate_limited_by_ip(client, monkeypatch):
    monkeypatch.setitem(config.LIMITS, "register", (2, 3600))
    register(client, email="a1@example.com", username="aaa_1")
    register(client, email="a2@example.com", username="aaa_2")
    third = register(client, email="a3@example.com", username="aaa_3")
    assert third.status_code == 429 and "Retry-After" in third.headers


def test_forgot_is_rate_limited(client):
    for _ in range(3):
        assert client.post("/api/auth/forgot", json={"email": "x@example.com"}).status_code == 200
    assert client.post("/api/auth/forgot", json={"email": "x@example.com"}).status_code == 429


def test_client_cannot_fake_ip_with_forwarded_for(client, monkeypatch):
    monkeypatch.setitem(config.LIMITS, "register", (1, 3600))
    monkeypatch.setattr(config, "TRUSTED_PROXY_IPS", {"10.9.9.9"})
    register(client, email="b1@example.com", username="bbb_1")
    spoofed = client.post("/api/auth/register", headers={"X-Forwarded-For": "1.2.3.4"},
                          json={"email": "b2@example.com", "username": "bbb_2", "password": STRONG, "password_again": STRONG})
    assert spoofed.status_code == 429


def test_signed_out_calls_to_games_are_401(client):
    for method, path in [("POST", "/api/games/mystery/games"), ("GET", "/api/games/quiz/games/abc"),
                         ("POST", "/api/games/kitchen/orders"), ("GET", "/api/leaderboard/mystery"), ("GET", "/api/me")]:
        assert client.request(method, path, json={}).status_code == 401


def test_tampered_token_refused(client):
    register(client)
    token = client.cookies.get("gigsy_access")
    head, body, sig = token.split(".")
    client.cookies.set("gigsy_access", f"{head}.{body}.{sig[:-2]}xx")
    assert client.get("/api/me").status_code == 401


def test_none_algorithm_refused(client):
    register(client)
    claims = jwt.decode(client.cookies.get("gigsy_access"), options={"verify_signature": False})
    forged = jwt.encode(claims, key=None, algorithm="none")
    client.cookies.set("gigsy_access", forged)
    assert client.get("/api/me").status_code == 401


def test_expired_token_refused(client):
    register(client)
    claims = jwt.decode(client.cookies.get("gigsy_access"), options={"verify_signature": False})
    claims["exp"] = int(time.time()) - 300
    claims["iat"] = int(time.time()) - 1200
    client.cookies.set("gigsy_access", jwt.encode(claims, "test-secret-that-is-at-least-32-bytes-long!!", algorithm="HS256"))
    assert client.get("/api/me").status_code == 401


def test_token_has_no_private_claims(client):
    register(client)
    claims = jwt.decode(client.cookies.get("gigsy_access"), options={"verify_signature": False})
    assert set(claims) == {"sub", "iat", "exp", "jti", "role", "ver"}
    assert "@" not in str(claims)


def test_cookie_flags(client, monkeypatch):
    monkeypatch.setattr(config, "TRUSTED_PROXY_IPS", {"testclient"})
    response = register(client)
    cookies = response.headers.get_list("set-cookie")
    access = next(c for c in cookies if c.startswith("gigsy_access="))
    assert "HttpOnly" in access and "SameSite=lax" in access.replace("Lax", "lax")
    secure = client.post("/api/auth/login", headers={"X-Forwarded-Proto": "https"},
                         json={"email": "kid@example.com", "password": STRONG})
    assert all("Secure" in c for c in secure.headers.get_list("set-cookie"))


def test_sign_out_cancels_token(client):
    register(client)
    access = client.cookies.get("gigsy_access")
    client.post("/api/auth/logout")
    client.cookies.set("gigsy_access", access)
    assert client.get("/api/me").status_code == 401


def test_sign_out_everywhere(client, make_client):
    register(client)
    other = make_client()
    other.post("/api/auth/login", json={"email": "kid@example.com", "password": STRONG})
    assert other.get("/api/me").status_code == 200
    client.post("/api/auth/logout-all")
    assert other.get("/api/me").status_code == 401


def test_refresh_rotates_and_detects_reuse(client):
    register(client)
    old_refresh = client.cookies.get("gigsy_refresh")
    assert client.post("/api/auth/refresh").status_code == 200
    new_refresh = client.cookies.get("gigsy_refresh")
    assert new_refresh != old_refresh
    client.cookies.set("gigsy_refresh", old_refresh, path="/api/auth")
    assert client.post("/api/auth/refresh").status_code == 401
    client.cookies.set("gigsy_refresh", new_refresh, path="/api/auth")
    assert client.post("/api/auth/refresh").status_code == 401


def test_game_actions_rate_limited_per_player(client, monkeypatch):
    register(client)
    monkeypatch.setitem(config.LIMITS, "action", (2, 60))
    codes = [client.post("/api/games/mystery/games/abc/ask", json={"suspect": "s1", "question": "hi there"}).status_code
             for _ in range(3)]
    assert codes[-1] == 429


def test_daily_model_budget(client, monkeypatch):
    register(client)
    monkeypatch.setattr(config, "DAILY_MODEL_ACTIONS", 1)
    first = client.post("/api/games/mystery/games/abc/ask", json={"suspect": "s1", "question": "hi there"})
    assert first.status_code != 429
    second = client.post("/api/games/mystery/games/abc/ask", json={"suspect": "s1", "question": "hi there"})
    assert second.status_code == 429 and "tomorrow" in second.json()["error"]["message"]


def test_unknown_game_paths_are_404(client):
    register(client)
    assert client.post("/api/games/mystery/admin", json={}).status_code == 404
    assert client.post("/api/games/nope/games", json={}).status_code == 404
    assert client.get("/api/games/quiz/games/../../etc").status_code in (404, 405)


def test_game_service_down_gives_friendly_503(client, monkeypatch):
    import proxy
    monkeypatch.setitem(proxy.SERVICES, "quiz", "http://127.0.0.1:9")
    register(client)
    response = client.post("/api/games/quiz/games", json={"topic": "Space"})
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "unavailable"


def test_limits_memory_store_reset():
    limits.store.reset()
