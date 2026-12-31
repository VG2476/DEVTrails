"""Redis access. Every helper keeps working, more slowly, when Redis is down.

After a failure Redis is skipped for a few seconds, so a dead Redis can't slow each request.
"""
import asyncio
import json
import logging
import random
import time
import uuid

from redis.asyncio import Redis
from redis.exceptions import RedisError

from config.settings import get_settings

log = logging.getLogger("gigkavach.cache")
DOWN = (RedisError, OSError, asyncio.TimeoutError)
_client: Redis | None = None
_skip_until = 0.0


def client() -> Redis:
    global _client
    if _client is None:
        s = get_settings()
        _client = Redis(host=s.REDIS_HOST, port=s.REDIS_PORT_INTERNAL, password=s.REDIS_PASSWORD or None, db=s.REDIS_DB,
                        decode_responses=True, socket_connect_timeout=1, socket_timeout=5, health_check_interval=30)
    return _client


async def close() -> None:
    global _client
    if _client:
        await _client.aclose()
    _client = None


def reset_breaker() -> None:
    global _skip_until
    _skip_until = 0.0


def is_up() -> bool:
    return time.monotonic() >= _skip_until


def mark_down(error: Exception) -> None:
    global _skip_until
    if is_up():
        log.warning("Redis unavailable, using MySQL instead: %s", type(error).__name__)
    _skip_until = time.monotonic() + 3


async def attempt(work, default=None):
    """Run work(redis). Returns default if Redis is down."""
    if not is_up():
        return default
    try:
        return await work(client())
    except DOWN as e:
        mark_down(e)
        return default


async def ping() -> bool:
    return bool(await attempt(lambda r: r.ping(), False))


async def get(key: str):
    raw = await attempt(lambda r: r.get(key))
    return None if raw is None else json.loads(raw)


async def put(key: str, value, ttl: int) -> bool:
    return bool(await attempt(lambda r: r.set(key, json.dumps(value, default=str), ex=ttl), False))


async def drop(*keys: str) -> None:
    await attempt(lambda r: r.delete(*keys))


async def publish(kind: str, **data) -> None:
    """Tell open web pages that something changed."""
    await attempt(lambda r: r.publish("live", json.dumps({"type": kind, **data}, default=str)))


async def cached(key: str, ttl: int, load):
    """Cache-aside. When a key expires, one caller refills it while the rest wait briefly."""
    hit = await get(key)
    if hit is not None:
        return hit
    token = uuid.uuid4().hex
    won = await attempt(lambda r: r.set(f"lock:fill:{key}", token, nx=True, ex=5), True)
    if not won:
        for _ in range(40):
            await asyncio.sleep(0.05)
            if (hit := await get(key)) is not None:
                return hit
    value = await load()
    # Expiry varies by 10% so many keys don't expire in the same second.
    await put(key, value, max(1, round(ttl * random.uniform(0.9, 1.1))))
    await drop(f"lock:fill:{key}")
    return value


async def hit_limit(key: str, limit: int, seconds: int) -> bool:
    """Count a request; True once the caller is over the limit."""
    async def work(r):
        async with r.pipeline() as p:
            p.incr(f"rate:{key}")
            p.expire(f"rate:{key}", seconds, nx=True)
            return (await p.execute())[0]
    return (await attempt(work, 0)) > limit
