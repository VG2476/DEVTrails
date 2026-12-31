"""Moves jobs from the MySQL outbox to workers through Redis Streams."""
import asyncio

from redis.exceptions import ResponseError

import cache
import db
from queueing import jobs
from utils import clock

GROUP = "workers"
STREAMS = {t: f"gk:{t}" for t in jobs.TOPICS}


async def ensure_groups() -> None:
    async def work(r):
        for stream in STREAMS.values():
            try:
                await r.xgroup_create(stream, GROUP, id="0", mkstream=True)
            except ResponseError as e:
                if "BUSYGROUP" not in str(e):
                    raise
    await cache.attempt(work)


async def relay(limit: int = 200) -> int:
    """Forward saved jobs to Redis. If this dies halfway a job may be sent twice, which is harmless."""
    if not cache.is_up():
        return 0
    async with db.tx() as c:
        ready = await db.rows(c, "SELECT id, topic FROM outbox WHERE status = 'pending' AND available_at <= :n "
                                 "AND (locked_until IS NULL OR locked_until <= :n) "
                                 "ORDER BY id LIMIT :l FOR UPDATE SKIP LOCKED", n=clock.utcnow(), l=limit)
        # A job for a queue that doesn't exist would fail here every time and hold up all the others, so it goes to the failed list.
        lost = [j for j in ready if j["topic"] not in STREAMS]
        if lost:
            await db.run_many(c, "UPDATE outbox SET status = 'dead', last_error = :e, updated_at = :n WHERE id = :i",
                              [dict(i=j["id"], e=f"There is no queue called {j['topic']}", n=clock.utcnow()) for j in lost])
            ready = [j for j in ready if j["topic"] in STREAMS]
        if not ready:
            return 0

        async def send(r):
            async with r.pipeline(transaction=False) as p:
                for job in ready:
                    p.xadd(STREAMS[job["topic"]], {"id": job["id"]}, maxlen=20000, approximate=True)
                return await p.execute()
        if await cache.attempt(send) is None:
            return 0
        await db.run_many(c, "UPDATE outbox SET status = 'queued', updated_at = :n WHERE id = :i",
                          [dict(i=j["id"], n=clock.utcnow()) for j in ready])
    return len(ready)


async def _handle(stream: str, entries: list) -> int:
    async def one(entry_id, fields):
        ran = await jobs.process(int(fields["id"])) if fields else False
        await cache.client().xack(stream, GROUP, entry_id)
        return ran
    return sum(await asyncio.gather(*(one(i, f) for i, f in entries)))


async def consume(name: str, topics=jobs.TOPICS, count: int = 10, block_ms: int | None = None) -> int:
    try:
        batches = await cache.client().xreadgroup(GROUP, name, {STREAMS[t]: ">" for t in topics}, count=count, block=block_ms)
    except ResponseError as e:
        if "NOGROUP" not in str(e):
            raise
        await ensure_groups()  # Redis was wiped
        return 0
    # redis-py returns a list of pairs or, on newer protocols, a mapping.
    pairs = batches.items() if isinstance(batches, dict) else batches or []
    done = 0
    for stream, entries in pairs:
        if entries and isinstance(entries[0], list) and entries[0] and isinstance(entries[0][0], (list, tuple)):
            entries = entries[0]
        done += await _handle(stream, entries)
    return done


async def take_over(name: str, idle_ms: int = 60000) -> int:
    """Finish jobs a crashed worker had taken."""
    done = 0
    for stream in STREAMS.values():
        claimed = await cache.client().xautoclaim(stream, GROUP, name, min_idle_time=idle_ms, count=50)
        done += await _handle(stream, claimed[1])
    return done
