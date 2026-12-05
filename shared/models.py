"""Model profiles ("AI brains"): one place that turns a friendly brain id into a provider, model, address and key.

Every provider is reached through the OpenAI-compatible chat API, so the same code drives OpenAI, local servers
(Ollama, LM Studio, vLLM, llama.cpp) and other services (OpenRouter, Gemini, Anthropic, Groq...). The brain for a
request travels from the gateway to the games in the `x-model-profile` header; keys stay in the server's environment.
"""
import contextvars
import json
import os
from pathlib import Path

from shared.arcade import ROOT, setting

PROFILE = contextvars.ContextVar("model_profile", default="")
_cache = {"path": None, "mtime": None, "data": None}
PUBLIC_FIELDS = ("id", "name", "emoji", "about", "traits")


def _path():
    return Path(setting("GIGSY_MODELS_FILE", str(ROOT / "models.json")))


def load():
    path = _path()
    try:
        mtime = path.stat().st_mtime
    except OSError:
        return {"default": "practice", "profiles": [{"id": "practice", "name": "Practice Pal", "emoji": "🧸",
                                                     "about": "A free practice brain.", "traits": {}, "provider": "fake"}]}
    if _cache["path"] != path or _cache["mtime"] != mtime:
        _cache.update(path=path, mtime=mtime, data=json.loads(path.read_text(encoding="utf-8")))
    return _cache["data"]


def forced_practice():
    return setting("LLM_PROVIDER", "").lower() == "fake"


def _env_or(profile, key):
    env_name = profile.get(f"{key}_env")
    if env_name:
        value = os.environ.get(env_name, "").strip()
        if value:
            return value
    return profile.get(key, "")


def resolve(profile_id):
    """The full settings of one brain, including its key. Server-side only: never send this to the page."""
    profiles = {p["id"]: p for p in load()["profiles"]}
    profile = profiles.get(profile_id) or profiles.get(default_id()) or next(iter(profiles.values()))
    provider = "fake" if forced_practice() else profile.get("provider", "fake")
    key = ""
    if profile.get("api_key_env"):
        key = os.environ.get(profile["api_key_env"], "").strip()
    if not key and provider == "openai":
        key = setting("LLM_API_KEY", "")
    return {
        "id": profile["id"],
        "name": profile.get("name", profile["id"]),
        "provider": provider,
        "model": "fake" if provider == "fake" else _env_or(profile, "model"),
        "base_url": _env_or(profile, "base_url"),
        "api_key": key or ("local" if profile.get("local") else ""),
        "local": bool(profile.get("local")),
        "price_input_per_m": float(_env_or(profile, "price_input_per_m") or 0),
        "price_output_per_m": float(_env_or(profile, "price_output_per_m") or 0),
    }


def configured(profile_id):
    """Ready to use without a network check: practice always; others need a model, and a key or a local server."""
    cfg = resolve(profile_id)
    if cfg["provider"] == "fake":
        return True
    if not cfg["model"]:
        return False
    if cfg["provider"] == "openai":
        return bool(cfg["api_key"])
    return bool(cfg["base_url"]) and bool(cfg["api_key"])


def ids():
    return [p["id"] for p in load()["profiles"]]


def default_id():
    data = load()
    wanted = setting("DEFAULT_MODEL_PROFILE", "") or data.get("default", "")
    profiles = [p["id"] for p in data["profiles"]]
    if forced_practice():
        return "practice" if "practice" in profiles else profiles[0]
    if wanted in profiles and _configured_quick(wanted, data):
        return wanted
    real = [p["id"] for p in data["profiles"] if p.get("provider") != "fake"]
    fake = [p["id"] for p in data["profiles"] if p.get("provider") == "fake"]
    return next((p for p in real + fake if _configured_quick(p, data)), profiles[0])


def _configured_quick(profile_id, data):
    profile = next(p for p in data["profiles"] if p["id"] == profile_id)
    if profile.get("provider") == "fake":
        return True
    if profile.get("provider") == "openai":
        return bool(os.environ.get(profile.get("api_key_env", ""), "").strip() or setting("LLM_API_KEY", ""))
    model = _env_or(profile, "model")
    base = _env_or(profile, "base_url")
    key = os.environ.get(profile.get("api_key_env", ""), "").strip() or ("local" if profile.get("local") else "")
    return bool(model and base and key)


def active():
    return resolve(PROFILE.get() or default_id())


def public_list():
    """What the page may see: friendly names and traits only. No provider, model, address or key."""
    return [{k: p.get(k) for k in PUBLIC_FIELDS} | {"local": bool(p.get("local"))} for p in load()["profiles"]]
