import os
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
ROOT = HERE.parent
_tmp = tempfile.mkdtemp(prefix="gigsy-kitchen-")
os.environ.update({
    "GIGSY_ENV_FILE": str(Path(_tmp) / "none.env"),
    "LLM_PROVIDER": "fake",
    "INTERNAL_SECRET": "internal-test-secret-123456789012",
    "GATEWAY_URL": "http://127.0.0.1:9",
})
for path in (str(ROOT), str(HERE)):
    if path not in sys.path:
        sys.path.insert(0, path)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import jobs  # noqa: E402
import main  # noqa: E402

HEADERS = {"x-internal-secret": os.environ["INTERNAL_SECRET"], "x-player-id": "7"}
REPORTS = []
STANDARD = ["rice", "egg", "spinach", "carrot", "chicken"]


@pytest.fixture(autouse=True)
def capture_reports(monkeypatch):
    REPORTS.clear()
    jobs.JOBS.clear()

    def fake_report(*args):
        REPORTS.append(args)
        return True
    monkeypatch.setattr(jobs, "report_result", fake_report)
    yield


@pytest.fixture
def client():
    with TestClient(main.app) as c:
        yield c


def order(client, ingredients, allergies=(), servings=2, headers=HEADERS):
    return client.post("/orders", headers=headers, json={"ingredients": list(ingredients), "allergies": list(allergies),
                                                         "servings": servings})


def wait(client, job_id, headers=HEADERS, timeout=60):
    end = time.time() + timeout
    while time.time() < end:
        job = client.get(f"/orders/{job_id}", headers=headers).json()
        if job["status"] != "cooking":
            return job
        time.sleep(0.05)
    raise AssertionError("job did not finish")


def cook(client, ingredients, allergies=()):
    response = order(client, ingredients, allergies)
    assert response.status_code == 202, response.text
    return wait(client, response.json()["id"])
