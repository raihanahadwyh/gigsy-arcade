import secrets
import time
import uuid
from datetime import timedelta

import jwt
from fastapi import Depends, HTTPException, Request
from sqlalchemy import select, update

import config
from accounts import digest
from db import RefreshToken, RevokedToken, User, aware, get_db, now
from shared.arcade import setting

SIGNED_OUT = "Please sign in again."


def _secret():
    value = setting("JWT_SECRET")
    if len(value.encode()) < 32:
        raise RuntimeError("JWT_SECRET must be at least 32 random bytes.")
    return value


def make_access_token(user):
    issued = int(time.time())
    claims = {
        "sub": str(user.id),
        "iat": issued,
        "exp": issued + config.ACCESS_MINUTES * 60,
        "jti": uuid.uuid4().hex,
        "role": user.role,
        "ver": user.token_version,
    }
    return jwt.encode(claims, _secret(), algorithm=config.JWT_ALGORITHM)


def read_token(token):
    try:
        return jwt.decode(token, _secret(), algorithms=[config.JWT_ALGORITHM],
                          options={"require": ["exp", "iat", "sub", "jti"]})
    except jwt.InvalidTokenError:
        raise HTTPException(401, SIGNED_OUT)


def make_refresh_token(db, user, family=None):
    token = secrets.token_urlsafe(32)
    db.add(RefreshToken(token_hash=digest(token), user_id=user.id, family_id=family or uuid.uuid4().hex,
                        version=user.token_version, expires_at=now() + timedelta(days=config.REFRESH_DAYS)))
    db.commit()
    return token


def revoke_family(db, family_id):
    db.execute(update(RefreshToken).where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
               .values(revoked_at=now()))
    db.commit()


def rotate_refresh_token(db, token):
    row = db.get(RefreshToken, digest(token or ""))
    if not row:
        raise HTTPException(401, SIGNED_OUT)
    if row.revoked_at is not None or aware(row.expires_at) < now():
        raise HTTPException(401, SIGNED_OUT)
    if row.used_at is not None:
        revoke_family(db, row.family_id)
        raise HTTPException(401, SIGNED_OUT)
    user = db.get(User, row.user_id)
    if not user or user.token_version != row.version:
        raise HTTPException(401, SIGNED_OUT)
    row.used_at = now()
    db.commit()
    return user, make_refresh_token(db, user, family=row.family_id)


def revoke_access(db, claims):
    if not claims:
        return
    if not db.get(RevokedToken, claims["jti"]):
        db.add(RevokedToken(jti=claims["jti"], expires_at=now() + timedelta(minutes=config.ACCESS_MINUTES + 1)))
        db.commit()


def revoke_refresh(db, token):
    row = db.get(RefreshToken, digest(token or ""))
    if row:
        revoke_family(db, row.family_id)


def revoke_player(db, user_id):
    user = db.get(User, user_id)
    if user:
        user.token_version += 1
        db.execute(update(RefreshToken).where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
                   .values(revoked_at=now()))
        db.commit()


def purge_expired(db):
    from sqlalchemy import delete
    db.execute(delete(RevokedToken).where(RevokedToken.expires_at < now()))
    db.commit()


def current_claims(request: Request):
    token = request.cookies.get(config.ACCESS_COOKIE)
    if not token:
        raise HTTPException(401, SIGNED_OUT)
    return read_token(token)


def current_player(request: Request, db=Depends(get_db)):
    claims = current_claims(request)
    if db.get(RevokedToken, claims["jti"]):
        raise HTTPException(401, SIGNED_OUT)
    user = db.get(User, int(claims["sub"])) if str(claims["sub"]).isdigit() else None
    if not user or user.token_version != claims.get("ver"):
        raise HTTPException(401, SIGNED_OUT)
    request.state.claims = claims
    return user
