"""Creates claims when an event opens and works out what each one pays when it ends."""
import logging
from datetime import datetime, timedelta

import cache
import db
from ml import models
from queueing import jobs
from services import baseline, fraud, messaging, rules, trust
from utils import clock

log = logging.getLogger("gigkavach.claims")
GRACE_HOURS = 12
LOCKOUT_HOURS = 4
REVIEW_HOURS = 48
APPEAL_HOURS = 48


class ClaimError(Exception):
    """A request that can't be carried out; the text is safe to show."""


# A worker is where their phone was last seen in the past two hours, otherwise where they registered.
_CREATE = """
INSERT INTO claims (id, worker_id, event_id, policy_id, claim_date, created_at)
WITH live AS (
  SELECT worker_id, pincode, ROW_NUMBER() OVER (PARTITION BY worker_id ORDER BY created_at DESC, id DESC) AS newest
  FROM telemetry_pings WHERE created_at BETWEEN :now - INTERVAL 2 HOUR AND :now
), cover AS (
  SELECT id, worker_id, ROW_NUMBER() OVER (PARTITION BY worker_id ORDER BY covers_from DESC) AS newest
  FROM policies WHERE status = 'active' AND covers_from <= :now AND covers_until + INTERVAL :grace HOUR > :now
)
SELECT UUID(), w.id, :event, cover.id, :day, :now
FROM workers w
JOIN cover ON cover.worker_id = w.id AND cover.newest = 1
LEFT JOIN live ON live.worker_id = w.id AND live.newest = 1
WHERE w.status = 'active' AND w.shift IN (:s0, :s1, :s2, :s3)
  AND (live.pincode = :pin
       OR (live.pincode IS NULL AND EXISTS (SELECT 1 FROM worker_pincodes wp WHERE wp.worker_id = w.id AND wp.pincode = :pin)))
  AND EXISTS (SELECT 1 FROM policies b WHERE b.worker_id = w.id AND b.status IN ('active','expired')
              AND b.covers_from <= :started AND b.covers_until + INTERVAL :grace HOUR > :started)
  AND NOT EXISTS (SELECT 1 FROM claims o JOIN dci_events oe ON oe.id = o.event_id
                  WHERE o.worker_id = w.id AND o.event_id <> :event AND oe.kind = 'disruption'
                    AND o.created_at > :now - INTERVAL :lockout HOUR AND o.created_at <= :now)
ON DUPLICATE KEY UPDATE claims.worker_id = claims.worker_id
"""


async def create_for_event(c, event: dict, now: datetime) -> int:
    shifts = [s for s in rules.SHIFTS if rules.on_shift(s, now)]
    if not shifts:
        return 0
    shifts = (shifts * 4)[:4]
    day = clock.ist_today(now)
    await db.run(c, _CREATE, now=now, day=day, event=event["id"], pin=event["pincode"], started=event["started_at"],
                 grace=GRACE_HOURS, lockout=LOCKOUT_HOURS, **{f"s{i}": s for i, s in enumerate(shifts)})
    created = (await db.row(c, "SELECT COUNT(*) AS n FROM claims WHERE event_id = :e AND created_at = :n", e=event["id"], n=now))["n"]
    if created and day == clock.ist_today(event["started_at"]):
        await db.run(c, "INSERT INTO outbox (topic, job, payload, dedupe_key, available_at, created_at, updated_at) "
                        "SELECT 'messages', 'claims.alert', JSON_OBJECT('claim_id', id), CONCAT('alert:', id), :r, :r, :r "
                        "FROM claims WHERE event_id = :e AND created_at = :n ON DUPLICATE KEY UPDATE outbox.id = outbox.id",
                     e=event["id"], n=now, r=clock.utcnow())
    return created


async def queue_assessment(c, where: str, **params) -> None:
    await db.run(c, "INSERT INTO outbox (topic, job, payload, dedupe_key, available_at, created_at, updated_at) "
                    "SELECT 'claims', 'claims.assess', JSON_OBJECT('claim_id', id), CONCAT('assess:', id), :r, :r, :r "
                    f"FROM claims WHERE status = 'open' AND {where} ON DUPLICATE KEY UPDATE "
                    "available_at = IF(outbox.status = 'done', :r, outbox.available_at), attempts = IF(outbox.status = 'done', 0, attempts), "
                    "status = IF(outbox.status = 'done', 'pending', outbox.status)", r=clock.utcnow(), **params)


async def sweep_finished_days(now: datetime) -> None:
    """Assess claims from days that are over, even if the storm continues."""
    async with db.tx() as c:
        await queue_assessment(c, "claim_date < :today", today=clock.ist_today(now))


@jobs.handler("claims.alert")
async def alert(payload: dict) -> None:
    row = await db.one("SELECT c.worker_id, e.peak_score, z.area FROM claims c JOIN dci_events e ON e.id = c.event_id "
                       "JOIN zones z ON z.pincode = e.pincode WHERE c.id = :i", i=payload["claim_id"])
    if row:
        async with db.tx() as c:
            await messaging.queue(c, row["worker_id"], "disruption_alert", key=f"alert:{payload['claim_id']}",
                                  dci=row["peak_score"], area=row["area"])


@jobs.handler("claims.assess")
async def assess(payload: dict) -> None:
    status = await db.retrying(lambda: _assess(payload["claim_id"]))
    if status:
        await cache.drop("dashboard")
        await cache.publish("claims", claim_id=payload["claim_id"], status=status)


async def _assess(claim_id: str) -> str | None:
    claim = await db.one("SELECT c.*, e.kind, e.cause, e.pincode, e.peak_score, e.started_at, e.ended_at, p.coverage_pct, w.shift, "
                         "w.upi_id, z.city FROM claims c JOIN dci_events e ON e.id = c.event_id JOIN policies p ON p.id = c.policy_id "
                         "JOIN workers w ON w.id = c.worker_id JOIN zones z ON z.pincode = e.pincode WHERE c.id = :i", i=claim_id)
    now, day = clock.utcnow(), claim and claim["claim_date"]
    if not claim or claim["status"] != "open" or (claim["ended_at"] is None and day >= clock.ist_today(now)):
        return None
    day_start, day_end = clock.ist_day_bounds(day)
    end = min(claim["ended_at"] or day_end, day_end)
    sessions = [(s["started_at"], s["ended_at"]) for s in await db.fetch(
        "SELECT started_at, ended_at FROM work_sessions WHERE worker_id = :w AND started_at < :b AND COALESCE(ended_at, :b) > :a",
        w=claim["worker_id"], a=day_start, b=day_end)]
    outage = claim["kind"] == "outage"
    lost = rules.lost_minutes(claim["shift"], day, claim["started_at"], end, sessions)
    base = await baseline.for_worker(claim["worker_id"], day)
    mult, source = (1.0, "fallback")
    if not outage:
        local = clock.to_ist(max(claim["started_at"], day_start))
        mult, source = models.payout_multiplier(score=claim["peak_score"], hour=local.hour, weekday=local.weekday(),
                                                month=local.month, city=claim["city"], cause=claim["cause"])
    length = rules.shift_length(claim["shift"])
    loss, limit, amount = rules.payout(base, lost, length, mult, claim["coverage_pct"], outage)
    verdict = await fraud.judge(claim, end, amount / base if base else 0)

    async with db.tx() as c:
        # The worker's row is locked so two claims can't both use the same day's allowance.
        await db.run(c, "SELECT id FROM workers WHERE id = :w FOR UPDATE", w=claim["worker_id"])
        fresh = await db.row(c, "SELECT status FROM claims WHERE id = :i FOR UPDATE", i=claim_id)
        if fresh["status"] != "open":
            return None
        amount = min(amount, await _day_left(c, claim, base))
        status = "not_payable" if amount < 1 else verdict["decision"]
        reasons = verdict["reasons"] if amount >= 1 else ["No working time was lost" if lost == 0 else "The daily limit was already reached"]
        payable = 0 if status in ("blocked", "not_payable") else amount
        await db.run(c, "UPDATE claims SET status = :s, lost_minutes = :l, shift_minutes = :len, baseline = :b, multiplier = :m, "
                        "multiplier_source = :src, loss_amount = :loss, limit_amount = :lim, amount = :a, fraud_score = :f, "
                        "fraud_source = :fs, reasons = :r, review_due_at = :due, assessed_at = :n WHERE id = :i",
                     s=status, l=lost, len=length, b=base, m=mult, src=source, loss=loss, lim=limit, a=payable, f=verdict["score"],
                     fs=verdict["source"], r=reasons, n=now, i=claim_id,
                     due=now + timedelta(hours=REVIEW_HOURS) if status == "review" else None)
        await messaging.track(c, claim_id)
        if status == "not_payable":
            return status
        for flag in verdict["flags"]:
            await db.run(c, "INSERT INTO fraud_flags (worker_id, claim_id, rule, severity, detail, created_at) "
                            "VALUES (:w, :c, :r, :s, :d, :n) ON DUPLICATE KEY UPDATE detail = :d",
                         w=claim["worker_id"], c=claim_id, r=flag["rule"], s=flag["severity"], d=flag["detail"], n=now)
        if status == "blocked":
            await trust.adjust(c, claim["worker_id"], "blocked")
            await messaging.queue(c, claim["worker_id"], "claim_blocked", key=f"blocked:{claim_id}", reason=reasons[0])
            return status
        first = amount if status == "approved" else rules.money(amount / 2)
        await add_payout(c, claim_id, "main", first, claim["upi_id"])
        if status == "review":
            if verdict["suspicious"]:
                await trust.adjust(c, claim["worker_id"], "suspicious")
            await messaging.queue(c, claim["worker_id"], "payout_partial", key=f"review:{claim_id}", amount=f"{first:.2f}")
        elif claim["peak_score"] >= 85:
            await trust.adjust(c, claim["worker_id"], "severe_claim")
        return status


async def _day_left(c, claim: dict, base: float) -> float:
    """A day's claims together never pay more than one day's earnings."""
    used = await db.row(c, "SELECT COALESCE(SUM(amount), 0) AS used FROM claims WHERE worker_id = :w AND claim_date = :d AND id <> :i",
                        w=claim["worker_id"], d=claim["claim_date"], i=claim["id"])
    return max(0.0, rules.money(base - used["used"]))


async def add_payout(c, claim_id: str, part: str, amount: float, upi: str) -> None:
    now = clock.utcnow()
    await db.run(c, "INSERT INTO payouts (id, claim_id, part, amount, upi_id, created_at, updated_at) VALUES (UUID(), :c, :p, :a, :u, :n, :n) "
                    "ON DUPLICATE KEY UPDATE payouts.id = payouts.id", c=claim_id, p=part, a=amount, u=upi, n=now)
    pid = (await db.row(c, "SELECT id FROM payouts WHERE claim_id = :c AND part = :p", c=claim_id, p=part))["id"]
    await jobs.enqueue(c, "payouts", "payouts.send", {"payout_id": pid}, key=f"pay:{pid}")


async def _locked(c, claim_id: str) -> dict:
    claim = await db.row(c, "SELECT c.*, w.upi_id FROM claims c JOIN workers w ON w.id = c.worker_id WHERE c.id = :i FOR UPDATE", i=claim_id)
    if not claim:
        raise ClaimError("Claim not found")
    claim["sent"] = (await db.row(c, "SELECT COALESCE(SUM(amount), 0) AS n FROM payouts WHERE claim_id = :i", i=claim_id))["n"]
    return claim


async def decide_review(claim_id: str, approve: bool, actor: str) -> None:
    async with db.tx() as c:
        claim = await _locked(c, claim_id)
        if claim["status"] != "review":
            raise ClaimError("This claim isn't waiting for review")
        if approve:
            await db.run(c, "UPDATE claims SET status = 'approved', review_due_at = NULL WHERE id = :i", i=claim_id)
            rest = rules.money(claim["amount"] - claim["sent"])
            if rest > 0:
                await add_payout(c, claim_id, "balance", rest, claim["upi_id"])
        else:
            await db.run(c, "UPDATE claims SET status = 'blocked', amount = :a, review_due_at = NULL WHERE id = :i", a=claim["sent"], i=claim_id)
            await messaging.queue(c, claim["worker_id"], "claim_blocked", key=f"rejected:{claim_id}",
                                  reason="The remaining half wasn't approved after review")
        await messaging.track(c, claim_id)
        await log_activity(c, actor, "review_approved" if approve else "review_rejected", claim_id)
    await cache.drop("dashboard")
    await cache.publish("claims", claim_id=claim_id)


async def release_due_reviews(now: datetime) -> int:
    """A review nobody finished in 48 hours goes in the worker's favour."""
    due = await db.fetch("SELECT id FROM claims WHERE status = 'review' AND review_due_at <= :n LIMIT 200", n=now)
    for claim in due:
        try:
            await decide_review(claim["id"], True, "system: 48-hour limit")
        except ClaimError:
            pass  # decided a moment ago by an admin
    return len(due)


async def open_appeal(worker_id: str, reason: str) -> int:
    now = clock.utcnow()
    claim = await db.one("SELECT c.id FROM claims c LEFT JOIN appeals a ON a.claim_id = c.id WHERE c.worker_id = :w AND c.status = 'blocked' "
                         "AND a.id IS NULL AND c.assessed_at > :t ORDER BY c.assessed_at DESC LIMIT 1",
                         w=worker_id, t=now - timedelta(hours=APPEAL_HOURS))
    if not claim:
        raise ClaimError("nothing_to_appeal")
    new_id = await db.insert("INSERT INTO appeals (worker_id, claim_id, reason, created_at, due_at) VALUES (:w, :c, :r, :n, :d)",
                             w=worker_id, c=claim["id"], r=reason[:500], n=now, d=now + timedelta(hours=APPEAL_HOURS))
    await cache.publish("claims", claim_id=claim["id"])
    return new_id


async def decide_appeal(appeal_id: int, accept: bool, actor: str) -> None:
    async with db.tx() as c:
        appeal = await db.row(c, "SELECT * FROM appeals WHERE id = :i FOR UPDATE", i=appeal_id)
        if not appeal or appeal["status"] != "open":
            raise ClaimError("This appeal isn't open")
        await db.run(c, "SELECT id FROM workers WHERE id = :w FOR UPDATE", w=appeal["worker_id"])
        claim = await _locked(c, appeal["claim_id"])
        await db.run(c, "UPDATE appeals SET status = :s, decided_at = :n, decided_by = :a WHERE id = :i",
                     s="accepted" if accept else "rejected", n=clock.utcnow(), a=actor, i=appeal_id)
        if accept:
            outage = await db.row(c, "SELECT kind = 'outage' AS o FROM dci_events WHERE id = :e", e=claim["event_id"])
            full = min(claim["loss_amount"], claim["limit_amount"]) / (2 if outage["o"] else 1)
            full = min(rules.money(full), await _day_left(c, claim, claim["baseline"]))
            await db.run(c, "UPDATE claims SET status = 'approved', amount = :a WHERE id = :i", a=max(full, claim["sent"]), i=claim["id"])
            rest = rules.money(full - claim["sent"])
            if rest > 0:
                await add_payout(c, claim["id"], "balance" if claim["sent"] else "main", rest, claim["upi_id"])
            await trust.adjust(c, claim["worker_id"], "appeal_won")
        await messaging.queue(c, claim["worker_id"], "appeal_accepted" if accept else "appeal_rejected", key=f"appeal:{appeal_id}")
        await messaging.track(c, claim["id"])
        await log_activity(c, actor, "appeal_accepted" if accept else "appeal_rejected", claim["id"])
    await cache.drop("dashboard")
    await cache.publish("claims", claim_id=appeal["claim_id"])


async def log_activity(c, actor: str, action: str, detail: str = "") -> None:
    await db.run(c, "INSERT INTO activity_log (actor, action, detail, created_at) VALUES (:a, :b, :d, :n)",
                 a=actor, b=action, d=detail[:500], n=clock.utcnow())
