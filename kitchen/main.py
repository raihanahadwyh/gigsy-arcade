import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
for path in (str(HERE.parent), str(HERE)):
    if path not in sys.path:
        sys.path.insert(0, path)
os.environ.setdefault("SERVICE_NAME", "kitchen")

from fastapi import Depends, FastAPI, Request  # noqa: E402
from fastapi.exceptions import RequestValidationError  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
from starlette.exceptions import HTTPException as StarletteHTTPException  # noqa: E402

import jobs  # noqa: E402
import rules  # noqa: E402
from shared.arcade import make_from_gateway, require_model_settings  # noqa: E402
from shared.logs import install_request_middleware, log_event  # noqa: E402

require_model_settings()
app = FastAPI(title="Fridge Wars", docs_url=None, redoc_url=None, openapi_url=None)
install_request_middleware(app)
from_gateway = make_from_gateway()


def err(code, message, status):
    return JSONResponse({"error": {"code": code, "message": message}}, status_code=status)


@app.exception_handler(jobs.JobError)
async def job_error(_r, exc):
    return err(exc.code, exc.message, exc.status)


@app.exception_handler(StarletteHTTPException)
async def http_error(_r, exc):
    return err("forbidden" if exc.status_code == 403 else "error", str(exc.detail), exc.status_code)


@app.exception_handler(RequestValidationError)
async def bad_input(_r, _exc):
    return err("invalid_input", "That order wasn't in the right shape.", 422)


@app.exception_handler(Exception)
async def crash(_r, exc):
    log_event("error", "unhandled_error", error=type(exc).__name__)
    return err("server_error", "Something went wrong in the kitchen. Please try again.", 500)


@app.get("/health")
def health():
    return {"ok": True, "game": "kitchen"}


@app.get("/rules")
def public_rules():
    return {"allergens": list(rules.ALLERGENS), "max_ingredients": rules.MAX_INGREDIENTS,
            "pass_score": rules.PASS_SCORE, "max_redos": rules.MAX_ATTEMPTS - 1}


@app.post("/orders", status_code=202)
async def new_order(request: Request, player: str = Depends(from_gateway)):
    try:
        body = await request.json()
    except ValueError:
        body = {}
    if not isinstance(body, dict):
        raise jobs.JobError("That order wasn't in the right shape.")
    return jobs.start(player, body.get("ingredients"), body.get("allergies", []), body.get("servings", 2))


@app.get("/orders/current")
def current(player: str = Depends(from_gateway)):
    job = jobs.running_for(player)
    return jobs.view(job["id"]) if job else {"id": None, "status": "idle"}


@app.post("/orders/{job_id}/feedback")
async def give_feedback(job_id: str, request: Request, player: str = Depends(from_gateway)):
    try:
        body = await request.json()
    except ValueError:
        body = {}
    return jobs.feedback(job_id, player, (body or {}).get("thumbs", "up") if isinstance(body, dict) else None)


@app.get("/orders/{job_id}")
def get_order(job_id: str, player: str = Depends(from_gateway)):
    return jobs.owned(job_id, player)
