"""MySQL access: a connection pool and four small helpers. All SQL is handwritten.

READ COMMITTED is used because it avoids gap locks; rows that matter for money
are locked explicitly with SELECT ... FOR UPDATE.
"""
import asyncio
import json
import logging
from contextlib import asynccontextmanager
from contextvars import ContextVar
from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.engine import URL
from sqlalchemy.exc import DBAPIError, OperationalError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, create_async_engine

from config.settings import get_settings

log = logging.getLogger("gigkavach.db")
_primary: AsyncEngine | None = None
_standby: AsyncEngine | None = None
# Server gone, refused, or restarting, as opposed to a mistake in a query.
_DOWN_CODES = {1040, 1053, 1290, 2002, 2003, 2006, 2013}
_RETRY_CODES = {1205, 1213}
# Set per request, so a page can say it is showing the standby copy.
used_standby: ContextVar[list | None] = ContextVar("used_standby", default=None)


class DatabaseDown(Exception):
    """The main database can't be reached, so nothing may be changed."""


def make_engine(host: str, database: str | None = None, **options) -> AsyncEngine:
    s = get_settings()
    url = URL.create("mysql+aiomysql", s.MYSQL_USER, s.MYSQL_PASSWORD, host, s.MYSQL_PORT_INTERNAL,
                     s.MYSQL_DATABASE if database is None else database, {"charset": "utf8mb4"})
    return create_async_engine(url, pool_size=s.DB_POOL_SIZE, max_overflow=s.DB_POOL_SIZE, pool_timeout=5,
                               pool_pre_ping=True, pool_recycle=1800, isolation_level="READ COMMITTED",
                               connect_args={"connect_timeout": 3}, **options)


def primary() -> AsyncEngine:
    global _primary
    if _primary is None:
        _primary = make_engine(get_settings().MYSQL_HOST)
    return _primary


def standby() -> AsyncEngine | None:
    global _standby
    if _standby is None and get_settings().MYSQL_REPLICA_HOST:
        _standby = make_engine(get_settings().MYSQL_REPLICA_HOST)
    return _standby


async def dispose() -> None:
    global _primary, _standby
    for engine in (_primary, _standby):
        if engine:
            await engine.dispose()
    _primary = _standby = None


def _code(error: BaseException) -> int | None:
    args = getattr(getattr(error, "orig", None), "args", ())
    return args[0] if args and isinstance(args[0], int) else None


def is_down(error: BaseException) -> bool:
    if isinstance(error, (OSError, asyncio.TimeoutError)):
        return True
    return isinstance(error, DBAPIError) and (error.connection_invalidated or _code(error) in _DOWN_CODES)


@asynccontextmanager
async def tx():
    """One transaction: everything inside is saved together, or not at all."""
    try:
        async with primary().begin() as c:
            yield c
    except (DBAPIError, OSError, asyncio.TimeoutError) as e:
        if is_down(e):
            raise DatabaseDown("main database unavailable") from e
        raise


def _value(v):
    return float(v) if isinstance(v, Decimal) else v


def _params(params: dict) -> dict:
    return {k: json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v for k, v in params.items()}


async def run(c: AsyncConnection, sql: str, /, **params):
    return await c.execute(text(sql), _params(params))


async def run_many(c: AsyncConnection, sql: str, rows: list[dict]) -> None:
    for i in range(0, len(rows), 1000):
        await c.execute(text(sql), [_params(r) for r in rows[i:i + 1000]])


async def rows(c: AsyncConnection, sql: str, /, **params) -> list[dict]:
    result = await run(c, sql, **params)
    return [{k: _value(v) for k, v in r.items()} for r in result.mappings()]


async def row(c: AsyncConnection, sql: str, /, **params) -> dict | None:
    found = await rows(c, sql, **params)
    return found[0] if found else None


async def retrying(work, tries: int = 4):
    """Run work() again if MySQL picked it as the loser of a deadlock."""
    for attempt in range(tries):
        try:
            return await work()
        except OperationalError as e:
            if _code(e) not in _RETRY_CODES or attempt == tries - 1:
                raise
            await asyncio.sleep(0.05 * 2 ** attempt)


async def write(sql: str, /, **params) -> int:
    """Run one statement and return how many rows it changed."""
    async def work():
        async with tx() as c:
            return (await run(c, sql, **params)).rowcount
    return await retrying(work)


async def insert(sql: str, /, **params) -> int:
    """Run one INSERT and return the new numeric id."""
    async with tx() as c:
        return (await run(c, sql, **params)).lastrowid


async def fetch(sql: str, /, **params) -> list[dict]:
    """Read from the main database, or from the standby copy if the main one is down."""
    try:
        async with tx() as c:
            return await rows(c, sql, **params)
    except DatabaseDown:
        if standby() is None:
            raise
        log.warning("main database down, reading from the standby copy")
        try:
            async with standby().connect() as c:
                found = await rows(c, sql, **params)
            if (flag := used_standby.get()) is not None:
                flag[0] = True
            return found
        except (DBAPIError, OSError, asyncio.TimeoutError) as e:
            raise DatabaseDown("both databases unavailable") from e


async def one(sql: str, /, **params) -> dict | None:
    found = await fetch(sql, **params)
    return found[0] if found else None


async def scalar(sql: str, /, **params):
    found = await one(sql, **params)
    return next(iter(found.values())) if found else None


def loads(value):
    """JSON columns arrive as text."""
    return json.loads(value) if isinstance(value, (str, bytes)) else value
