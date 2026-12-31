"""Logins. Admins use a password, workers a six-digit code sent in chat."""
import asyncio
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

import db
from config.settings import get_settings
from services import messaging
from services.texts import render
from utils import clock

ACCESS = timedelta(minutes=15)
SESSION = timedelta(days=7)
CODE_SECONDS = 120
CODE_TRIES = 5
_NO_USER = bcrypt.hashpw(b"nobody", bcrypt.gensalt(12))


class AuthError(Exception):
    pass


def _hash(value: str) -> str:
    return hmac.new(get_settings().APP_SECRET.encode(), value.encode(), hashlib.sha256).hexdigest()


def _access_token(sid: str, subject: str, role: str) -> str:
    return jwt.encode({"sub": subject, "role": role, "sid": sid, "exp": datetime.now(timezone.utc) + ACCESS}, get_settings().APP_SECRET, "HS256")


async def _open_session(subject: str, role: str, name: str) -> dict:
    refresh = secrets.token_urlsafe(32)
    sid = _hash(refresh)
    await db.write("INSERT INTO sessions (token_hash, subject_id, subject_role, expires_at) VALUES (:t, :s, :r, :e)",
                   t=sid, s=subject, r=role, e=clock.utcnow() + SESSION)
    return dict(access_token=_access_token(sid, subject, role), refresh_token=refresh, role=role, name=name)


async def _session(sid: str) -> dict | None:
    """Always asks MySQL. Redis could still hold a login that was ended while Redis was off."""
    row = await db.one("SELECT subject_id, subject_role, expires_at FROM sessions WHERE token_hash = :t AND revoked_at IS NULL AND expires_at > :n",
                       t=sid, n=clock.utcnow())
    return row and {"sub": row["subject_id"], "role": row["subject_role"]}


async def admin_login(email: str, password: str) -> dict:
    admin = await db.one("SELECT id, name, role, password_hash FROM admins WHERE email = :e", e=email.lower())
    # Always do the slow check, so response time doesn't reveal which emails exist.
    stored = admin["password_hash"].encode() if admin else _NO_USER
    ok = await asyncio.to_thread(bcrypt.checkpw, password.encode()[:72], stored)
    if not admin or not ok:
        raise AuthError("Wrong email or password")
    return await _open_session(admin["id"], admin["role"], admin["name"])


async def refresh(token: str) -> dict:
    sid = _hash(token)
    held = await _session(sid)
    if not held:
        raise AuthError("Please log in again")
    return dict(access_token=_access_token(sid, held["sub"], held["role"]), role=held["role"])


async def logout(token: str) -> None:
    await db.write("UPDATE sessions SET revoked_at = :n WHERE token_hash = :t", n=clock.utcnow(), t=_hash(token))


async def verify(access_token: str) -> dict:
    try:
        claims = jwt.decode(access_token, get_settings().APP_SECRET, ["HS256"], options={"require": ["exp", "sub", "sid"]})
    except jwt.PyJWTError as e:
        raise AuthError("Please log in again") from e
    held = await _session(claims["sid"])  # so a logout works at once
    if not held or held["sub"] != claims["sub"]:
        raise AuthError("Please log in again")
    return dict(id=held["sub"], role=held["role"])


async def send_code(phone: str) -> None:
    """Does nothing for an unknown phone; the caller can't tell the difference."""
    w = await db.one("SELECT id, language FROM workers WHERE phone = :p", p=phone)
    if not w:
        return
    code = f"{secrets.randbelow(1_000_000):06d}"
    async with db.tx() as c:
        await db.run(c, "INSERT INTO login_codes (phone, code_hash, expires_at) VALUES (:p, :h, :e) "
                        "ON DUPLICATE KEY UPDATE code_hash = :h, tries = 0, expires_at = :e",
                     p=phone, h=_hash(phone + code), e=clock.utcnow() + timedelta(seconds=CODE_SECONDS))
        text, _ = render("login_code", w["language"], code=code)
        await messaging.queue_text(c, phone, text, kind="login_code", worker_id=w["id"])


async def worker_login(phone: str, code: str) -> dict:
    async with db.tx() as c:
        row = await db.row(c, "SELECT * FROM login_codes WHERE phone = :p AND expires_at > :n FOR UPDATE", p=phone, n=clock.utcnow())
        ok = bool(row) and hmac.compare_digest(row["code_hash"], _hash(phone + code))
        if ok or (row and row["tries"] + 1 >= CODE_TRIES):
            await db.run(c, "DELETE FROM login_codes WHERE phone = :p", p=phone)
        elif row:
            await db.run(c, "UPDATE login_codes SET tries = tries + 1 WHERE phone = :p", p=phone)
    if not ok:
        raise AuthError("Wrong or expired code")
    w = await db.one("SELECT id, name FROM workers WHERE phone = :p", p=phone)
    return await _open_session(w["id"], "worker", w["name"])
