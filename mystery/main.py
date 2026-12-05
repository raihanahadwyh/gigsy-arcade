import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
for path in (str(HERE.parent), str(HERE)):
    if path not in sys.path:
        sys.path.insert(0, path)
os.environ.setdefault("SERVICE_NAME", "mystery")

from fastapi import Depends, FastAPI, Request  # noqa: E402
from fastapi.exceptions import RequestValidationError  # noqa: E402
from fastapi.responses import JSONResponse, StreamingResponse  # noqa: E402
from starlette.concurrency import run_in_threadpool  # noqa: E402
from starlette.exceptions import HTTPException as StarletteHTTPException  # noqa: E402

import games  # noqa: E402
from shared.arcade import make_from_gateway, require_model_settings  # noqa: E402
from shared.logs import install_request_middleware, log_event  # noqa: E402

require_model_settings()
app = FastAPI(title="Midnight Mansion", docs_url=None, redoc_url=None, openapi_url=None)
install_request_middleware(app)
from_gateway = make_from_gateway()


def err(code, message, status):
    return JSONResponse({"error": {"code": code, "message": message}}, status_code=status)


@app.exception_handler(games.GameError)
async def game_error(_r, exc):
    return err(exc.code, exc.message, exc.status)


@app.exception_handler(StarletteHTTPException)
async def http_error(_r, exc):
    return err("forbidden" if exc.status_code == 403 else "error", str(exc.detail), exc.status_code)


@app.exception_handler(RequestValidationError)
async def bad_input(_r, _exc):
    return err("invalid_input", "That move wasn't in the right shape.", 422)


@app.exception_handler(Exception)
async def crash(_r, exc):
    log_event("error", "unhandled_error", error=type(exc).__name__)
    return err("server_error", "Something went wrong in the mansion. Please try again.", 500)


@app.get("/health")
def health():
    return {"ok": True, "game": "mystery"}


@app.post("/games")
def new_game(player: str = Depends(from_gateway)):
    return games.view(games.create(player))


@app.get("/games/{game_id}")
def get_game(game_id: str, player: str = Depends(from_gateway)):
    games.owned(game_id, player)
    return games.view(game_id)


async def body_of(request: Request):
    try:
        data = await request.json()
    except ValueError:
        data = {}
    return data if isinstance(data, dict) else {}


@app.post("/games/{game_id}/ask")
async def ask(game_id: str, request: Request, player: str = Depends(from_gateway)):
    turn = await run_in_threadpool(games.validate_turn, game_id, player, "ask", await body_of(request))

    def events():
        yield games.dumps({"type": "start", "suspect": turn["suspect"]})
        for event in games.stream_turn(game_id, player, turn):
            yield games.dumps(event)
    return StreamingResponse(events(), media_type="application/x-ndjson", headers={"Cache-Control": "no-store"})


@app.post("/games/{game_id}/search")
async def search(game_id: str, request: Request, player: str = Depends(from_gateway)):
    turn = await run_in_threadpool(games.validate_turn, game_id, player, "search", await body_of(request))
    return await run_in_threadpool(games.run_turn, game_id, player, turn)


@app.post("/games/{game_id}/files")
async def files(game_id: str, request: Request, player: str = Depends(from_gateway)):
    turn = await run_in_threadpool(games.validate_turn, game_id, player, "files", await body_of(request))
    return await run_in_threadpool(games.run_turn, game_id, player, turn)


@app.post("/games/{game_id}/accuse")
async def accuse(game_id: str, request: Request, player: str = Depends(from_gateway)):
    turn = await run_in_threadpool(games.validate_turn, game_id, player, "accuse", await body_of(request))
    return await run_in_threadpool(games.run_turn, game_id, player, turn)


@app.post("/games/{game_id}/confirm")
async def confirm(game_id: str, request: Request, player: str = Depends(from_gateway)):
    body = await body_of(request)
    return await run_in_threadpool(games.confirm, game_id, player, body.get("confirmed") is True)
