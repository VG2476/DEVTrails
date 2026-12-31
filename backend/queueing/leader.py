"""Picks one scheduler. The lock expires if its holder dies, so another takes over.

The lock only avoids wasted work. Correct results come from the database's unique keys.
"""
from sqlalchemy import text

import cache
import db

KEY = "lock:scheduler"
LEASE_SECONDS = 30
_RENEW = "if redis.call('get', KEYS[1]) == ARGV[1] then return redis.call('expire', KEYS[1], ARGV[2]) else return 0 end"
_RELEASE = "if redis.call('get', KEYS[1]) == ARGV[1] then return redis.call('del', KEYS[1]) else return 0 end"


class Leader:
    def __init__(self, name: str):
        self.name = name
        self._mysql = None

    async def lead(self) -> bool:
        """Call often. True while this scheduler is in charge."""
        async def work(r):
            if await r.eval(_RENEW, 1, KEY, self.name, LEASE_SECONDS):
                return 1
            return 1 if await r.set(KEY, self.name, nx=True, ex=LEASE_SECONDS) else 0
        answer = await cache.attempt(work)
        if answer is not None:
            await self._drop_mysql()
            return bool(answer)
        return await self._lead_by_mysql()

    async def _lead_by_mysql(self) -> bool:
        if self._mysql is None:
            self._mysql = await db.primary().connect()
        try:
            # Held for as long as this connection lives; asking again while holding it is fine.
            return bool((await self._mysql.execute(text("SELECT GET_LOCK('gk_scheduler', 0)"))).scalar())
        except Exception:
            await self._drop_mysql()
            raise

    async def _drop_mysql(self) -> None:
        if self._mysql is not None:
            held, self._mysql = self._mysql, None
            await held.invalidate()  # closes the connection, which frees the lock
            await held.close()

    async def close(self) -> None:
        await cache.attempt(lambda r: r.eval(_RELEASE, 1, KEY, self.name))
        await self._drop_mysql()
