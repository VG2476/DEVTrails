"""Weekly cover: prices, purchase, renewal, reminders and expiry."""
import uuid
from datetime import datetime, timedelta

import cache
import db
from ml import models
from queueing import jobs  # noqa: F401  (keeps job registration in one import path)
from services import messaging, rules, trust
from utils import clock

WAIT = timedelta(hours=24)
WEEK = timedelta(days=7)
GRACE = timedelta(hours=12)


class PolicyError(Exception):
    pass


async def quotes(worker_id: str) -> list[dict]:
    """This week's price for each plan, after the trust discount."""
    w = await db.one("SELECT v.gig_score, v.shift, v.pincode FROM v_worker_summary v WHERE v.id = :w", w=worker_id)
    risk = await db.one("SELECT AVG(score) AS average, MAX(IF(created_at > :week, score, 0)) AS peak FROM dci_logs "
                        "WHERE pincode = :p AND created_at > :month", p=w["pincode"], week=clock.utcnow() - WEEK,
                        month=clock.utcnow() - timedelta(days=30))
    discount = models.premium_discount(gig_score=w["gig_score"], avg_dci=risk["average"] or 0, max_dci=risk["peak"] or 0, shift=w["shift"])
    return [dict(plan=p["code"], name=p["name"], coverage_pct=p["coverage_pct"], base_price=p["weekly_price"],
                 discount_pct=round(discount * 100), price=rules.money(round(p["weekly_price"] * (1 - discount))))
            for p in await db.fetch("SELECT * FROM plans ORDER BY weekly_price")]


async def buy(worker_id: str, plan: str, list_price: bool = False) -> dict:
    """Take payment for one week. New cover starts after 24 hours; a renewal follows on with no gap.

    Sign-up shows the list price, because discounts need a history, so it is charged as shown."""
    quote = next((q for q in await quotes(worker_id) if q["plan"] == plan), None)
    if quote and list_price:
        quote["price"] = quote["base_price"]
    if not quote:
        raise PolicyError("Unknown plan")
    now = clock.utcnow()
    async with db.tx() as c:
        await db.run(c, "SELECT id FROM workers WHERE id = :w FOR UPDATE", w=worker_id)
        current = await db.rows(c, "SELECT id, covers_until FROM policies WHERE worker_id = :w AND status = 'active' AND covers_until > :n "
                                   "ORDER BY covers_until DESC", w=worker_id, n=now - GRACE)
        if len([p for p in current if p["covers_until"] > now]) >= 2:
            raise PolicyError("Next week is already paid for")
        start = current[0]["covers_until"] if current else now + WAIT
        policy = dict(id=str(uuid.uuid4()), plan_code=plan, covers_from=start, covers_until=start + WEEK, premium=quote["price"],
                      coverage_pct=quote["coverage_pct"], renewed=bool(current))
        await db.run(c, "INSERT INTO policies (id, worker_id, plan_code, week_start, coverage_pct, premium, status, covers_from, "
                        "covers_until, created_at) VALUES (:id, :w, :plan, :ws, :pct, :a, 'active', :f, :u, :n)", id=policy["id"], w=worker_id,
                     plan=plan, ws=clock.ist_today(start), pct=quote["coverage_pct"], a=quote["price"], f=start, u=start + WEEK, n=now)
        await db.run(c, "INSERT INTO premium_payments VALUES (UUID(), :p, :a, :r, :n)", p=policy["id"], a=quote["price"],
                     r=f"PREM-{policy['id'][:18]}", n=now)
        if current:
            await trust.adjust(c, worker_id, "renewal")
    await cache.drop("dashboard")
    await cache.publish("policies", worker_id=worker_id)
    return policy


async def run_reminders(now: datetime) -> None:
    """One reminder a day before cover ends, one when it ends, then 12 hours of grace."""
    async with db.tx() as c:
        ending = await db.rows(c, "SELECT p.id, p.worker_id, p.reminders_sent, p.covers_until, EXISTS (SELECT 1 FROM policies n WHERE "
                                  "n.worker_id = p.worker_id AND n.covers_from >= p.covers_until AND n.status = 'active') AS renewed "
                                  "FROM policies p WHERE p.status = 'active' AND p.covers_until < :soon LIMIT 2000 FOR UPDATE SKIP LOCKED",
                               soon=now + WAIT)
        for p in ending:
            if p["covers_until"] + (timedelta() if p["renewed"] else GRACE) <= now:
                await db.run(c, "UPDATE policies SET status = 'expired' WHERE id = :i", i=p["id"])
                continue
            due = 2 if p["covers_until"] <= now else 1
            if not p["renewed"] and p["reminders_sent"] < due:
                await db.run(c, "UPDATE policies SET reminders_sent = :d WHERE id = :i", d=due, i=p["id"])
                await messaging.queue(c, p["worker_id"], "renewal_reminder", key=f"renew:{p['id']}:{due}",
                                      until=clock.to_ist(p["covers_until"]).strftime("%d %b, %I:%M %p"))
