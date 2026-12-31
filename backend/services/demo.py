"""Simulated disruptions for demos. They go through the same scoring, claims and
payment code as live ones; only the readings are pretend, and everything is marked simulated.
"""
import uuid
import zlib
from datetime import datetime, time, timedelta

import cache
import db
from queueing import jobs
from services import events
from utils import clock

_CALM = dict(weather=0, aqi=40, heat=0, social=0, platform=0)
KINDS = {
    "storm": ("weather", dict(weather=100, aqi=0, heat=0, social=35, platform=90)),
    "heatwave": ("heat", dict(weather=0, aqi=70, heat=100, social=0, platform=60)),
    "smog": ("aqi", dict(weather=0, aqi=100, heat=0, social=0, platform=50)),
    "curfew": ("social", dict(weather=0, aqi=0, heat=0, social=100, platform=100)),
}


class DemoError(Exception):
    pass


async def start(pincode: str, kind: str, hours: int) -> str:
    """Place the disruption in the past week, at a time that hasn't already had one here."""
    if not await db.one("SELECT 1 AS x FROM zones WHERE pincode = :p", p=pincode):
        raise DemoError("Unknown pincode")
    if await db.scalar("SELECT COUNT(*) FROM dci_events WHERE pincode = :p AND ended_at IS NULL", p=pincode):
        raise DemoError("A disruption is already open in this area")
    now = clock.utcnow()
    # Afternoons first, then mornings and evenings of the same days: five hours apart is enough for another claim.
    for hour, back in ((h, d) for h in (14, 9, 19) for d in range(7)):
        if hour + hours > 24:
            continue
        starts = clock.to_utc(datetime.combine(clock.ist_today(now) - timedelta(days=back), time(hour)))
        ends = starts + timedelta(hours=hours)
        if ends + timedelta(minutes=5) > now:
            continue
        clash = await db.scalar("SELECT COUNT(*) FROM demo_runs WHERE pincode = :p AND starts_at < :e AND ends_at > :s", p=pincode, s=starts, e=ends)
        if not clash:
            break
    else:
        raise DemoError("This area has had every storm it can hold this week. Choose another area or reset the demo.")
    run = str(uuid.uuid4())
    async with db.tx() as c:
        await db.run(c, "INSERT INTO demo_runs (id, pincode, kind, starts_at, ends_at, created_at) VALUES (:i, :p, :k, :s, :e, :n)",
                     i=run, p=pincode, k=kind, s=starts, e=ends, n=now)
        await jobs.enqueue(c, "zones", "demo.open", {"run": run}, key=f"demo:{run}:open")
    return run


async def _run(run_id: str) -> dict:
    return await db.one("SELECT * FROM demo_runs WHERE id = :i", i=run_id)


def _reading(kind: str | None) -> dict:
    if kind is None:
        return dict(scores=_CALM, official_alert=False, weather_ok=True, detail={"simulated": True})
    cause, scores = KINDS[kind]
    return dict(scores=scores, official_alert=True, alert_cause=cause, weather_ok=True, detail={"simulated": True, "official": f"Simulated {kind} alert"})


async def _add_locations(run: dict) -> None:
    """Give sample workers phones that report where they are. A few have none, or a fake-location app, to show those checks."""
    zone = await db.one("SELECT lat, lng FROM zones WHERE pincode = :p", p=run["pincode"])
    workers = await db.fetch("SELECT w.id, w.phone FROM workers w JOIN worker_pincodes wp ON wp.worker_id = w.id "
                             "WHERE wp.pincode = :p AND (w.is_sample OR EXISTS (SELECT 1 FROM telegram_links t WHERE t.phone = w.phone))", p=run["pincode"])
    rows = []
    for w in workers:
        dice = zlib.crc32(w["id"].encode()) % 10 if w["phone"].startswith("+910000000") else 9
        if dice == 0:
            continue
        for m in range(-30, int((run["ends_at"] - run["starts_at"]).total_seconds() // 60), 20):
            rows.append(dict(w=w["id"], a=zone["lat"] + (dice - 5) / 2000, b=zone["lng"] + (m % 7 - 3) / 2000, p=run["pincode"],
                             k=dice == 1, t=run["starts_at"] + timedelta(minutes=m)))
    async with db.tx() as c:
        await db.run_many(c, "INSERT INTO telemetry_pings (worker_id, lat, lng, pincode, is_mocked, created_at) VALUES (:w, :a, :b, :p, :k, :t)", rows)


@jobs.handler("demo.open")
async def open_step(payload: dict) -> None:
    run = await _run(payload["run"])
    if not run or run["steps_done"]:
        return
    await _add_locations(run)
    await events.process_zone(run["pincode"], _reading(run["kind"]), run["starts_at"], simulated=True)
    event = await db.scalar("SELECT id FROM dci_events WHERE pincode = :p AND started_at = :s AND is_simulated ORDER BY id DESC LIMIT 1",
                            p=run["pincode"], s=run["starts_at"])
    if not event:
        raise DemoError("The event did not open")
    async with db.tx() as c:
        await db.run(c, "UPDATE demo_runs SET steps_done = 1, event_id = :e WHERE id = :i", e=event, i=run["id"])
        await jobs.enqueue(c, "zones", "demo.close", {"run": run["id"]}, key=f"demo:{run['id']}:close", delay=timedelta(seconds=6))
    await cache.publish("demo", run=run["id"])


@jobs.handler("demo.close")
async def close_step(payload: dict) -> None:
    run = await _run(payload["run"])
    if not run or run["steps_done"] != 1:
        return
    t = run["starts_at"] + timedelta(minutes=15)
    while t < run["ends_at"]:
        await events.process_zone(run["pincode"], _reading(run["kind"]), t, simulated=True)
        t += timedelta(minutes=15)
    for t in (run["ends_at"], run["ends_at"] + timedelta(minutes=5)):
        await events.process_zone(run["pincode"], _reading(None), t, simulated=True)
    await db.write("UPDATE demo_runs SET steps_done = 2 WHERE id = :i", i=run["id"])
    await cache.publish("demo", run=run["id"])


async def progress(run_id: str) -> dict | None:
    """What has really happened so far, read from the records themselves."""
    run = await _run(run_id)
    if not run:
        return None
    n = await db.one("SELECT COUNT(DISTINCT c.id) AS claims, COUNT(DISTINCT IF(c.status = 'open', NULL, c.id)) AS assessed, "
                     "COUNT(DISTINCT IF(c.status = 'review', c.id, NULL)) AS review, COUNT(DISTINCT IF(c.status = 'blocked', c.id, NULL)) AS blocked, "
                     "COUNT(DISTINCT p.id) AS payouts, COUNT(DISTINCT IF(p.status = 'paid', p.id, NULL)) AS paid_count, "
                     "COUNT(DISTINCT IF(p.status IN ('retrying','on_hold','lapsed'), p.id, NULL)) AS failed, "
                     "COALESCE(SUM(IF(p.status = 'paid', p.amount, 0)), 0) AS paid_amount "
                     "FROM claims c LEFT JOIN payouts p ON p.claim_id = c.id WHERE c.event_id = :e", e=run["event_id"])
    told = await db.scalar("SELECT COUNT(*) FROM messages m WHERE m.dedupe_key IN (SELECT CONCAT('paid:', p.id) FROM payouts p JOIN claims c "
                           "ON c.id = p.claim_id WHERE c.event_id = :e) AND m.status <> 'queued'", e=run["event_id"])
    ended = run["steps_done"] == 2
    assessed = ended and n["assessed"] == n["claims"]
    # A payout that failed is tried again for up to two days, and an area can have nobody covered. Neither may keep the run open.
    paid = assessed and n["paid_count"] + n["failed"] == n["payouts"]
    steps = [("Disruption detected", run["steps_done"] >= 1), ("Claims created", run["steps_done"] >= 1 and n["claims"] > 0 or ended), ("Disruption over", ended),
             ("Fraud checks finished", assessed), ("Payouts sent", paid), ("Workers told", paid and told >= n["paid_count"])]
    return dict(id=run["id"], pincode=run["pincode"], kind=run["kind"], starts_at=clock.iso(run["starts_at"]), ends_at=clock.iso(run["ends_at"]),
                **n, messages=told, steps=[dict(name=a, done=bool(b)) for a, b in steps], finished=all(b for _, b in steps))


async def skip_wait(phone: str, admin: bool = False) -> bool:
    """Demo only: pretend a worker's 24-hour waiting period is over. Admins can also do it for a phone linked to Telegram."""
    n = clock.utcnow()
    return bool(await db.write("UPDATE policies p JOIN workers w ON w.id = p.worker_id SET p.covers_from = :a WHERE w.phone = :p "
                               "AND (w.is_sample OR (:admin AND EXISTS (SELECT 1 FROM telegram_links t WHERE t.phone = w.phone))) "
                               "AND p.status = 'active' AND p.covers_from > :n", a=n - timedelta(days=7), p=phone, n=n, admin=admin))
