import re

import httpx
from fastapi import HTTPException
from fastapi.responses import JSONResponse, StreamingResponse

from shared.arcade import setting
from shared.logs import REQUEST_ID, log_event

SERVICES = {
    "mystery": setting("MYSTERY_URL", "http://127.0.0.1:8301"),
    "kitchen": setting("KITCHEN_URL", "http://127.0.0.1:8302"),
    "quiz": setting("QUIZ_URL", "http://127.0.0.1:8303"),
}
INTERNAL_SECRET = setting("INTERNAL_SECRET")
TIMEOUT_SECONDS = float(setting("GATEWAY_TIMEOUT_SECONDS", "60"))

ALLOWED_PATHS = {
    "mystery": [("POST", "games"), ("GET", "games/{id}"), ("POST", "games/{id}/ask"), ("POST", "games/{id}/search"),
                ("POST", "games/{id}/files"), ("POST", "games/{id}/accuse"), ("POST", "games/{id}/confirm")],
    "kitchen": [("POST", "orders"), ("GET", "orders/{id}"), ("GET", "orders/current"), ("POST", "orders/{id}/feedback")],
    "quiz": [("POST", "games"), ("GET", "games/{id}"), ("POST", "games/{id}/answer"), ("POST", "games/{id}/next")],
}
NEW_GAME_PATHS = {("mystery", "games"), ("kitchen", "orders"), ("quiz", "games")}
FREE_OF_MODEL = {"confirm", "answer", "feedback"}

_PATTERNS = {
    game: [(method, re.compile("^" + re.escape(path).replace(re.escape("{id}"), r"[A-Za-z0-9_-]{1,64}") + "$"))
           for method, path in paths]
    for game, paths in ALLOWED_PATHS.items()
}
_clients: dict[int, httpx.AsyncClient] = {}


def client():
    """One pooled client per event loop (uvicorn has one loop; tests create several)."""
    import asyncio
    loop_id = id(asyncio.get_running_loop())
    if loop_id not in _clients:
        _clients.clear()
        _clients[loop_id] = httpx.AsyncClient(timeout=httpx.Timeout(TIMEOUT_SECONDS, connect=3.0))
    return _clients[loop_id]


def allowed(game, path, method="GET"):
    return any(m == method and pattern.match(path) for m, pattern in _PATTERNS.get(game, []))


def uses_model(path, method):
    return method == "POST" and path.rsplit("/", 1)[-1] not in FREE_OF_MODEL


def _headers(player, brain=""):
    return {"x-internal-secret": INTERNAL_SECRET, "x-player-id": str(player.id),
            "x-player-game-id": player.game_id, "x-request-id": REQUEST_ID.get(), "x-model-profile": brain}


async def forward(game, path, method, player, body, brain=""):
    if not allowed(game, path, method):
        raise HTTPException(404, "That page doesn't exist.")
    url = f"{SERVICES[game]}/{path}"
    request = client().build_request(method, url, json=body if method == "POST" else None, headers=_headers(player, brain))
    try:
        upstream = await client().send(request, stream=True)
    except httpx.TimeoutException:
        log_event("warning", "upstream_timeout", game=game)
        raise HTTPException(504, "This building is taking too long. Please try again.")
    except httpx.HTTPError:
        log_event("error", "upstream_down", game=game)
        raise HTTPException(503, "This building is closed right now. Try another one!")
    content_type = upstream.headers.get("content-type", "")
    if "ndjson" in content_type and upstream.status_code == 200:
        async def relay():
            try:
                async for chunk in upstream.aiter_raw():
                    yield chunk
            finally:
                await upstream.aclose()
        return StreamingResponse(relay(), media_type="application/x-ndjson",
                                 headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})
    raw = await upstream.aread()
    await upstream.aclose()
    try:
        data = httpx.Response(upstream.status_code, content=raw, headers={"content-type": "application/json"}).json()
    except ValueError:
        data = {}
    if upstream.status_code >= 400:
        message = data.get("detail") if isinstance(data.get("detail"), str) else None
        error = data.get("error") if isinstance(data.get("error"), dict) else {}
        message = error.get("message") or message or "Something went wrong in this building."
        code = error.get("code") or ("busy" if upstream.status_code == 409 else "game_error")
        headers = {"Retry-After": upstream.headers["retry-after"]} if "retry-after" in upstream.headers else None
        status = upstream.status_code if upstream.status_code in (400, 403, 404, 409, 422, 429, 503, 504) else 502
        return JSONResponse({"error": {"code": code, "message": message}}, status_code=status, headers=headers)
    return JSONResponse(data, status_code=upstream.status_code, headers={"Cache-Control": "no-store"})


async def health(game):
    try:
        response = await client().get(f"{SERVICES[game]}/health", timeout=2.0)
        return response.status_code == 200
    except httpx.HTTPError:
        return False
