import hashlib
import re
import secrets
import string
from datetime import timedelta

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from email_validator import EmailNotValidError, validate_email
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

import config
import mailer
from db import ResetToken, User, aware, now

hasher = PasswordHasher()
DUMMY_HASH = hasher.hash(secrets.token_urlsafe(16))
LOGIN_FAILED = "Email or password is wrong."


class AccountError(Exception):
    def __init__(self, message, status=400, code="bad_request"):
        super().__init__(message)
        self.message = message
        self.status = status
        self.code = code


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def clean_email(email):
    try:
        return validate_email((email or "").strip(), check_deliverability=False).normalized.lower()
    except EmailNotValidError:
        raise AccountError("Type a real email address.", code="email_invalid")


def check_username(username):
    username = (username or "").strip()
    if not re.fullmatch(config.USERNAME_PATTERN, username):
        raise AccountError("Usernames are 3 to 20 letters, numbers or underscores.", code="username_invalid")
    lowered = username.lower()
    if lowered in config.RESERVED_NAMES:
        raise AccountError("That username is reserved. Try another.", code="username_reserved")
    if any(part in lowered for part in config.OFFENSIVE_PARTS):
        raise AccountError("Please choose a kinder username.", code="username_offensive")
    return username


def check_password(password, email, username):
    password = password or ""
    if len(password) < config.MIN_PASSWORD:
        raise AccountError(f"Passwords need at least {config.MIN_PASSWORD} characters.", code="password_short")
    if len(password) > config.MAX_PASSWORD:
        raise AccountError(f"Passwords can be at most {config.MAX_PASSWORD} characters.", code="password_long")
    if password.lower() in config.COMMON_PASSWORDS:
        raise AccountError("That password is too common. Try a longer phrase.", code="password_common")
    if email and password.lower() == email.lower():
        raise AccountError("Your password can't be your email.", code="password_is_email")
    if username and password.lower() == username.lower():
        raise AccountError("Your password can't be your username.", code="password_is_username")
    return password


def new_game_id(db):
    alphabet = string.ascii_uppercase + string.digits
    while True:
        candidate = "GG-" + "".join(secrets.choice(alphabet) for _ in range(8))
        if not db.scalar(select(User.id).where(User.game_id == candidate)):
            return candidate


def register(db, email, username, password, again):
    email = clean_email(email)
    username = check_username(username)
    check_password(password, email, username)
    if password != (again or ""):
        raise AccountError("The two passwords don't match.", code="password_mismatch")
    user = User(email=email, username=username, game_id=new_game_id(db), password_hash=hasher.hash(password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise AccountError("That email or username is taken.", 409, code="taken")
    db.refresh(user)
    return user


def find_by_email(db, email):
    return db.scalar(select(User).where(func.lower(User.email) == (email or "").strip().lower()))


def verify(user, password):
    try:
        hasher.verify(user.password_hash if user else DUMMY_HASH, password or "")
        return user is not None
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def login(db, email, password):
    user = find_by_email(db, email)
    if not verify(user, password):
        raise AccountError(LOGIN_FAILED, 401, code="login_failed")
    if hasher.check_needs_rehash(user.password_hash):
        user.password_hash = hasher.hash(password)
        db.commit()
    return user


def request_reset(db, email):
    try:
        email = clean_email(email)
    except AccountError:
        return
    user = find_by_email(db, email)
    if not user:
        return
    token = secrets.token_urlsafe(32)
    db.add(ResetToken(token_hash=digest(token), user_id=user.id, expires_at=now() + timedelta(minutes=config.RESET_MINUTES)))
    db.commit()
    try:
        mailer.send_reset(user.email, token)
    except OSError:
        pass
    return token


def reset_password(db, token, new_password, again=None):
    from security import revoke_player
    row = db.get(ResetToken, digest(token or ""))
    if not row or row.used_at is not None or aware(row.expires_at) < now():
        raise AccountError("This reset link is not valid any more. Ask for a new one.", code="reset_invalid")
    user = db.get(User, row.user_id)
    check_password(new_password, user.email, user.username)
    if again is not None and new_password != again:
        raise AccountError("The two passwords don't match.", code="password_mismatch")
    user.password_hash = hasher.hash(new_password)
    row.used_at = now()
    db.commit()
    revoke_player(db, user.id)
    return user


def require_password(user, password):
    if not verify(user, password):
        raise AccountError("Your current password is wrong.", 403, code="password_wrong")


def change_password(db, user, current, new_password, again):
    from security import revoke_player
    require_password(user, current)
    check_password(new_password, user.email, user.username)
    if new_password != again:
        raise AccountError("The two passwords don't match.", code="password_mismatch")
    user.password_hash = hasher.hash(new_password)
    db.commit()
    revoke_player(db, user.id)


def change_username(db, user, current, username):
    require_password(user, current)
    user.username = check_username(username)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise AccountError("That email or username is taken.", 409, code="taken")


def delete_account(db, user, password):
    require_password(user, password)
    db.delete(user)
    db.commit()
