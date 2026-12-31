"""Who is asking, and are they allowed to?"""
import hashlib

from fastapi import Depends, Header, HTTPException, Request

import cache
from config.settings import get_settings
from services import auth, share


async def who(authorization: str = Header(default="")) -> dict:
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(401, "Please log in")
    try:
        return await auth.verify(token)
    except auth.AuthError as e:
        raise HTTPException(401, str(e)) from e


def _allow(*roles):
    async def check(user: dict = Depends(who)) -> dict:
        if user["role"] not in roles:
            raise HTTPException(403, "Your account can't do this")
        return user
    return check


staff = _allow("admin", "demo")  # may look, and use the simulator
admin = _allow("admin")


def own_page(*pages: str):
    """A worker's own record, reached by login or by a private link to that page."""
    async def check(authorization: str = Header(default=""), x_share_token: str = Header(default="")) -> str:
        if x_share_token:
            link = await share.find(x_share_token)
            if not link:
                raise HTTPException(401, "This link has expired. Ask for a new one in chat.")
            if link["page"] not in pages:
                raise HTTPException(403, "This link opens a different page")
            return link["worker_id"]
        user = await who(authorization)
        if user["role"] != "worker":
            raise HTTPException(403, "This page is for workers")
        return user["id"]
    return check


def network(request: Request) -> str:
    """A one-way fingerprint of the caller's address, so no address is stored."""
    host = request.client.host if request.client else "unknown"
    return hashlib.sha256(f"{get_settings().APP_SECRET}{host}".encode()).hexdigest()


def limit(name: str, times: int, seconds: int = 60):
    async def check(request: Request) -> None:
        if await cache.hit_limit(f"{name}:{network(request)[:16]}", times, seconds):
            raise HTTPException(429, "Too many tries. Please wait a minute.", headers={"Retry-After": str(seconds)})
    return Depends(check)
