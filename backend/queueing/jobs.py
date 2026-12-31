"""Background jobs. MySQL's outbox table is the record of what must be done;
Redis Streams only make delivery fast. A job may be delivered twice, so each one
is locked while it runs and every handler is safe to repeat.
"""
import importlib
import logging
from datetime import timedelta

import cache
import db
from utils import clock, errors

log = logging.getLogger("gigkavach.jobs")
TOPICS = ("zones", "claims", "payouts", "messages")
MAX_ATTEMPTS = 5
LOCK_SECONDS = 60
HANDLERS: dict = {}
_HANDLER_MODULES = ("services.events", "services.claims", "services.payouts", "services.messaging", "services.demo")


def handler(name: str):
    def add(fn):
        HANDLERS[name] = fn
        return fn
    return add


def _find(name: str):
    if name not in HANDLERS:
        for module in _HANDLER_MODULES:
            importlib.import_module(module)
    return HANDLERS[name]


async def enqueue(c, topic: str, job: str, payload: dict, key: str | None = None, delay: timedelta = timedelta()) -> None:
    """Save a job in the caller's transaction. A repeated key is ignored."""
    now = clock.utcnow()
    await db.run(c, "INSERT INTO outbox (topic, job, payload, dedupe_key, available_at, created_at, updated_at) "
                    "VALUES (:t, :j, :p, :k, :a, :n, :n) ON DUPLICATE KEY UPDATE outbox.id = outbox.id",
                 t=topic, j=job, p=payload, k=key, a=now + delay, n=now)


async def process(job_id: int) -> bool:
    """Run one job. Returns False if it is finished or another worker has it."""
    now = clock.utcnow()
    took = await db.write("UPDATE outbox SET attempts = attempts + 1, locked_until = :until, updated_at = :n "
                          "WHERE id = :i AND status IN ('pending','queued') AND (locked_until IS NULL OR locked_until <= :n)",
                          i=job_id, n=now, until=now + timedelta(seconds=LOCK_SECONDS))
    if not took:
        return False
    job = await db.one("SELECT job, topic, payload, attempts FROM outbox WHERE id = :i", i=job_id)
    try:
        await _find(job["job"])(db.loads(job["payload"]))
    except db.DatabaseDown:
        raise  # nothing can be recorded; the lock expires and the job runs again
    except Exception as e:
        log.exception("job %s %s failed (try %s)", job["job"], job_id, job["attempts"])
        await errors.note("job", job["job"], e)
        dead = job["attempts"] >= MAX_ATTEMPTS
        await db.write("UPDATE outbox SET status = :s, locked_until = NULL, last_error = :e, available_at = :a, updated_at = :n "
                       "WHERE id = :i", s="dead" if dead else "pending", e=f"{type(e).__name__}: {e}"[:300], i=job_id,
                       n=clock.utcnow(), a=clock.utcnow() + timedelta(seconds=2 ** job["attempts"]))
        if dead:
            await cache.attempt(lambda r: r.xadd("gk:dead", {"id": job_id, "job": job["job"]}, maxlen=1000))
            await cache.publish("health")
        return True
    await db.write("UPDATE outbox SET status = 'done', locked_until = NULL, updated_at = :n WHERE id = :i", i=job_id, n=clock.utcnow())
    return True


async def run_from_mysql(limit: int = 50) -> int:
    """Used when Redis is down: take waiting jobs straight from MySQL."""
    now = clock.utcnow()
    waiting = await db.fetch("SELECT id FROM outbox WHERE (locked_until IS NULL OR locked_until <= :n) AND ((status = 'pending' AND available_at <= :n) "
                             "OR (status = 'queued' AND updated_at <= :old)) ORDER BY id LIMIT :l",
                             n=now, old=now - timedelta(seconds=30), l=limit)
    return sum([await process(j["id"]) for j in waiting])


async def drain() -> int:
    """Run every job that is ready, including the ones those jobs create."""
    total = 0
    while done := await run_from_mysql(200):
        total += done
    return total


async def requeue_stuck() -> int:
    """Safety sweep for jobs whose Redis copy or worker was lost."""
    now = clock.utcnow()
    return await db.write("UPDATE outbox SET status = 'pending', available_at = :n, updated_at = :n WHERE status = 'queued' "
                          "AND updated_at <= :old AND (locked_until IS NULL OR locked_until <= :n)",
                          n=now, old=now - timedelta(minutes=2))


async def retry_dead(job_id: int) -> bool:
    now = clock.utcnow()
    return bool(await db.write("UPDATE outbox SET status = 'pending', attempts = 0, available_at = :n, updated_at = :n "
                               "WHERE id = :i AND status = 'dead'", i=job_id, n=now))


async def purge_done(days: int = 3) -> int:
    return await db.write("DELETE FROM outbox WHERE status = 'done' AND updated_at < :t LIMIT 10000",
                          t=clock.utcnow() - timedelta(days=days))
