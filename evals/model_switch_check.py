"""Model-agnostic check: play all three games through a stand-in local model, switch brains, and prove each
framework (LangGraph, CrewAI, ADK) called the model the player chose. Free: no key and no internet needed.

    python evals/model_switch_check.py
"""
import json
import secrets
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from stack import running_stack, venv_python  # noqa: E402

MOCK_PORT = 18990
PROFILES = {
    "default": "home",
    "profiles": [
        {"id": "practice", "name": "Practice Pal", "emoji": "🧸", "about": "Practice.", "traits": {}, "provider": "fake"},
        {"id": "home", "name": "Home Buddy", "emoji": "🏡", "about": "On this computer.", "traits": {},
         "provider": "openai_compatible", "model": "mock-home-llama", "base_url": f"http://127.0.0.1:{MOCK_PORT}/v1",
         "api_key_env": "MOCK_LOCAL_KEY", "local": True},
        {"id": "spark", "name": "Speedy Spark", "emoji": "⚡", "about": "Quick.", "traits": {},
         "provider": "openai_compatible", "model": "mock-spark", "base_url": f"http://127.0.0.1:{MOCK_PORT}/v1",
         "api_key_env": "MOCK_SPARK_KEY"},
    ],
}


def wait_ok(url):
    for _ in range(60):
        try:
            if httpx.get(url, timeout=1).status_code == 200:
                return
        except httpx.HTTPError:
            time.sleep(0.3)
    raise SystemExit(f"{url} did not start")


def play_all(client):
    gid = client.post("/api/games/mystery/games", json={}).json()["id"]
    r = client.post(f"/api/games/mystery/games/{gid}/ask", json={"suspect": "s2", "question": "Who carried the tea?"})
    assert '"type": "token"' in r.text, r.text[:300]
    client.post(f"/api/games/mystery/games/{gid}/search", json={"room": "r4"})
    client.post(f"/api/games/mystery/games/{gid}/files", json={"question": "What does the stairs camera show?"})
    job = client.post("/api/games/kitchen/orders", json={"ingredients": ["rice", "egg", "spinach", "carrot", "chicken"],
                                                         "allergies": ["peanut"], "servings": 2}).json()
    for _ in range(120):
        state = client.get(f"/api/games/kitchen/orders/{job['id']}").json()
        if state["status"] != "cooking":
            break
        time.sleep(0.3)
    assert state["status"] == "done", state
    quiz = client.post("/api/games/quiz/games", json={"topic": "Space"}).json()
    assert quiz["on_air"], quiz
    client.post(f"/api/games/quiz/games/{quiz['id']}/answer", json={"choice": 0})


def main():
    tmp = Path(tempfile.mkdtemp(prefix="gigsy-brains-"))
    models_file = tmp / "models.json"
    models_file.write_text(json.dumps(PROFILES), encoding="utf-8")
    mock = subprocess.Popen([venv_python("gateway"), "-m", "uvicorn", "mock_llm_server:app", "--host", "127.0.0.1",
                             "--port", str(MOCK_PORT), "--log-level", "warning"], cwd=HERE)
    failures = []
    try:
        wait_ok(f"http://127.0.0.1:{MOCK_PORT}/v1/models")
        env = {"GIGSY_MODELS_FILE": str(models_file), "MOCK_LOCAL_KEY": "", "MOCK_SPARK_KEY": "mock-key",
               "LIMIT_OVERRIDES": json.dumps({"new_game": [1000, 3600], "action": [1000, 60], "poll": [1000, 60]})}
        with running_stack(model="real", base_port=18400, extra_env=env) as stack:
            client = httpx.Client(base_url=stack["gateway"], timeout=120)
            name = "brain_" + secrets.token_hex(3)
            client.post("/api/auth/register", json={"email": f"{name}@example.com", "username": name,
                                                    "password": "switching brains 123", "password_again": "switching brains 123"})
            listing = client.get("/api/models").json()
            print("Brains offered:", [(b["emoji"], b["name"], "ready" if b["ready"] else "not ready") for b in listing["brains"]])
            if listing["current"] != "home":
                failures.append(f"default brain was {listing['current']}, expected home")

            play_all(client)
            log = httpx.get(f"http://127.0.0.1:{MOCK_PORT}/_log").json()
            for game in ("mystery", "kitchen", "quiz"):
                calls = [c for c in log if c["game"] == game]
                models_used = {c["model"] for c in calls}
                print(f"  Home Buddy  · {game:8s}: {len(calls)} calls to {models_used}")
                if not calls or models_used != {"mock-home-llama"}:
                    failures.append(f"{game} did not use the local model: {models_used}")
            if not any(c["stream"] for c in log if c["game"] == "mystery"):
                failures.append("mystery replies were not streamed from the local model")

            before = len(log)
            if client.post("/api/me/model", json={"profile": "spark"}).status_code != 200:
                failures.append("could not switch to Speedy Spark")
            play_all(client)
            log = httpx.get(f"http://127.0.0.1:{MOCK_PORT}/_log").json()[before:]
            for game in ("mystery", "kitchen", "quiz"):
                calls = [c for c in log if c["game"] == game]
                models_used = {c["model"] for c in calls}
                print(f"  Speedy Spark · {game:8s}: {len(calls)} calls to {models_used}")
                if not calls or models_used != {"mock-spark"}:
                    failures.append(f"{game} did not switch to the chosen brain: {models_used}")

            calls_before = len(httpx.get(f"http://127.0.0.1:{MOCK_PORT}/_log").json())
            client.post("/api/me/model", json={"profile": "practice"})
            play_all(client)
            if len(httpx.get(f"http://127.0.0.1:{MOCK_PORT}/_log").json()) != calls_before:
                failures.append("Practice Pal still called the model server")
            else:
                print("  Practice Pal · all games: 0 calls to the model server (built-in practice brain)")
    finally:
        mock.terminate()
    print("MODEL SWITCH CHECK:", "PASS" if not failures else "FAIL")
    for failure in failures:
        print("  ✗", failure)
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
