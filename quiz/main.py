import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
for path in (str(HERE.parent), str(HERE)):
    if path not in sys.path:
        sys.path.insert(0, path)
os.environ.setdefault("SERVICE_NAME", "quiz")

from fastapi import Depends, FastAPI, Request  # noqa: E402
from fastapi.exceptions import RequestValidationError  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
from starlette.exceptions import HTTPException as StarletteHTTPException  # noqa: E402

import engine  # noqa: E402
import rules  # noqa: E402
from shared.arcade import make_from_gateway, require_model_settings  # noqa: E402
from shared.logs import install_request_middleware, log_event  # noqa: E402

require_model_settings()
app = FastAPI(title="Quiz Showdown", docs_url=None, redoc_url=None, openapi_url=None)
install_request_middleware(app)
from_gateway = make_from_gateway()


def err(code, message, status):
    return JSONResponse({"error": {"code": code, "message": message}}, status_code=status)


@app.exception_handler(engine.MoveError)
async def move_error(_r, exc):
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
    return err("server_error", "Something went wrong in the studio. Please try again.", 500)


async def body_of(request: Request):
    try:
        data = await request.json()
    except ValueError:
        data = {}
    return data if isinstance(data, dict) else {}


@app.get("/health")
def health():
    return {"ok": True, "game": "quiz"}


@app.get("/topics")
def topics():
    return {"topics": rules.TOPICS, "rounds": rules.ROUNDS, "seconds": rules.ANSWER_SECONDS}


@app.post("/games", status_code=201)
async def new_game(request: Request, player: str = Depends(from_gateway)):
    body = await body_of(request)
    game = await engine.create(player, body.get("topic") or "General Knowledge")
    return game.view()


@app.get("/games/{game_id}")
async def get_game(game_id: str, player: str = Depends(from_gateway)):
    game = engine.owned(game_id, player)
    async with game.lock:
        view = game.view()
        await game.flush_report()
        return view


@app.post("/games/{game_id}/answer")
async def answer(game_id: str, request: Request, player: str = Depends(from_gateway)):
    game = engine.owned(game_id, player)
    body = await body_of(request)
    async with game.lock:
        game.answer(body.get("choice"))
        await game.flush_report()
        return game.view()


@app.post("/games/{game_id}/next")
async def next_round(game_id: str, player: str = Depends(from_gateway)):
    game = engine.owned(game_id, player)
    async with game.lock:
        await game.next_round()
        await game.flush_report()
        return game.view()
