import hmac
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(os.environ.get("GIGSY_ENV_FILE", ROOT / ".env"))

def setting(name, default=None):
    value = os.environ.get(name, "").strip()
    if value:
        return value
    secret_file = os.environ.get(name + "_FILE", "").strip()
    if secret_file and os.path.exists(secret_file):
        with open(secret_file, encoding="utf-8") as handle:
            value = handle.read().strip()
        if value:
            return value
    if default is None:
        raise RuntimeError(f"{name} is not set. Add it to .env")
    return default


def llm_settings():
    """Settings of the AI brain chosen for this request (see shared/models.py)."""
    from shared import models
    cfg = models.active()
    return {"LLM_PROVIDER": cfg["provider"], "LLM_MODEL": cfg["model"], "LLM_API_KEY": cfg["api_key"],
            "LLM_BASE_URL": cfg["base_url"], "PROFILE": cfg["id"]}


def is_fake():
    return llm_settings()["LLM_PROVIDER"].lower() == "fake"


def require_model_settings():
    from shared import models
    models.load()


def from_gateway_check(internal_secret: str, player_id: str):
    expected = setting("INTERNAL_SECRET")
    if not internal_secret or not hmac.compare_digest(internal_secret, expected) or not player_id:
        return False
    return True


def make_from_gateway():
    from fastapi import Header, HTTPException

    def from_gateway(x_internal_secret: str = Header(default=""), x_player_id: str = Header(default="")):
        if not from_gateway_check(x_internal_secret, x_player_id):
            raise HTTPException(403, "Only the gateway may call this.")
        return x_player_id

    return from_gateway
