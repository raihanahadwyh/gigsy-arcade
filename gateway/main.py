import hmac
import json
import sys
from contextlib import asynccontextmanager
from pathlib import Path

HERE = Path(__file__).resolve().parent
for path in (str(HERE.parent), str(HERE)):
    if path not in sys.path:
        sys.path.insert(0, path)

import os  # noqa: E402

os.environ.setdefault("SERVICE_NAME", "gateway")

from fastapi import Depends, FastAPI, HTTPException, Request  # noqa: E402
from fastapi.exceptions import RequestValidationError  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402
from starlette.exceptions import HTTPException as StarletteHTTPException  # noqa: E402

import accounts  # noqa: E402
import brains  # noqa: E402
import config  # noqa: E402
import limits  # noqa: E402
import mailer  # noqa: E402
import passport as passport_mod  # noqa: E402
import proxy  # noqa: E402
import results  # noqa: E402
import security  # noqa: E402
from db import User, create_all, get_db  # noqa: E402
from shared.arcade import is_fake, setting  # noqa: E402
from shared.logs import PLAYER_ID, install_request_middleware, log_event  # noqa: E402

MAX_BODY_BYTES = 16 * 1024
COOKIE_SECURE = setting("COOKIE_SECURE", "auto").lower()


@asynccontextmanager
async def lifespan(_app):
    security._secret()
    setting("INTERNAL_SECRET")
    create_all()
    yield


app = FastAPI(title="Gigsy gateway", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def guard_and_headers(request: Request, call_next):
    length = request.headers.get("content-length")
    if length and length.isdigit() and int(length) > MAX_BODY_BYTES:
        return JSONResponse({"error": {"code": "too_large", "message": "That request is too big."}}, status_code=413)
    response = await call_next(request)
    response.headers.setdefault("Cache-Control", "no-store")
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Frame-Options"] = "DENY"
    if "server" in response.headers:
        del response.headers["server"]
    return response


install_request_middleware(app)


def error_body(code, message):
    return {"error": {"code": code, "message": message}}


STATUS_CODES = {400: "bad_request", 401: "signed_out", 403: "forbidden", 404: "not_found", 405: "not_allowed",
                409: "busy", 413: "too_large", 429: "rate_limited", 501: "coming_soon", 503: "unavailable", 504: "timeout"}


@app.exception_handler(StarletteHTTPException)
async def http_error(_request, exc):
    message = exc.detail if isinstance(exc.detail, str) else "Something went wrong."
    return JSONResponse(error_body(STATUS_CODES.get(exc.status_code, "error"), message), status_code=exc.status_code,
                        headers=getattr(exc, "headers", None))


@app.exception_handler(RequestValidationError)
async def validation_error(_request, _exc):
    log_event("info", "input_rejected", reason="validation")
    return JSONResponse(error_body("invalid_input", "Some fields are missing or in the wrong shape."), status_code=422)


@app.exception_handler(accounts.AccountError)
async def account_error(_request, exc):
    log_event("info", "account_refused", code=exc.code)
    return JSONResponse(error_body(exc.code, exc.message), status_code=exc.status)


@app.exception_handler(Exception)
async def crash(_request, exc):
    log_event("error", "unhandled_error", error=type(exc).__name__)
    return JSONResponse(error_body("server_error", "Something went wrong. Please try again."), status_code=500)


def client_ip(request: Request):
    peer = request.client.host if request.client else "unknown"
    forwarded = request.headers.get("x-forwarded-for", "")
    if peer in config.TRUSTED_PROXY_IPS and forwarded:
        for hop in reversed([p.strip() for p in forwarded.split(",") if p.strip()]):
            if hop not in config.TRUSTED_PROXY_IPS:
                return hop
    return peer


def is_https(request: Request):
    if COOKIE_SECURE == "true":
        return True
    if COOKIE_SECURE == "false":
        return False
    peer = request.client.host if request.client else ""
    if peer in config.TRUSTED_PROXY_IPS and request.headers.get("x-forwarded-proto", "") == "https":
        return True
    return request.url.scheme == "https"


def set_session(response, request, user, db):
    secure = is_https(request)
    access = security.make_access_token(user)
    refresh = security.make_refresh_token(db, user)
    response.set_cookie(config.ACCESS_COOKIE, access, max_age=config.ACCESS_MINUTES * 60, httponly=True,
                        secure=secure, samesite="lax", path="/")
    response.set_cookie(config.REFRESH_COOKIE, refresh, max_age=config.REFRESH_DAYS * 86400, httponly=True,
                        secure=secure, samesite="strict", path="/api/auth")
    return response


def clear_session(response, request):
    secure = is_https(request)
    response.delete_cookie(config.ACCESS_COOKIE, path="/", httponly=True, secure=secure, samesite="lax")
    response.delete_cookie(config.REFRESH_COOKIE, path="/api/auth", httponly=True, secure=secure, samesite="strict")
    return response


def public_user(user, include_email=False):
    data = {"username": user.username, "game_id": user.game_id, "role": user.role}
    if include_email:
        data["email"] = user.email
    return data


def player(request: Request, db=Depends(get_db)):
    user = security.current_player(request, db)
    PLAYER_ID.set(user.game_id)
    return user


class RegisterBody(BaseModel):
    email: str = Field(max_length=320)
    username: str = Field(max_length=64)
    password: str = Field(max_length=1024)
    password_again: str = Field(max_length=1024)


class LoginBody(BaseModel):
    email: str = Field(max_length=320)
    password: str = Field(max_length=1024)


class EmailBody(BaseModel):
    email: str = Field(max_length=320)


class ResetBody(BaseModel):
    token: str = Field(max_length=200)
    password: str = Field(max_length=1024)
    password_again: str | None = Field(default=None, max_length=1024)


class ChangePasswordBody(BaseModel):
    current_password: str = Field(max_length=1024)
    new_password: str = Field(max_length=1024)
    password_again: str = Field(max_length=1024)


class ChangeUsernameBody(BaseModel):
    current_password: str = Field(max_length=1024)
    username: str = Field(max_length=64)


class PasswordBody(BaseModel):
    password: str = Field(max_length=1024)


class UnlockBody(BaseModel):
    profession: str = Field(max_length=30)


class BrainBody(BaseModel):
    profile: str = Field(max_length=30)


class PurchaseBody(BaseModel):
    item: str = Field(max_length=40)
    current_password: str = Field(max_length=1024)


@app.post("/api/auth/register", status_code=201)
def register(body: RegisterBody, request: Request, db=Depends(get_db)):
    limits.take("register", client_ip(request))
    user = accounts.register(db, body.email, body.username, body.password, body.password_again)
    log_event("info", "account_created", player=user.game_id)
    response = JSONResponse({"user": public_user(user)}, status_code=201)
    return set_session(response, request, user, db)


@app.post("/api/auth/login")
def login(body: LoginBody, request: Request, db=Depends(get_db)):
    key = f"{client_ip(request)}|{(body.email or '').strip().lower()}"
    limits.check("login", key, "Too many sign-in tries. Please wait before trying again.")
    try:
        user = accounts.login(db, body.email, body.password)
    except accounts.AccountError:
        limits.add("login", key)
        raise
    log_event("info", "signed_in", player=user.game_id)
    return set_session(JSONResponse({"user": public_user(user)}), request, user, db)


@app.post("/api/auth/logout")
def logout(request: Request, db=Depends(get_db)):
    token = request.cookies.get(config.ACCESS_COOKIE)
    if token:
        try:
            security.revoke_access(db, security.read_token(token))
        except HTTPException:
            pass
    refresh = request.cookies.get(config.REFRESH_COOKIE)
    if refresh:
        security.revoke_refresh(db, refresh)
    return clear_session(JSONResponse({"ok": True}), request)


@app.post("/api/auth/logout-all")
def logout_all(request: Request, user: User = Depends(player), db=Depends(get_db)):
    security.revoke_player(db, user.id)
    return clear_session(JSONResponse({"ok": True}), request)


@app.post("/api/auth/refresh")
def refresh(request: Request, db=Depends(get_db)):
    user, new_refresh = security.rotate_refresh_token(db, request.cookies.get(config.REFRESH_COOKIE, ""))
    secure = is_https(request)
    response = JSONResponse({"user": public_user(user)})
    response.set_cookie(config.ACCESS_COOKIE, security.make_access_token(user), max_age=config.ACCESS_MINUTES * 60,
                        httponly=True, secure=secure, samesite="lax", path="/")
    response.set_cookie(config.REFRESH_COOKIE, new_refresh, max_age=config.REFRESH_DAYS * 86400, httponly=True,
                        secure=secure, samesite="strict", path="/api/auth")
    return response


FORGOT_REPLY = {"message": "If that email has an account, a link is on its way."}


@app.post("/api/auth/forgot")
def forgot(body: EmailBody, request: Request, db=Depends(get_db)):
    limits.take("forgot", f"{client_ip(request)}|{(body.email or '').strip().lower()}")
    accounts.request_reset(db, body.email)
    return FORGOT_REPLY


@app.post("/api/auth/reset")
def reset(body: ResetBody, request: Request, db=Depends(get_db)):
    limits.take("account", f"reset|{client_ip(request)}")
    accounts.reset_password(db, body.token, body.password, body.password_again)
    log_event("info", "password_reset")
    return clear_session(JSONResponse({"message": "Password changed. Please sign in again."}), request)


@app.get("/api/me")
def me(user: User = Depends(player)):
    return {"user": public_user(user, include_email=True)}


@app.post("/api/me/password")
def change_password(body: ChangePasswordBody, request: Request, user: User = Depends(player), db=Depends(get_db)):
    limits.take("account", f"user|{user.id}")
    accounts.change_password(db, user, body.current_password, body.new_password, body.password_again)
    return clear_session(JSONResponse({"message": "Password changed. Please sign in again."}), request)


@app.post("/api/me/username")
def change_username(body: ChangeUsernameBody, user: User = Depends(player), db=Depends(get_db)):
    limits.take("account", f"user|{user.id}")
    accounts.change_username(db, user, body.current_password, body.username)
    results.clear_cache()
    return {"user": public_user(user)}


@app.delete("/api/me")
def delete_me(body: PasswordBody, request: Request, user: User = Depends(player), db=Depends(get_db)):
    limits.take("account", f"user|{user.id}")
    accounts.delete_account(db, user, body.password)
    results.clear_cache()
    log_event("info", "account_deleted")
    return clear_session(JSONResponse({"message": "Your account and results were deleted."}), request)


@app.get("/api/me/passport")
def my_passport(user: User = Depends(player), db=Depends(get_db)):
    return passport_mod.passport(db, user)


@app.post("/api/me/unlocks")
def unlock(body: UnlockBody, user: User = Depends(player), db=Depends(get_db)):
    limits.take("account", f"user|{user.id}")
    profession, status = passport_mod.unlock_free(db, user, body.profession)
    if status == "unknown":
        raise HTTPException(404, "That profession doesn't exist.")
    if status == "already":
        return {"unlocked": body.profession, "message": "Already unlocked."}
    if status == "locked":
        raise HTTPException(403, "Complete your Career Passport first, or ask a parent to unlock it.")
    log_event("info", "profession_unlocked", profession=profession, source="passport")
    return {"unlocked": profession, "message": f"{config.PROFESSIONS[profession]['name']} unlocked! Opening soon."}


@app.post("/api/me/purchases", status_code=202)
def purchase(body: PurchaseBody, user: User = Depends(player), db=Depends(get_db)):
    limits.take("account", f"user|{user.id}")
    accounts.require_password(user, body.current_password)
    return {"status": "coming_soon", "message": "Parent checkout is coming soon. Nothing was charged."}


@app.get("/api/models")
async def list_brains(user: User = Depends(player)):
    return await brains.listing(user)


@app.post("/api/me/model")
async def choose_brain(body: BrainBody, user: User = Depends(player), db=Depends(get_db)):
    limits.take("account", f"brain|{user.id}")
    if not await brains.ready(body.profile):
        raise HTTPException(400, "That AI brain isn't ready yet. Ask a grown-up to set it up, or pick another one.")
    fresh = db.get(User, user.id)
    fresh.model_profile = body.profile
    db.commit()
    log_event("info", "brain_chosen", brain=body.profile)
    return await brains.listing(fresh)


@app.get("/api/leaderboard/{game}")
def leaderboard(game: str, user: User = Depends(player), db=Depends(get_db)):
    if game not in results.GAMES:
        raise HTTPException(404, "That game doesn't exist.")
    limits.take("board", str(user.id))
    return results.board(db, game, user.id)


@app.get("/api/health")
async def health():
    services = {game: await proxy.health(game) for game in proxy.SERVICES}
    return {"ok": True, "services": services, "reset_enabled": mailer.mail_enabled(),
            "model_mode": "practice" if is_fake() else "live"}


@app.api_route("/api/games/{game}/{path:path}", methods=["GET", "POST"])
async def game_route(game: str, path: str, request: Request, user: User = Depends(player)):
    method = request.method
    if game not in proxy.SERVICES or not proxy.allowed(game, path, method):
        raise HTTPException(404, "That page doesn't exist.")
    if method == "GET":
        limits.take("poll", str(user.id))
    else:
        if (game, path) in proxy.NEW_GAME_PATHS:
            limits.take("new_game", str(user.id), "You've started lots of shifts! Take a short break and try again soon.")
        limits.take("action", str(user.id))
        if proxy.uses_model(path, method):
            limits.take_daily_model_action(str(user.id))
    body = None
    if method == "POST":
        raw = await request.body()
        try:
            body = json.loads(raw) if raw else {}
        except ValueError:
            raise HTTPException(400, "That request wasn't readable.")
        if not isinstance(body, dict):
            raise HTTPException(400, "That request wasn't readable.")
    return await proxy.forward(game, path, method, user, body, await brains.choice_for(user))


class ResultBody(BaseModel):
    player_id: str
    game: str
    game_ref: str = Field(max_length=64)
    outcome: str
    points: int
    effort: int


@app.post("/internal/results")
def internal_results(body: ResultBody, request: Request, db=Depends(get_db)):
    secret = request.headers.get("x-internal-secret", "")
    if not hmac.compare_digest(secret, setting("INTERNAL_SECRET")):
        raise HTTPException(403, "Only game services may report results.")
    if not body.player_id.isdigit() or not db.get(User, int(body.player_id)):
        raise HTTPException(404, "Unknown player.")
    try:
        saved = results.record_result(db, int(body.player_id), body.game, body.game_ref, body.outcome, body.points, body.effort)
    except ValueError:
        raise HTTPException(400, "Unknown game or outcome.")
    log_event("info", "result_recorded", game=body.game, outcome=body.outcome, duplicate=not saved)
    return {"recorded": saved}
