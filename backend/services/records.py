"""One worker's own information, for their page and for admins."""
from datetime import timedelta

import db
from services import baseline
from services.chat.commands import current_policy, current_score
from utils import clock


async def profile(worker_id: str) -> dict | None:
    w = await db.one("SELECT * FROM v_worker_summary WHERE id = :i", i=worker_id)
    if not w:
        return None
    pins = await db.fetch("SELECT z.pincode, z.area FROM worker_pincodes wp JOIN zones z ON z.pincode = wp.pincode WHERE wp.worker_id = :i ORDER BY wp.position", i=worker_id)
    policy = await current_policy(worker_id)
    today = clock.ist_today()
    earned = await db.fetch("SELECT work_date, earnings FROM work_days WHERE worker_id = :i AND work_date >= :d ORDER BY work_date", i=worker_id, d=today - timedelta(days=7))
    working = await db.scalar("SELECT COUNT(*) FROM work_sessions WHERE worker_id = :i AND ended_at IS NULL", i=worker_id)
    return dict(id=w["id"], name=w["name"], platform=w["platform"], shift=w["shift"], language=w["language"], gig_score=w["gig_score"], status=w["status"],
                sample=bool(w["is_sample"]), joined=clock.iso(w["created_at"]), areas=pins, claims=w["claims"], total_paid=w["total_paid"], working=bool(working),
                baseline=await baseline.for_worker(worker_id, today), earnings=[dict(day=str(e["work_date"]), amount=e["earnings"]) for e in earned],
                policy=policy and dict(plan=policy["plan_code"], name=policy["plan_name"], coverage_pct=policy["coverage_pct"], premium=policy["premium"],
                                       covers_from=clock.iso(policy["covers_from"]), covers_until=clock.iso(policy["covers_until"]),
                                       started=policy["covers_from"] <= clock.utcnow()))


async def status(worker_id: str) -> dict:
    p = await profile(worker_id)
    first = p["areas"][0]
    return dict(name=p["name"], area=first, score=await current_score(first["pincode"]), policy=p["policy"], working=p["working"], shift=p["shift"])


async def history(worker_id: str) -> list[dict]:
    rows = await db.fetch("SELECT c.id, c.claim_date, c.status, c.amount, c.lost_minutes, c.shift_minutes, c.baseline, c.multiplier, c.reasons, z.area, e.cause, e.is_simulated, "
                          "COALESCE(SUM(IF(p.status = 'paid', p.amount, 0)), 0) AS paid, MAX(p.gateway_ref) AS reference, MAX(p.status = 'on_hold') AS on_hold FROM claims c "
                          "JOIN dci_events e ON e.id = c.event_id JOIN zones z ON z.pincode = e.pincode LEFT JOIN payouts p ON p.claim_id = c.id WHERE c.worker_id = :i "
                          "GROUP BY c.id, c.claim_date, c.status, c.amount, c.lost_minutes, c.shift_minutes, c.baseline, c.multiplier, c.reasons, z.area, e.cause, e.is_simulated, c.created_at "
                          "ORDER BY c.created_at DESC LIMIT 50", i=worker_id)
    return [dict(r, claim_date=str(r["claim_date"]), reasons=db.loads(r["reasons"]) or [], on_hold=bool(r["on_hold"]), is_simulated=bool(r["is_simulated"])) for r in rows]
