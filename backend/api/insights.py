"""Read-only pages: dashboard, map, analytics, search and notifications."""
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Query

import cache
import db
from api.deps import admin, staff
from ml import models
from services import app_settings, monitor
from services.payouts import mask_phone
from utils import clock

router = APIRouter(tags=["insights"], dependencies=[Depends(staff)])
_ZONES = """
SELECT z.pincode, z.area, z.city, z.lat, z.lng, l.score, l.severity, l.weather, l.aqi, l.heat, l.social, l.platform, l.signals_used,
       l.official_alert, l.is_simulated, l.detail, l.created_at, e.id AS event_id, COALESCE(w.workers, 0) AS workers
FROM zones z
LEFT JOIN dci_logs l ON l.id = (SELECT MAX(id) FROM dci_logs WHERE pincode = z.pincode)
LEFT JOIN dci_events e ON e.open_key = z.pincode
LEFT JOIN (SELECT pincode, COUNT(*) AS workers FROM worker_pincodes GROUP BY pincode) w ON w.pincode = z.pincode
"""


def zone_out(r: dict) -> dict:
    return dict(pincode=r["pincode"], area=r["area"], city=r["city"], lat=r["lat"], lng=r["lng"], score=r["score"], severity=r["severity"],
                signals={k: r[k] for k in ("weather", "aqi", "heat", "social", "platform")}, signals_used=r["signals_used"], workers=r["workers"],
                official_alert=bool(r["official_alert"]), simulated=bool(r["is_simulated"]), disrupted=r["event_id"] is not None,
                detail=db.loads(r["detail"]) or {}, checked_at=clock.iso(r["created_at"]))


@router.get("/zones")
async def zones():
    async def load():
        return [zone_out(r) for r in await db.fetch(_ZONES + " ORDER BY l.score DESC, z.city, z.area")]
    return await cache.cached("zones", 20, load)


@router.get("/zones/{pincode}")
async def zone(pincode: str):
    row = await db.one(_ZONES + " WHERE z.pincode = :p", p=pincode)
    if not row:
        raise HTTPException(404, "Area not found")
    history = await db.fetch("SELECT score, is_simulated, created_at FROM dci_logs WHERE pincode = :p AND created_at > :t ORDER BY created_at",
                             p=pincode, t=clock.utcnow() - timedelta(days=7))
    past = await db.fetch("SELECT id, kind, cause, peak_score, started_at, ended_at, excluded_reason, is_simulated FROM dci_events WHERE pincode = :p "
                          "ORDER BY started_at DESC LIMIT 10", p=pincode)
    return dict(zone_out(row), history=[dict(at=clock.iso(h["created_at"]), score=h["score"], simulated=bool(h["is_simulated"])) for h in history],
                events=[event_out(e) for e in past])


def event_out(e: dict) -> dict:
    return dict(e, started_at=clock.iso(e["started_at"]), ended_at=clock.iso(e["ended_at"]), is_simulated=bool(e["is_simulated"]))


@router.get("/events")
async def events(limit: int = Query(20, ge=1, le=100), open_only: bool = False):
    rows = await db.fetch("SELECT e.id, e.pincode, z.area, z.city, e.kind, e.cause, e.peak_score, e.started_at, e.ended_at, e.excluded_reason, e.is_simulated, "
                          "(SELECT COUNT(*) FROM claims c WHERE c.event_id = e.id) AS claims FROM dci_events e JOIN zones z ON z.pincode = e.pincode "
                          "WHERE (:o = FALSE OR e.ended_at IS NULL) ORDER BY e.id DESC LIMIT :l", o=open_only, l=limit)
    return [event_out(r) for r in rows]


@router.get("/dashboard")
async def dashboard():
    async def load():
        now = clock.utcnow()
        today = clock.ist_day_bounds(clock.ist_today(now))[0]
        month = now - timedelta(days=28)
        counts = await db.one(
            "SELECT (SELECT COUNT(DISTINCT p.worker_id) FROM policies p JOIN workers w ON w.id = p.worker_id WHERE p.status = 'active' AND w.status = 'active' "
            "AND :n BETWEEN p.covers_from AND p.covers_until) AS active_workers, "
            "(SELECT COUNT(*) FROM dci_events WHERE ended_at IS NULL) AS open_events, "
            "(SELECT COUNT(*) FROM claims WHERE status = 'review') AS in_review, "
            "(SELECT COUNT(*) FROM appeals WHERE status = 'open') AS open_appeals, "
            "(SELECT COUNT(*) FROM payouts WHERE status = 'on_hold') AS on_hold, "
            "(SELECT COUNT(*) FROM payouts WHERE status IN ('queued','sending','retrying')) AS waiting", n=now)
        money = await db.one("SELECT (SELECT COALESCE(SUM(amount), 0) FROM premium_payments WHERE paid_at > :m) AS premiums, "
                             "(SELECT COALESCE(SUM(amount), 0) FROM payouts WHERE status = 'paid' AND paid_at > :m) AS payouts, "
                             "(SELECT COALESCE(SUM(amount), 0) FROM payouts WHERE status = 'paid' AND paid_at >= :t) AS today, "
                             "(SELECT COUNT(*) FROM payouts WHERE status = 'paid' AND paid_at >= :t) AS today_count, "
                             "(SELECT AVG(TIMESTAMPDIFF(MICROSECOND, created_at, paid_at)) / 1e6 FROM payouts WHERE status = 'paid' AND paid_at > :m) AS seconds",
                             m=month, t=today)
        trend = await db.fetch("SELECT day, premiums, payouts FROM v_daily_money WHERE day > :d ORDER BY day", d=clock.ist_today(now) - timedelta(days=28))
        ratio = round(100 * money["payouts"] / money["premiums"], 1) if money["premiums"] else 0
        alert = await app_settings.get("loss_ratio_alert")
        return dict(**counts, today=dict(payouts=money["today"], count=money["today_count"]),
                    last_28_days=dict(premiums=money["premiums"], payouts=money["payouts"], loss_ratio=ratio, loss_ratio_high=ratio > alert,
                                      loss_ratio_alert=alert, average_seconds=round(money["seconds"], 1) if money["seconds"] is not None else None),
                    trend=[dict(r, day=str(r["day"])) for r in trend])
    return await cache.cached("dashboard", 15, load)


@router.get("/analytics")
async def analytics(weeks: int = Query(8, ge=1, le=26)):
    since = clock.utcnow() - timedelta(weeks=weeks)
    weekly = await db.fetch("SELECT MIN(DATE_SUB(day, INTERVAL WEEKDAY(day) DAY)) AS week, SUM(premiums) AS premiums, SUM(payouts) AS payouts, SUM(payout_count) AS payout_count "
                            "FROM v_daily_money WHERE day >= :d GROUP BY YEARWEEK(day, 3) ORDER BY week", d=clock.ist_today(since))
    causes = await db.fetch("SELECT e.cause, COUNT(DISTINCT e.id) AS events, COUNT(DISTINCT c.id) AS claims, COALESCE(SUM(p.amount), 0) AS paid FROM dci_events e "
                            "LEFT JOIN claims c ON c.event_id = e.id LEFT JOIN payouts p ON p.claim_id = c.id AND p.status = 'paid' WHERE e.started_at > :s "
                            "GROUP BY e.cause ORDER BY paid DESC", s=since)
    cities = await db.fetch("SELECT z.city, COUNT(DISTINCT c.id) AS claims, COALESCE(SUM(p.amount), 0) AS paid FROM claims c JOIN dci_events e ON e.id = c.event_id "
                            "JOIN zones z ON z.pincode = e.pincode LEFT JOIN payouts p ON p.claim_id = c.id AND p.status = 'paid' WHERE c.created_at > :s "
                            "GROUP BY z.city ORDER BY paid DESC", s=since)
    plans = await db.fetch("SELECT pl.name, COUNT(p.id) AS workers FROM plans pl LEFT JOIN policies p ON p.plan_code = pl.code AND p.status = 'active' "
                           "AND :n BETWEEN p.covers_from AND p.covers_until GROUP BY pl.code, pl.name, pl.weekly_price ORDER BY pl.weekly_price", n=clock.utcnow())
    return dict(weeks=[dict(r, week=str(r["week"])) for r in weekly], causes=causes, cities=cities, plans=plans)


@router.get("/fraud")
async def fraud():
    month = clock.utcnow() - timedelta(days=30)
    totals = await db.one("SELECT COUNT(*) AS checked, SUM(status = 'approved') AS approved, SUM(status = 'review') AS review, SUM(status = 'blocked') AS blocked, "
                          "AVG(fraud_score) AS average FROM claims WHERE assessed_at > :m AND status <> 'not_payable'", m=month)
    rules = await db.fetch("SELECT rule, severity, COUNT(*) AS count FROM fraud_flags WHERE created_at > :m GROUP BY rule, severity ORDER BY count DESC", m=month)
    card, average = models.card(), totals["average"]
    expected = card["fraud"]["mean_score"]
    # Handbook case 27: warn when live scores move more than 20% of the scale's review band from training.
    drift = None if average is None or totals["checked"] < 30 else round(abs(average - expected), 3)
    return dict(totals={k: int(totals[k] or 0) for k in ("checked", "approved", "review", "blocked")}, rules=rules,
                model=dict(loaded=models.status(), trained_on=card["data"], scores=card["fraud"], live_average=average and round(average, 3),
                           drift=drift, drift_high=drift is not None and drift > 0.20))


@router.get("/search")
async def search(q: str = Query(min_length=2, max_length=60)):
    like = "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
    workers = await db.fetch("SELECT id, name, phone, area, city FROM v_worker_summary WHERE name LIKE :q OR phone LIKE :q OR pincode LIKE :q ORDER BY name LIMIT 6", q=like)
    zones_ = await db.fetch("SELECT pincode, area, city FROM zones WHERE area LIKE :q OR pincode LIKE :q OR city LIKE :q LIMIT 4", q=like)
    paid = await db.fetch("SELECT p.id, p.amount, p.gateway_ref, w.name FROM payouts p JOIN claims c ON c.id = p.claim_id JOIN workers w ON w.id = c.worker_id "
                          "WHERE p.gateway_ref LIKE :q LIMIT 4", q=like)
    return dict(workers=[dict(w, phone=mask_phone(w["phone"])) for w in workers], zones=zones_, payouts=paid)


@router.get("/notifications")
async def notifications():
    """The latest things an admin may need to know, taken from the records."""
    rows = await db.fetch(
        "(SELECT 'event' AS kind, CONCAT(z.area, ': disruption score ', e.peak_score) AS text, e.last_checked_at AS at, e.is_simulated AS simulated FROM dci_events e "
        " JOIN zones z ON z.pincode = e.pincode ORDER BY e.id DESC LIMIT 5) UNION ALL "
        "(SELECT 'review', CONCAT(w.name, ': claim waiting for review'), c.assessed_at, e.is_simulated FROM claims c JOIN workers w ON w.id = c.worker_id "
        " JOIN dci_events e ON e.id = c.event_id WHERE c.status = 'review' ORDER BY c.assessed_at DESC LIMIT 5) UNION ALL "
        "(SELECT 'appeal', CONCAT(w.name, ': new appeal'), a.created_at, w.is_sample FROM appeals a JOIN workers w ON w.id = a.worker_id WHERE a.status = 'open' "
        " ORDER BY a.id DESC LIMIT 5) UNION ALL "
        "(SELECT 'hold', CONCAT('Payout on hold: ₹', p.amount), p.updated_at, FALSE FROM payouts p WHERE p.status = 'on_hold' ORDER BY p.updated_at DESC LIMIT 5) "
        "ORDER BY at DESC LIMIT 12")
    # A serious problem counts as new once an hour, until it is solved.
    hour = clock.utcnow().replace(minute=0, second=0, microsecond=0)
    wrong = [dict(kind="system", text=p["text"], at=clock.iso(hour), simulated=False) for p in (await cache.cached("monitoring", 5, monitor.overview))["problems"] if p["level"] == "bad"]
    return sorted(wrong + [dict(r, at=clock.iso(r["at"]), simulated=bool(r["simulated"])) for r in rows], key=lambda n: n["at"], reverse=True)


@router.get("/activity", dependencies=[Depends(admin)])
async def activity():
    return [dict(r, created_at=clock.iso(r["created_at"])) for r in await db.fetch("SELECT actor, action, detail, created_at FROM activity_log ORDER BY id DESC LIMIT 50")]
