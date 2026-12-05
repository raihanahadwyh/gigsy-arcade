import os

from conftest import STRONG, register

SECRET = os.environ["INTERNAL_SECRET"]


def player_id(client):
    from db import SessionLocal, User
    from sqlalchemy import select
    game_id = client.get("/api/me").json()["user"]["game_id"]
    with SessionLocal() as db:
        return str(db.scalar(select(User.id).where(User.game_id == game_id)))


def report(client, pid, game, ref, outcome, points, effort, secret=SECRET):
    return client.post("/internal/results", headers={"x-internal-secret": secret},
                       json={"player_id": pid, "game": game, "game_ref": ref, "outcome": outcome, "points": points, "effort": effort})


def test_results_need_internal_secret(client):
    register(client)
    pid = player_id(client)
    assert report(client, pid, "quiz", "g1", "finished", 30, 1, secret="wrong").status_code == 403
    assert client.post("/api/internal/results", json={}).status_code in (401, 404, 405)
    assert client.post("/api/leaderboard/quiz", json={"points": 999}).status_code == 405


def test_each_board_shows_only_its_game_and_counts_once(client, make_client):
    register(client)
    a = player_id(client)
    other = make_client()
    register(other, email="chef@example.com", username="chef_kid")
    b = player_id(other)
    assert report(client, a, "mystery", "m1", "won", 1, 5).json()["recorded"] is True
    assert report(client, a, "mystery", "m1", "won", 1, 5).json()["recorded"] is False
    report(client, b, "kitchen", "k1", "served", 8, 1)
    report(client, b, "quiz", "q1", "finished", 40, 1)
    mystery = client.get("/api/leaderboard/mystery").json()
    kitchen = client.get("/api/leaderboard/kitchen").json()
    quiz = client.get("/api/leaderboard/quiz").json()
    assert [r["username"] for r in mystery["top"]] == ["detective_kid"]
    assert mystery["top"][0]["cases_solved"] == 1
    assert [r["username"] for r in kitchen["top"]] == ["chef_kid"]
    assert [r["username"] for r in quiz["top"]] == ["chef_kid"]
    assert quiz["you"] is None
    for board in (mystery, kitchen, quiz):
        text = str(board)
        assert "@" not in text and "user_id" not in text


def test_ranking_rules(client, make_client):
    register(client)
    a = player_id(client)
    other = make_client()
    register(other, email="b@example.com", username="bbb_kid")
    b = player_id(other)
    report(client, a, "mystery", "1", "won", 1, 10)
    report(client, b, "mystery", "2", "won", 1, 4)
    top = client.get("/api/leaderboard/mystery").json()["top"]
    assert [r["username"] for r in top] == ["bbb_kid", "detective_kid"]


def test_own_rank_outside_top_ten(client, make_client, monkeypatch):
    import config
    monkeypatch.setitem(config.LIMITS, "register", (50, 3600))
    register(client)
    me = player_id(client)
    for i in range(11):
        c = make_client()
        register(c, email=f"p{i}@example.com", username=f"player_{i}")
        report(c, player_id(c), "quiz", f"q{i}", "finished", 100 + i, 1)
    report(client, me, "quiz", "mine", "finished", 10, 1)
    board = client.get("/api/leaderboard/quiz").json()
    assert len(board["top"]) == 10
    assert board["you"]["rank"] == 12


def test_deleting_account_removes_from_boards(client, make_client):
    register(client)
    report(client, player_id(client), "quiz", "q1", "finished", 50, 1)
    assert client.request("DELETE", "/api/me", json={"password": STRONG}).status_code == 200
    viewer = make_client()
    register(viewer, email="v@example.com", username="viewer_1")
    assert viewer.get("/api/leaderboard/quiz").json()["top"] == []


def test_passport_unlock_rules(client):
    register(client)
    pid = player_id(client)
    locked = client.post("/api/me/unlocks", json={"profession": "doctor"})
    assert locked.status_code == 403
    report(client, pid, "mystery", "m", "won", 1, 3)
    report(client, pid, "kitchen", "k", "served", 8, 0)
    state = client.get("/api/me/passport").json()
    assert state["stamps"] == 2 and not state["complete"]
    report(client, pid, "quiz", "q", "finished", 30, 1)
    state = client.get("/api/me/passport").json()
    assert state["complete"] and state["free_unlocks"] == 1
    assert state["jobs"]["mystery"]["rank"] == "Junior"
    assert state["sparks"] > 0
    assert client.post("/api/me/unlocks", json={"profession": "doctor"}).status_code == 200
    assert client.post("/api/me/unlocks", json={"profession": "mechanic"}).status_code == 403
    assert client.post("/api/me/unlocks", json={"profession": "wizard"}).status_code == 404
    assert "doctor" in client.get("/api/me/passport").json()["unlocked"]


def test_purchase_needs_parent_password(client):
    register(client)
    assert client.post("/api/me/purchases", json={"item": "doctor", "current_password": "wrong one 123"}).status_code == 403
    ok = client.post("/api/me/purchases", json={"item": "doctor", "current_password": STRONG})
    assert ok.status_code == 202 and ok.json()["status"] == "coming_soon"
    assert "doctor" not in client.get("/api/me/passport").json()["unlocked"]


FORBIDDEN = ["$argon2", "internal-test-secret", "test-secret-that-is", "Traceback", "password_hash", "token_hash"]


def test_response_scan(client, make_client):
    other = make_client()
    register(other, email="secret.person@example.com", username="other_kid")
    report(other, player_id(other), "quiz", "x", "finished", 20, 1)
    responses = [register(client), client.get("/api/me"), client.get("/api/me/passport"),
                 client.get("/api/leaderboard/quiz"), client.get("/api/leaderboard/mystery"),
                 client.get("/api/health"), client.post("/api/auth/forgot", json={"email": "secret.person@example.com"}),
                 client.post("/api/auth/login", json={"email": "secret.person@example.com", "password": "wrong guess 123"}),
                 client.post("/api/games/quiz/games", json={"topic": "Space"}), client.post("/api/auth/refresh")]
    for response in responses:
        for word in FORBIDDEN + [STRONG, "secret.person@example.com"]:
            assert word not in response.text, (word, response.request.url)
        assert response.headers.get("cache-control") == "no-store"
        assert response.headers.get("x-content-type-options") == "nosniff"
