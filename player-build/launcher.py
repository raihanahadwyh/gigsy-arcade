"""Gigsy launcher for the Player build.

Starts the gateway, the three games and the web page on 127.0.0.1, opens the browser, and stops everything when the
window is closed. On first run it asks a grown-up to connect at least one AI brain (an OpenAI key, a model running on
this computer such as Ollama or LM Studio, or any other OpenAI-compatible service, each with a Test button) and an
optional email and app password for Forgot password. Settings live only in the player's own data folder, never in the installer.

    gigsy                 normal start (window)
    gigsy --headless      no window (for testing); uses GIGSY_API_KEY, or GIGSY_PRACTICE=1 for the practice model
"""
import json
import os
import secrets
import socket
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

APP = "Gigsy"
PORTS = {"gateway": 8300, "mystery": 8301, "kitchen": 8302, "quiz": 8303, "web": 3100}
DEFAULT_MODEL = "gpt-6-luna"
FROZEN = getattr(sys, "frozen", False)
HERE = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent
REPO = HERE.parent


def data_dir():
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    path = base / APP
    path.mkdir(parents=True, exist_ok=True)
    return path


SETTINGS = data_dir() / "settings.json"


def load_settings():
    try:
        return json.loads(SETTINGS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_settings(values):
    values.setdefault("jwt_secret", secrets.token_urlsafe(48))
    values.setdefault("internal_secret", secrets.token_urlsafe(32))
    SETTINGS.write_text(json.dumps(values, indent=2), encoding="utf-8")
    if os.name != "nt":
        os.chmod(SETTINGS, 0o600)
    return values


def test_service(base_url, key="", model=""):
    """Ask an OpenAI-compatible service for its model list (OpenAI, Ollama, LM Studio, OpenRouter, ...)."""
    url = base_url.rstrip("/") + "/models"
    headers = {"Authorization": f"Bearer {key}"} if key else {}
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=10) as response:
            names = [m.get("id") for m in json.loads(response.read().decode()).get("data", [])]
        if model and names and model not in names:
            return True, f"Connected, but '{model}' isn't in its model list. Check the name."
        return True, "Connected!"
    except urllib.error.HTTPError as error:
        return False, "That key was not accepted." if error.code in (401, 403) else f"The service answered {error.code}."
    except (OSError, ValueError):
        return False, "Could not reach that address. Is it running?"


def test_key(key, model=DEFAULT_MODEL):
    return test_service("https://api.openai.com/v1", key, model)


def has_brain(values):
    return bool(values.get("api_key") or values.get("local_model") or (values.get("custom_url") and values.get("custom_model")))


def command_for(service):
    """The bundled program in the Player build, or the developer's venv when running from source."""
    if FROZEN:
        exe = HERE / "services" / f"gigsy-{service}" / (f"gigsy-{service}.exe" if os.name == "nt" else f"gigsy-{service}")
        return [str(exe)], None
    venv = REPO / service / ".venv"
    python = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    return [str(python), "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", str(PORTS[service]),
            "--no-proxy-headers", "--no-server-header", "--log-level", "warning"], REPO / service


def web_command():
    if FROZEN:
        node = HERE / "node" / ("node.exe" if os.name == "nt" else "node")
        return [str(node), str(HERE / "web" / ".output" / "server" / "index.mjs")]
    return ["node", str(REPO / "web" / ".output" / "server" / "index.mjs")]


def service_env(values, service):
    data = data_dir()
    (data / "logs").mkdir(exist_ok=True)
    env = dict(os.environ)
    practice = values.get("practice") or os.environ.get("GIGSY_PRACTICE") == "1"
    env.update({
        "SERVICE_NAME": service,
        "PORT": str(PORTS.get(service, 0)),
        "PYTHONPATH": str(REPO),
        "GIGSY_ENV_FILE": str(data / "no.env"),
        "LLM_PROVIDER": "fake" if practice else "",
        "GIGSY_MODELS_FILE": str((HERE if FROZEN else REPO) / "models.json"),
        "OPENAI_API_KEY": values.get("api_key", ""),
        "LOCAL_MODEL_URL": values.get("local_url", "") or "http://127.0.0.1:11434/v1",
        "LOCAL_MODEL": values.get("local_model", ""),
        "LOCAL_MODEL_API_KEY": values.get("local_key", ""),
        "CUSTOM_MODEL_URL": values.get("custom_url", ""),
        "CUSTOM_MODEL": values.get("custom_model", ""),
        "CUSTOM_MODEL_API_KEY": values.get("custom_key", ""),
        "DATABASE_URL": f"sqlite:///{(data / 'gigsy.db').as_posix()}",
        "REDIS_URL": "memory://",
        "JWT_SECRET": values["jwt_secret"],
        "INTERNAL_SECRET": values["internal_secret"],
        "GATEWAY_URL": f"http://127.0.0.1:{PORTS['gateway']}",
        "MYSTERY_URL": f"http://127.0.0.1:{PORTS['mystery']}",
        "KITCHEN_URL": f"http://127.0.0.1:{PORTS['kitchen']}",
        "QUIZ_URL": f"http://127.0.0.1:{PORTS['quiz']}",
        "MYSTERY_DATA_DIR": str(data / "mystery"),
        "SITE_URL": f"http://127.0.0.1:{PORTS['web']}",
        "LOG_FILE": str(data / "logs" / f"{service}.log"),
        "SMTP_HOST": "smtp.gmail.com" if values.get("email") and values.get("app_password") else "",
        "SMTP_PORT": "587", "SMTP_STARTTLS": "true",
        "SMTP_USER": values.get("email", ""), "SMTP_PASSWORD": values.get("app_password", ""),
        "MAIL_FROM": values.get("email", ""),
        "CREWAI_DISABLE_TELEMETRY": "true", "OTEL_SDK_DISABLED": "true", "CREWAI_TRACING_ENABLED": "false",
        "PORT_WEB": str(PORTS["web"]),
        "NUXT_GATEWAY_URL": f"http://127.0.0.1:{PORTS['gateway']}",
        "HOST": "127.0.0.1",
    })
    if service == "web":
        env["PORT"] = str(PORTS["web"])
    return env


def port_free(port):
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", port)) != 0


def wait_for(url, seconds=90):
    end = time.time() + seconds
    while time.time() < end:
        try:
            with urllib.request.urlopen(url, timeout=2) as response:
                if response.status == 200:
                    return True
        except OSError:
            time.sleep(0.5)
    return False


class Arcade:
    def __init__(self, values):
        self.values = values
        self.processes = []

    def start(self):
        busy = [name for name, port in PORTS.items() if not port_free(port)]
        if busy:
            raise RuntimeError(f"Ports in use ({', '.join(busy)}). Is Gigsy already running?")
        (data_dir() / "logs").mkdir(exist_ok=True)
        flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        for service in ("gateway", "mystery", "kitchen", "quiz"):
            cmd, cwd = command_for(service)
            log = open(data_dir() / "logs" / f"{service}.out", "a", encoding="utf-8")
            self.processes.append(subprocess.Popen(cmd, cwd=cwd, env=service_env(self.values, service), stdout=log,
                                                   stderr=subprocess.STDOUT, creationflags=flags))
        log = open(data_dir() / "logs" / "web.out", "a", encoding="utf-8")
        self.processes.append(subprocess.Popen(web_command(), env=service_env(self.values, "web"), stdout=log,
                                               stderr=subprocess.STDOUT, creationflags=flags))
        return wait_for(f"http://127.0.0.1:{PORTS['web']}/api/health")

    def stop(self):
        for process in self.processes:
            process.terminate()
        for process in self.processes:
            try:
                process.wait(timeout=8)
            except subprocess.TimeoutExpired:
                process.kill()


def first_run_dialog(values):
    import tkinter as tk
    from tkinter import messagebox

    root = tk.Tk()
    root.title("Welcome to Gigsy")
    root.resizable(False, False)
    frame = tk.Frame(root, padx=18, pady=14)
    frame.pack()
    row = [0]

    def label(text, bold=False, pad=0):
        tk.Label(frame, text=text, font=("Helvetica", 11, "bold") if bold else None, wraplength=460, justify="left").grid(
            row=row[0], column=0, columnspan=3, sticky="w", pady=(pad, 0))
        row[0] += 1

    def entry(var, secret=False):
        tk.Entry(frame, textvariable=var, show="•" if secret else "", width=46).grid(row=row[0], column=0, columnspan=2, sticky="we")

    tk.Label(frame, text="Welcome to Gigsy City!", font=("Helvetica", 16, "bold")).grid(row=row[0], column=0, columnspan=3, sticky="w")
    row[0] += 1
    label("A grown-up connects at least one AI brain, once. Anything typed here is saved only on this computer. "
          "Kids then pick a brain inside the game.", pad=4)
    v = {k: tk.StringVar(value=values.get(k, d)) for k, d in [
        ("api_key", ""), ("local_url", "http://127.0.0.1:11434/v1"), ("local_model", ""), ("custom_url", ""),
        ("custom_model", ""), ("custom_key", ""), ("email", ""), ("app_password", "")]}
    status = tk.StringVar(value="")

    def tester(fn):
        def run():
            status.set("Testing…")
            root.update()
            ok, message = fn()
            status.set(("✔ " if ok else "✖ ") + message)
        return run

    label("⚡ Speedy Spark and 🦉 Wise Owl: OpenAI API key", bold=True, pad=10)
    entry(v["api_key"], secret=True)
    tk.Button(frame, text="Test", command=tester(lambda: test_key(v["api_key"].get().strip()))).grid(row=row[0], column=2, padx=6)
    row[0] += 1
    label("🏡 Home Buddy: a model on this computer (Ollama, LM Studio…). Address and model name, e.g. llama3.2", bold=True, pad=10)
    entry(v["local_url"])
    row[0] += 1
    entry(v["local_model"])
    tk.Button(frame, text="Test", command=tester(lambda: test_service(v["local_url"].get().strip(), "", v["local_model"].get().strip()))).grid(row=row[0], column=2, padx=6)
    row[0] += 1
    label("🧭 Explorer: any other OpenAI-compatible service. Address, model name and key", bold=True, pad=10)
    for key in ("custom_url", "custom_model"):
        entry(v[key])
        row[0] += 1
    entry(v["custom_key"], secret=True)
    tk.Button(frame, text="Test", command=tester(lambda: test_service(v["custom_url"].get().strip(), v["custom_key"].get().strip(), v["custom_model"].get().strip()))).grid(row=row[0], column=2, padx=6)
    row[0] += 1
    tk.Label(frame, textvariable=status).grid(row=row[0], column=0, columnspan=3, sticky="w")
    row[0] += 1
    label("Optional, for 'Forgot password': Gmail address and app password", bold=True, pad=10)
    entry(v["email"])
    row[0] += 1
    entry(v["app_password"], secret=True)
    row[0] += 1
    result = {}

    def do_save():
        chosen = {k: var.get().strip() for k, var in v.items()}
        if not has_brain(chosen):
            messagebox.showerror("Gigsy", "Please connect at least one AI brain: an OpenAI key, a local model name, or another service.")
            return
        result.update(values, **chosen)
        root.destroy()

    tk.Button(frame, text="Save and start Gigsy", command=do_save).grid(row=row[0], column=0, columnspan=3, pady=(14, 0))
    root.mainloop()
    return result or None


def running_window(arcade):
    import tkinter as tk
    root = tk.Tk()
    root.title("Gigsy is running")
    url = f"http://127.0.0.1:{PORTS['web']}"
    frame = tk.Frame(root, padx=20, pady=16)
    frame.pack()
    tk.Label(frame, text="⚡ Gigsy City is open!", font=("Helvetica", 15, "bold")).pack(anchor="w")
    tk.Label(frame, text=f"Play at {url}\nClose this window to stop the games.", justify="left").pack(anchor="w", pady=6)
    tk.Button(frame, text="Open Gigsy", command=lambda: webbrowser.open(url)).pack(side="left")

    def reset_settings():
        values = load_settings()
        for key in ("api_key", "local_model", "custom_url", "custom_model", "custom_key"):
            values.pop(key, None)
        save_settings(values)
        tk.messagebox.showinfo("Gigsy", "The AI brains were disconnected. Restart Gigsy to connect them again.")
    tk.Button(frame, text="Change AI brains", command=reset_settings).pack(side="left", padx=8)
    root.protocol("WM_DELETE_WINDOW", lambda: (arcade.stop(), root.destroy()))
    root.mainloop()


def main():
    import signal
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt()))
    headless = "--headless" in sys.argv
    values = load_settings()
    if headless:
        values.update(api_key=os.environ.get("GIGSY_API_KEY", values.get("api_key", "")),
                      local_url=os.environ.get("GIGSY_LOCAL_URL", values.get("local_url", "")),
                      local_model=os.environ.get("GIGSY_LOCAL_MODEL", values.get("local_model", "")),
                      practice=os.environ.get("GIGSY_PRACTICE") == "1")
    elif not has_brain(values):
        values = first_run_dialog(values)
        if not values:
            return 1
    values = save_settings(values)
    arcade = Arcade(values)
    try:
        if not arcade.start():
            raise RuntimeError(f"Gigsy did not start. See the logs in {data_dir() / 'logs'}")
        url = f"http://127.0.0.1:{PORTS['web']}"
        if headless:
            print(f"Gigsy running at {url}. Press Ctrl+C to stop.", flush=True)
            while True:
                time.sleep(1)
        webbrowser.open(url)
        running_window(arcade)
    except KeyboardInterrupt:
        pass
    except RuntimeError as error:
        if headless:
            print(error, file=sys.stderr)
        else:
            import tkinter.messagebox
            tkinter.messagebox.showerror("Gigsy", str(error))
        return 1
    finally:
        arcade.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
