import contextvars
import json
import logging
import logging.handlers
import os
import sys
import time
import uuid
from datetime import datetime, timezone

SERVICE_NAME = os.environ.get("SERVICE_NAME", "gigsy")
NEVER_LOG = {"password", "password_again", "new_password", "current_password", "token", "access_token",
             "refresh_token", "api_key", "secret", "authorization", "cookie", "solution", "answer_key",
             "correct", "killer", "weapon_secret", "email", "prompt"}
MAX_FIELD_LENGTH = 300
REQUEST_ID = contextvars.ContextVar("request_id", default="")
PLAYER_ID = contextvars.ContextVar("player_id", default="")

_logger = logging.getLogger("gigsy")
if not _logger.handlers:
    _logger.setLevel(os.environ.get("LOG_LEVEL", "INFO").upper())
    _logger.addHandler(logging.StreamHandler(sys.stdout))
    log_file = os.environ.get("LOG_FILE", "").strip()
    if log_file:
        os.makedirs(os.path.dirname(log_file) or ".", exist_ok=True)
        _logger.addHandler(logging.handlers.TimedRotatingFileHandler(log_file, when="midnight", backupCount=7))
    _logger.propagate = False


def new_request_id():
    return "req_" + uuid.uuid4().hex[:12]


def clean_fields(fields):
    cleaned = {}
    for key, value in fields.items():
        if key.lower() in NEVER_LOG or any(word in key.lower() for word in ("password", "token", "secret", "cookie")):
            cleaned[key] = "[removed]"
            continue
        if isinstance(value, str) and len(value) > MAX_FIELD_LENGTH:
            value = value[:MAX_FIELD_LENGTH] + "…"
        cleaned[key] = value
    return cleaned


def log_event(level, event, request_id=None, **fields):
    line = {
        "time": datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        "service": os.environ.get("SERVICE_NAME", SERVICE_NAME),
        "level": level.upper(),
        "event": event,
        "request_id": request_id or REQUEST_ID.get(),
    }
    if PLAYER_ID.get() and "player" not in fields:
        line["player"] = PLAYER_ID.get()
    try:
        from shared.models import PROFILE
        if PROFILE.get() and "brain" not in fields:
            line["brain"] = PROFILE.get()
    except ImportError:
        pass
    line.update(clean_fields(fields))
    _logger.log(getattr(logging, level.upper(), logging.INFO), json.dumps(line, default=str))
    return line


def timed_model_call(game, step, call):
    from shared.recorder import record
    started = time.time()
    try:
        result = call()
    except Exception as error:
        record(game, step, started, 0, 0, os.environ.get("LLM_MODEL", "fake"), outcome="error")
        log_event("error", "model_call", game=game, step=step, outcome="error", error=type(error).__name__)
        raise
    return result


def install_request_middleware(app):
    from starlette.middleware.base import BaseHTTPMiddleware

    class RequestContext(BaseHTTPMiddleware):
        async def dispatch(self, request, call_next):
            rid = request.headers.get("x-request-id") or new_request_id()
            REQUEST_ID.set(rid[:40])
            PLAYER_ID.set(request.headers.get("x-player-game-id", "")[:20])
            from shared.recorder import RUN_LABEL
            RUN_LABEL.set(request.headers.get("x-run-label", "")[:20])
            from shared import models
            wanted = request.headers.get("x-model-profile", "")[:30]
            models.PROFILE.set(wanted if wanted in models.ids() else "")
            started = time.time()
            response = await call_next(request)
            response.headers["x-request-id"] = REQUEST_ID.get()
            log_event("info", "request", method=request.method, path=request.url.path,
                      status=response.status_code, latency_ms=int((time.time() - started) * 1000))
            return response

    app.add_middleware(RequestContext)
