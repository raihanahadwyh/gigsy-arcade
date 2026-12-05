import json

import pytest

import brains
import proxy
from conftest import register

SECRET_WORDS = ["provider", "base_url", "api_key", "gpt-6", "11434", "sk-test", "model_env", "price"]


@pytest.fixture
def real_brains(monkeypatch, tmp_path):
    monkeypatch.setenv("LLM_PROVIDER", "")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-key-123")
    monkeypatch.setenv("LOCAL_MODEL_URL", "http://127.0.0.1:9/v1")
    brains._probe_cache.clear()
    yield


def test_practice_mode_only_offers_practice(client):
    register(client)
    listing = client.get("/api/models").json()
    ready = {b["id"]: b["ready"] for b in listing["brains"]}
    assert listing["practice_only"] is True and listing["current"] == "practice"
    assert ready["practice"] is True and not any(v for k, v in ready.items() if k != "practice")


def test_listing_never_shows_keys_or_addresses(client, real_brains):
    register(client)
    response = client.get("/api/models")
    text = response.text
    for word in SECRET_WORDS:
        assert word not in text, word
    names = {b["id"]: b["name"] for b in response.json()["brains"]}
    assert names["spark"] == "Speedy Spark" and names["owl"] == "Wise Owl"


def test_choose_a_ready_brain_and_refuse_an_unready_one(client, real_brains):
    register(client)
    listing = client.get("/api/models").json()
    ready = {b["id"]: b["ready"] for b in listing["brains"]}
    assert ready["spark"] and ready["owl"] and ready["practice"]
    assert ready["home"] is False
    assert ready["explorer"] is False
    assert listing["current"] == "spark"
    chosen = client.post("/api/me/model", json={"profile": "owl"})
    assert chosen.status_code == 200 and chosen.json()["current"] == "owl"
    assert client.post("/api/me/model", json={"profile": "home"}).status_code == 400
    assert client.post("/api/me/model", json={"profile": "made_up"}).status_code == 400
    assert client.get("/api/models").json()["current"] == "owl"


def test_choice_is_forwarded_to_games(client, real_brains, monkeypatch):
    seen = {}

    async def fake_forward(game, path, method, player, body, brain=""):
        seen["brain"] = brain
        from fastapi.responses import JSONResponse
        return JSONResponse({"ok": True})
    monkeypatch.setattr(proxy, "forward", fake_forward)
    register(client)
    client.post("/api/games/quiz/games", json={"topic": "Space"})
    assert seen["brain"] == "spark"
    client.post("/api/me/model", json={"profile": "practice"})
    client.post("/api/games/quiz/games", json={"topic": "Space"})
    assert seen["brain"] == "practice"


def test_unready_saved_choice_falls_back(client, real_brains, monkeypatch):
    register(client)
    client.post("/api/me/model", json={"profile": "owl"})
    monkeypatch.setenv("OPENAI_API_KEY", "")
    monkeypatch.setenv("LLM_API_KEY", "")
    assert client.get("/api/models").json()["current"] == "practice"


def test_models_file_has_friendly_names():
    from shared import models
    for brain in models.public_list():
        assert brain["name"] and brain["emoji"] and brain["about"]
        assert set(brain) == {"id", "name", "emoji", "about", "traits", "local"}
    json.dumps(models.public_list())
