"""Start the gateway and the three game services as local processes (one venv each) for evals and the cost report."""
import contextlib
import os
import secrets
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
SERVICES = ["gateway", "mystery", "kitchen", "quiz"]


def venv_python(service):
    base = ROOT / service / ".venv"
    for candidate in (base / "bin" / "python", base / "Scripts" / "python.exe"):
        if candidate.exists():
            return str(candidate)
    raise SystemExit(f"{service}/.venv is missing. Run the setup script first (see DEVELOPING.md).")


@contextlib.contextmanager
def running_stack(model="fake", base_port=18300, recorder_file=None, extra_env=None, quiet=True):
    tmp = Path(tempfile.mkdtemp(prefix="gigsy-stack-"))
    ports = {name: base_port + i for i, name in enumerate(SERVICES)}
    env = dict(os.environ)
    env.update({
        "PYTHONPATH": str(ROOT),
        "DATABASE_URL": f"sqlite:///{tmp}/gateway.db",
        "REDIS_URL": "memory://",
        "JWT_SECRET": secrets.token_urlsafe(48),
        "INTERNAL_SECRET": secrets.token_urlsafe(32),
        "GATEWAY_URL": f"http://127.0.0.1:{ports['gateway']}",
        "MYSTERY_URL": f"http://127.0.0.1:{ports['mystery']}",
        "KITCHEN_URL": f"http://127.0.0.1:{ports['kitchen']}",
        "QUIZ_URL": f"http://127.0.0.1:{ports['quiz']}",
        "MYSTERY_DATA_DIR": str(tmp / "mystery"),
        "SMTP_HOST": "",
        "DAILY_MODEL_ACTIONS": "100000",
        "LOG_LEVEL": "WARNING",
    })
    if model == "fake":
        env["LLM_PROVIDER"] = "fake"
    elif env.get("LLM_PROVIDER", "") == "fake":
        env.pop("LLM_PROVIDER")
    if recorder_file:
        env["RECORDER_FILE"] = str(recorder_file)
    env.update(extra_env or {})
    processes = []
    try:
        for name in SERVICES:
            service_env = dict(env, SERVICE_NAME=name, LOG_FILE=str(tmp / f"{name}.log"))
            out = subprocess.DEVNULL if quiet else None
            processes.append(subprocess.Popen(
                [venv_python(name), "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", str(ports[name]),
                 "--log-level", "warning", "--no-proxy-headers", "--no-server-header"], cwd=ROOT / name, env=service_env, stdout=out, stderr=out))
        deadline = time.time() + 90
        for name in SERVICES:
            url = f"http://127.0.0.1:{ports[name]}/" + ("api/health" if name == "gateway" else "health")
            while True:
                try:
                    if httpx.get(url, timeout=2).status_code == 200:
                        break
                except httpx.HTTPError:
                    pass
                if time.time() > deadline:
                    raise SystemExit(f"{name} did not start. Check {tmp}/{name}.log")
                time.sleep(0.4)
        yield {"gateway": f"http://127.0.0.1:{ports['gateway']}", "ports": ports, "env": env, "tmp": tmp}
    finally:
        for process in processes:
            process.terminate()
        for process in processes:
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()


if __name__ == "__main__":
    base = int(sys.argv[2]) if len(sys.argv) > 2 else 8300
    with running_stack(model=sys.argv[1] if len(sys.argv) > 1 else "fake", base_port=base, quiet=False) as stack:
        print("Stack running at", stack["gateway"], "- press Ctrl+C to stop")
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass
