"""Private links that open one page for one worker. Only a hash of the link is stored."""
import hashlib
import secrets
from datetime import timedelta

import db
from config.settings import get_settings
from utils import clock


def digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


async def create(worker_id: str, page: str, days: int = 7) -> str:
    token = secrets.token_urlsafe(24)
    now = clock.utcnow()
    await db.write("INSERT INTO share_tokens (token_hash, worker_id, page, expires_at, created_at) VALUES (:t, :w, :p, :e, :n)",
                   t=digest(token), w=worker_id, p=page, e=now + timedelta(days=days), n=now)
    return f"{get_settings().PUBLIC_WEB_URL.rstrip('/')}/link/{token}/{page}"


async def find(token: str) -> dict | None:
    return await db.one("SELECT worker_id, page FROM share_tokens WHERE token_hash = :t AND expires_at > :n AND revoked_at IS NULL",
                        t=digest(token), n=clock.utcnow())
