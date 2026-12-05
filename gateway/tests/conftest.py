import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
ROOT = HERE.parent
_tmp = tempfile.mkdtemp(prefix="gigsy-gw-")
os.environ.update({
    "GIGSY_ENV_FILE": str(Path(_tmp) / "none.env"),
    "DATABASE_URL": os.environ.get("GIGSY_TEST_DATABASE_URL") or f"sqlite:///{_tmp}/test.db",
    "REDIS_URL": os.environ.get("GIGSY_TEST_REDIS_URL") or "memory://",
    "JWT_SECRET": "test-secret-that-is-at-least-32-bytes-long!!",
    "INTERNAL_SECRET": "internal-test-secret-123456789012",
    "LLM_PROVIDER": "fake",
    "SMTP_HOST": "",
    "LOG_FILE": str(Path(_tmp) / "gateway.log"),
})
for path in (str(ROOT), str(HERE)):
    if path not in sys.path:
        sys.path.insert(0, path)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import limits  # noqa: E402
import main  # noqa: E402
import results  # noqa: E402
from db import Base, engine  # noqa: E402

STRONG = "correct horse battery"
LOG_FILE = os.environ["LOG_FILE"]


@pytest.fixture(autouse=True)
def fresh():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    limits.store.reset()
    results.clear_cache()
    yield


@pytest.fixture
def client():
    with TestClient(main.app) as c:
        yield c


@pytest.fixture
def make_client():
    clients = []

    def _make():
        c = TestClient(main.app)
        c.__enter__()
        clients.append(c)
        return c
    yield _make
    for c in clients:
        c.__exit__(None, None, None)


def register(client, email="kid@example.com", username="detective_kid", password=STRONG, again=None):
    return client.post("/api/auth/register", json={"email": email, "username": username, "password": password,
                                                    "password_again": again if again is not None else password})
