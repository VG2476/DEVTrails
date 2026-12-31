"""How the system itself is doing: speed, queues, errors, and what needs attention."""
import asyncio
from datetime import timedelta

import cache
import db
from config.settings import get_settings
from ml import models
from queueing import jobs
from utils import clock

STUCK = timedelta(minutes=5)

# Payouts sent through the queue. The made-up history of the demo has no job, so it isn't counted.
_SPEED = """
WITH sent AS (
  SELECT TIMESTAMPDIFF(MICROSECOND, p.created_at, p.paid_at) / 1e6 AS seconds
  FROM payouts p JOIN outbox o ON o.dedupe_key = CONCAT('pay:', p.id)
  WHERE p.status = 'paid' AND p.paid_at > :day
), ranked AS (SELECT seconds, ROW_NUMBER() OVER (ORDER BY seconds) AS place, COUNT(*) OVER () AS total FROM sent)
SELECT COALESCE(MAX(total), 0) AS count, MAX(IF(place = CEIL(total * 0.5), seconds, NULL)) AS typical,
       MAX(IF(place = CEIL(total * 0.95), seconds, NULL)) AS slow
FROM ranked
"""
_HOURS = """
SELECT TIMESTAMPDIFF(HOUR, p.paid_at, :end) AS ago, COUNT(*) AS count
FROM payouts p JOIN outbox o ON o.dedupe_key = CONCAT('pay:', p.id)
WHERE p.status = 'paid' AND p.paid_at > :day GROUP BY ago
"""
_QUEUES = """
SELECT topic, SUM(status IN ('pending','queued') AND available_at <= :now) AS waiting, SUM(status IN ('pending','queued') AND available_at > :now) AS later,
       SUM(status = 'dead') AS failed, SUM(status = 'done' AND updated_at > :hour) AS done,
       MIN(IF(status IN ('pending','queued') AND available_at <= :now, available_at, NULL)) AS oldest
FROM outbox GROUP BY topic
"""


async def mysql_up() -> bool:
    try:
        async with asyncio.timeout(4), db.tx() as c:
            await db.run(c, "SELECT 1")
        return True
    except (db.DatabaseDown, asyncio.TimeoutError):
        return False


async def _standby_lag() -> dict:
    """How far behind the standby copy is, using the newest heartbeat each side has."""
    try:
        async with asyncio.timeout(4), db.standby().connect() as c:
            copied = (await db.row(c, "SELECT MAX(seen_at) AS t FROM heartbeats"))["t"]
        newest = await db.scalar("SELECT MAX(seen_at) FROM heartbeats")
        return dict(up=True, seconds_behind=round(max(0, (newest - copied).total_seconds()), 1) if newest and copied else 0)
    except Exception:
        return dict(up=False, seconds_behind=None)


async def health() -> dict:
    now = clock.utcnow()
    mysql, redis = await asyncio.gather(mysql_up(), cache.ping())
    queue = {r["status"]: r["n"] for r in await db.fetch("SELECT status, COUNT(*) AS n FROM outbox GROUP BY status")}
    seen = await db.fetch("SELECT name, kind, detail, seen_at FROM heartbeats WHERE seen_at > :t ORDER BY kind, name", t=now - timedelta(seconds=45))
    checked = await db.one("SELECT MAX(last_checked_at) AS latest, SUM(weather_down_since IS NOT NULL) AS down FROM zones")
    lag = await _standby_lag() if db.standby() else None
    return dict(mysql=mysql, redis=redis, models=models.status(), queue=dict(waiting=queue.get("pending", 0) + queue.get("queued", 0), failed=queue.get("dead", 0)),
                processes=[dict(p, seen_at=clock.iso(p["seen_at"])) for p in seen], last_check=clock.iso(checked["latest"]), weather_down=int(checked["down"] or 0),
                standby=lag, live_signals=get_settings().LIVE_SIGNALS, payments=get_settings().PAYMENT_GATEWAY, chat=get_settings().CHAT_CHANNEL)


async def numbers() -> dict:
    now = clock.utcnow()
    end = clock.to_utc(clock.to_ist(now).replace(minute=0, second=0, microsecond=0)) + timedelta(hours=1)  # of this hour in India
    day, hour = end - timedelta(days=1), now - timedelta(hours=1)
    speed, hours, queues, stuck, recent, log = await asyncio.gather(
        db.one(_SPEED, day=day), db.fetch(_HOURS, end=end, day=day), db.fetch(_QUEUES, now=now, hour=hour),
        db.scalar("SELECT COUNT(*) FROM payouts WHERE status IN ('queued','sending') AND updated_at < :t", t=now - STUCK),
        db.scalar("SELECT COALESCE(SUM(times), 0) FROM error_log WHERE last_at > :t", t=hour),
        db.fetch("SELECT source, place, error, SUM(times) AS times, MAX(last_at) AS last_at FROM error_log WHERE last_at > :t "
                 "GROUP BY source, place, error ORDER BY last_at DESC LIMIT 50", t=now - timedelta(days=7)))
    by_hour, by_topic = {int(h["ago"]): h["count"] for h in hours}, {q["topic"]: q for q in queues}

    def queue(topic):
        q = by_topic.get(topic, {})
        return dict(topic=topic, **{k: int(q.get(k) or 0) for k in ("waiting", "later", "failed", "done")},
                    oldest=round(max(0, (now - q["oldest"]).total_seconds()), 1) if q.get("oldest") else 0)
    seconds = {k: None if speed[k] is None else round(float(speed[k]), 1) for k in ("typical", "slow")}
    return dict(payouts=dict(count=int(speed["count"]), **seconds,
                             hours=[dict(at=clock.iso(end - timedelta(hours=ago + 1)), count=by_hour.get(ago, 0)) for ago in range(23, -1, -1)]),
                queues=[queue(t) for t in jobs.TOPICS], stuck=stuck, errors_last_hour=int(recent),
                errors=[dict(e, times=int(e["times"]), last_at=clock.iso(e["last_at"])) for e in log])


def _some(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def problems(f: dict) -> list[dict]:
    """What needs attention, worst first."""
    checked, standby, wait = f["last_check_minutes"], f["standby"], f["oldest_wait"]
    late = f"The oldest waiting job has waited {_some(int(wait // 60), 'minute')}."
    rules = (
        ("bad", f["workers"] == 0, "No worker is running, so claims, payouts and messages are waiting."),
        ("bad", f["schedulers"] == 0, "No scheduler is running, so areas aren't being checked."),
        ("bad", f["live_signals"] and checked is None, "The areas have never been checked."),
        ("bad", f["live_signals"] and (checked or 0) > 15, f"No area has been checked for {int(checked or 0)} minutes."),
        ("bad", wait > 300, late),
        ("bad", f["stuck"], f"{_some(f['stuck'], 'payout')} not sent after 5 minutes."),
        ("bad", f["failed"], f"{_some(f['failed'], 'job')} failed five times and stopped trying. See Failed jobs in Settings."),
        ("warn", 60 < wait <= 300, late),
        ("warn", f["schedulers"] and not f["in_charge"], "No scheduler is in charge yet. This takes a few seconds after one stops."),
        ("warn", not f["redis"], "Redis is off. Everything still works through MySQL, only slower."),
        ("warn", standby and not standby["up"], "The standby database is off, so pages would stop if the main one failed."),
        ("warn", standby and (standby["seconds_behind"] or 0) > 60, "The standby database is more than a minute behind."),
        ("warn", not f["models"], "A model can't be loaded, so fixed rules are used in its place."),
        ("warn", f["weather_down"], f"No weather data for {_some(f['weather_down'], 'area')}."),
        ("warn", f["errors"], f"{_some(f['errors'], 'unexpected error')} in the last hour."))
    return [dict(level=level, text=text) for level, wrong, text in rules if wrong]


async def overview() -> dict:
    h, n = await asyncio.gather(health(), numbers())
    now = clock.utcnow()
    if not h["mysql"]:  # the standby can't say what is happening now
        found = [dict(level="bad", text="The main database is down. Pages come from the standby copy, and nothing can be paid or changed.")]
    else:
        latest = await db.scalar("SELECT MAX(last_checked_at) FROM zones")
        kinds = [p["kind"] for p in h["processes"]]
        found = problems(dict(
            redis=h["redis"], live_signals=h["live_signals"], last_check_minutes=latest and (now - latest).total_seconds() / 60, weather_down=h["weather_down"],
            models=all(h["models"].values()), standby=h["standby"], workers=kinds.count("worker"), schedulers=kinds.count("scheduler"),
            in_charge=any(p["detail"] == "in charge" for p in h["processes"]), oldest_wait=max(q["oldest"] for q in n["queues"]), failed=h["queue"]["failed"],
            stuck=n["stuck"], errors=n["errors_last_hour"]))
    return dict(status=found[0]["level"] if found else "ok", problems=found, checked_at=clock.iso(now), health=h, **n)
