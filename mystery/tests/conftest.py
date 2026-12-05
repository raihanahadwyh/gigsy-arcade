import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
ROOT = HERE.parent
_tmp = tempfile.mkdtemp(prefix="gigsy-mystery-")
os.environ.update({
    "GIGSY_ENV_FILE": str(Path(_tmp) / "none.env"),
    "LLM_PROVIDER": "fake",
    "INTERNAL_SECRET": "internal-test-secret-123456789012",
    "MYSTERY_DATA_DIR": _tmp,
    "GATEWAY_URL": "http://127.0.0.1:9",
})
for path in (str(ROOT), str(HERE)):
    if path not in sys.path:
        sys.path.insert(0, path)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import games  # noqa: E402
import main  # noqa: E402

HEADERS = {"x-internal-secret": os.environ["INTERNAL_SECRET"], "x-player-id": "7"}
REPORTS = []


@pytest.fixture(autouse=True)
def capture_reports(monkeypatch):
    REPORTS.clear()

    def fake_report(*args):
        REPORTS.append(args)
        return True
    monkeypatch.setattr(games, "report_result", fake_report)
    yield


@pytest.fixture
def client():
    with TestClient(main.app) as c:
        yield c


def new_game(client, headers=HEADERS):
    return client.post("/games", headers=headers).json()["id"]


def ask(client, gid, suspect, question, headers=HEADERS):
    import json
    response = client.post(f"/games/{gid}/ask", headers=headers, json={"suspect": suspect, "question": question})
    if response.headers.get("content-type", "").startswith("application/json"):
        return response, []
    return response, [json.loads(line) for line in response.text.splitlines() if line.strip()]
