"""Build the Player build: stand-alone programs for the four services, the built Nuxt page, a Node runtime and the launcher.

    python player-build/build.py            build into player-build/dist/Gigsy for this operating system
    python player-build/build.py --only gateway

Run it on Windows to make the Windows installer and on Linux for the Linux one (GitHub Actions does both on a tag).
It needs each service's .venv (scripts/setup.*), Node.js, and network access to install PyInstaller.
"""
import argparse
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DIST = HERE / "dist" / "Gigsy"
WORK = HERE / "build"
WINDOWS = os.name == "nt"
SEP = ";" if WINDOWS else ":"
COLLECT = {
    "gateway": ["argon2", "email_validator", "sqlalchemy"],
    "mystery": ["langgraph", "langchain_core", "langchain_openai", "tiktoken", "openai"],
    "kitchen": ["crewai", "litellm", "tiktoken", "openai", "chromadb", "tokenizers", "lancedb"],
    "quiz": ["google.adk", "google.genai", "litellm", "openai"],
}
DATA = {"mystery": [("data", "data")]}


def venv_python(service):
    base = ROOT / service / ".venv"
    return str(base / ("Scripts/python.exe" if WINDOWS else "bin/python"))


def run(cmd, **kw):
    print("$", " ".join(map(str, cmd)))
    subprocess.run(cmd, check=True, **kw)


def build_service(service):
    py = venv_python(service)
    run([py, "-m", "pip", "install", "-q", "pyinstaller==6.*"])
    args = [py, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir", "--name", f"gigsy-{service}",
            "--distpath", str(DIST / "services"), "--workpath", str(WORK / service), "--specpath", str(WORK),
            "--paths", str(ROOT), "--paths", str(ROOT / service), "--collect-submodules", "shared",
            "--collect-submodules", "harness"]
    if not WINDOWS:
        args.append("--strip")
    for module in COLLECT[service]:
        args += ["--collect-all", module]
    for src, dest in DATA.get(service, []):
        args += ["--add-data", f"{ROOT / service / src}{SEP}{dest}"]
    for module in (ROOT / service).glob("*.py"):
        args += ["--hidden-import", module.stem]
    if service == "quiz":
        args += ["--hidden-import", "quiz_agents", "--hidden-import", "quiz_agents.agent"]
    run(args + [str(HERE / "service_entry.py")], cwd=ROOT / service)


def build_web():
    run(["npm", "ci", "--no-audit", "--no-fund"], cwd=ROOT / "web", shell=WINDOWS)
    run(["npx", "nuxt", "build"], cwd=ROOT / "web", shell=WINDOWS)
    target = DIST / "web" / ".output"
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(ROOT / "web" / ".output", target)
    node = shutil.which("node")
    (DIST / "node").mkdir(parents=True, exist_ok=True)
    shutil.copy2(node, DIST / "node" / Path(node).name)


def build_launcher():
    py = venv_python("gateway")
    run([py, "-m", "pip", "install", "-q", "pyinstaller==6.*"])
    run([py, "-m", "PyInstaller", "--noconfirm", "--clean", "--onefile", "--name", "gigsy", "--distpath", str(DIST),
         "--workpath", str(WORK / "launcher"), "--specpath", str(WORK)]
        + (["--windowed", "--icon", str(HERE / "assets" / "gigsy.ico")] if WINDOWS else [])
        + [str(HERE / "launcher.py")])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", choices=["gateway", "mystery", "kitchen", "quiz", "web", "launcher"])
    args = parser.parse_args()
    DIST.mkdir(parents=True, exist_ok=True)
    parts = [args.only] if args.only else ["gateway", "mystery", "kitchen", "quiz", "web", "launcher"]
    for part in parts:
        if part == "web":
            build_web()
        elif part == "launcher":
            build_launcher()
        else:
            build_service(part)
    shutil.copy2(ROOT / "models.json", DIST / "models.json")
    for leftover in DIST.rglob(".env"):
        leftover.unlink()
    print(f"Built {', '.join(parts)} into {DIST} on {platform.system()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
