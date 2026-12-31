"""Sends money once. The payout is saved before anything is sent, and an unclear
answer is looked up rather than sent again.
"""
import logging
from datetime import datetime, timedelta

import cache
import db
from payments.base import Result, get_gateway
from queueing import jobs
from services import messaging
from utils import clock

log = logging.getLogger("gigkavach.payouts")
MAX_TRIES = 3
RETRY_AFTER = timedelta(minutes=40)
LOOKUP_AFTER = timedelta(minutes=1)
HOLD = timedelta(hours=48)


@jobs.handler("payouts.send")
async def send_job(payload: dict) -> None:
    await send(payload["payout_id"])


async def send(payout_id: str) -> str | None:
    gateway = get_gateway()
    async with db.tx() as c:
        p = await db.row(c, "SELECT * FROM payouts WHERE id = :i FOR UPDATE", i=payout_id)
        if not p or p["status"] not in ("queued", "retrying", "sending"):
            return p and p["status"]
        now = clock.utcnow()
        if p["next_attempt_at"] and p["next_attempt_at"] > now:
            return p["status"]
        unclear = p["status"] == "sending"  # an earlier try never got its answer saved
        failed = (await db.row(c, "SELECT COUNT(*) AS n FROM payout_attempts WHERE payout_id = :i AND outcome = 'failed'", i=payout_id))["n"]
        await db.run(c, "UPDATE payouts SET status = 'sending', attempts = attempts + :one, gateway = :g, next_attempt_at = :next, "
                        "updated_at = :n WHERE id = :i", one=0 if unclear else 1, g=gateway.name, next=now + LOOKUP_AFTER, n=now, i=payout_id)
        # Look again later in case this process dies before the answer is saved.
        await jobs.enqueue(c, "payouts", "payouts.send", {"payout_id": payout_id}, delay=LOOKUP_AFTER,
                           key=f"look:{payout_id}:{int(now.timestamp())}")
        if not unclear:
            p["attempts"] += 1
    # A new key is used only after a definite failure, so a payment can't be made twice.
    key = f"{payout_id}-{failed}"
    result = await gateway.lookup(key) if unclear else None
    if result is None or result.outcome == "not_found":
        result = await gateway.send(key, p["upi_id"], p["amount"])
    status = await _record(p, result)
    await cache.drop("dashboard")
    await cache.publish("payouts", payout_id=payout_id, status=status)
    return status


async def _record(p: dict, r: Result) -> str:
    async with db.tx() as c:
        current = await db.row(c, "SELECT status FROM payouts WHERE id = :i FOR UPDATE", i=p["id"])
        if current["status"] != "sending":
            return current["status"]
        now = clock.utcnow()
        await db.run(c, "INSERT INTO payout_attempts (payout_id, attempt_no, outcome, detail, created_at) VALUES (:i, :a, :o, :d, :n)",
                     i=p["id"], a=p["attempts"], o=r.outcome, d=r.detail[:200], n=now)
        worker = (await db.row(c, "SELECT worker_id FROM claims WHERE id = :i", i=p["claim_id"]))["worker_id"]
        if r.outcome == "unknown":
            await db.run(c, "UPDATE payouts SET last_error = :e, updated_at = :n WHERE id = :i", e=r.detail[:200], n=now, i=p["id"])
            return "sending"
        await messaging.track(c, p["claim_id"])
        if r.outcome == "paid":
            await db.run(c, "UPDATE payouts SET status = 'paid', gateway_ref = :r, paid_at = :n, updated_at = :n, last_error = NULL, "
                            "next_attempt_at = NULL WHERE id = :i", r=r.reference, n=now, i=p["id"])
            await messaging.queue(c, worker, "payout_sent", key=f"paid:{p['id']}", amount=f"{p['amount']:.2f}", upi=mask_upi(p["upi_id"]), ref=r.reference)
            return "paid"
        if p["attempts"] < MAX_TRIES:
            await db.run(c, "UPDATE payouts SET status = 'retrying', last_error = :e, next_attempt_at = :t, updated_at = :n WHERE id = :i",
                         e=r.detail[:200], t=now + RETRY_AFTER, n=now, i=p["id"])
            await jobs.enqueue(c, "payouts", "payouts.send", {"payout_id": p["id"]}, delay=RETRY_AFTER,
                               key=f"retry:{p['id']}:{int(now.timestamp())}")
            return "retrying"
        await db.run(c, "UPDATE payouts SET status = 'on_hold', last_error = :e, hold_until = :h, next_attempt_at = NULL, updated_at = :n "
                        "WHERE id = :i", e=r.detail[:200], h=now + HOLD, n=now, i=p["id"])
        await messaging.queue(c, worker, "upi_failed", key=f"hold:{p['id']}:{int(now.timestamp())}", amount=f"{p['amount']:.2f}", upi=mask_upi(p["upi_id"]))
        return "on_hold"


async def new_upi(worker_id: str, upi: str) -> int:
    """Save a corrected UPI ID and send anything that was waiting for it."""
    async with db.tx() as c:
        await db.run(c, "UPDATE workers SET upi_id = :u WHERE id = :w", u=upi, w=worker_id)
        waiting = await db.rows(c, "SELECT p.id FROM payouts p JOIN claims c ON c.id = p.claim_id WHERE c.worker_id = :w "
                                   "AND p.status IN ('on_hold','retrying') FOR UPDATE", w=worker_id)
        for p in waiting:
            await _requeue(c, p["id"], upi)
    return len(waiting)


async def _requeue(c, payout_id: str, upi: str | None = None) -> None:
    now = clock.utcnow()
    await db.run(c, "UPDATE payouts SET status = 'queued', attempts = 0, upi_id = COALESCE(:u, upi_id), next_attempt_at = NULL, "
                    "hold_until = NULL, updated_at = :n WHERE id = :i", u=upi, n=now, i=payout_id)
    await jobs.enqueue(c, "payouts", "payouts.send", {"payout_id": payout_id}, key=f"again:{payout_id}:{int(now.timestamp() * 1000)}")


async def retry_now(payout_id: str) -> bool:
    async with db.tx() as c:
        p = await db.row(c, "SELECT status FROM payouts WHERE id = :i FOR UPDATE", i=payout_id)
        if not p or p["status"] not in ("on_hold", "retrying", "lapsed"):
            return False
        await _requeue(c, payout_id)
    return True


async def lapse_expired(now: datetime) -> int:
    return await db.write("UPDATE payouts SET status = 'lapsed', updated_at = :n WHERE status = 'on_hold' AND hold_until <= :n", n=now)


async def requeue_stuck(now: datetime) -> int:
    """Safety sweep: any payout waiting over ten minutes gets a fresh job."""
    stuck = await db.fetch("SELECT id FROM payouts WHERE status IN ('queued','sending','retrying') AND updated_at < :t "
                           "AND (next_attempt_at IS NULL OR next_attempt_at < :t) LIMIT 500", t=now - timedelta(minutes=10))
    async with db.tx() as c:
        for p in stuck:
            await jobs.enqueue(c, "payouts", "payouts.send", {"payout_id": p["id"]}, key=f"sweep:{p['id']}:{int(now.timestamp()) // 600}")
    return len(stuck)


def mask_upi(upi: str) -> str:
    name, _, bank = upi.partition("@")
    return f"{name[:2]}{'*' * max(2, len(name) - 2)}@{bank}"


def mask_phone(phone: str) -> str:
    return f"{phone[:3]}******{phone[-4:]}"
