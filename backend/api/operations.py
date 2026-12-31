"""Workers, claims, payouts, appeals and settings."""
import json
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, model_validator

import cache
import db
from api.deps import admin, staff
from queueing import jobs
from services import app_settings, claims, messaging, payouts, policies
from services.payouts import mask_phone, mask_upi
from utils import clock

router = APIRouter(tags=["operations"], dependencies=[Depends(staff)])
Page, Size = Query(1, ge=1, le=10000), Query(20, ge=1, le=100)


async def _page(select: str, where: list[str], params: dict, order: str, page: int, size: int) -> dict:
    """`select` and `order` are fixed text in this file; everything a user types is a bound parameter."""
    clause = " WHERE " + " AND ".join(where) if where else ""
    total = await db.scalar(f"SELECT COUNT(*) FROM {select.split(' FROM ', 1)[1]}{clause}", **params)
    items = await db.fetch(f"{select}{clause} ORDER BY {order} LIMIT :l OFFSET :o", l=size, o=(page - 1) * size, **params)
    return dict(total=total, page=page, size=size, items=items)


def _like(q: str) -> str:
    return "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


@router.get("/workers")
async def list_workers(q: str = Query("", max_length=60), city: str = "", plan: str = "", status: str = "", page: int = Page, size: int = Size):
    where, params = [], {}
    if q:
        where.append("(v.name LIKE :q OR v.phone LIKE :q OR v.pincode LIKE :q OR v.area LIKE :q)"); params["q"] = _like(q)
    for name, column, value in (("city", "v.city", city), ("plan", "p.plan_code", plan), ("status", "v.status", status)):
        if value:
            where.append(f"{column} = :{name}"); params[name] = value
    params["n"] = clock.utcnow()
    result = await _page("SELECT v.*, p.plan_code, p.covers_until FROM v_worker_summary v LEFT JOIN policies p ON p.worker_id = v.id AND p.status = 'active' "
                         "AND :n BETWEEN p.covers_from AND p.covers_until", where, params, "v.name, v.id", page, size)
    result["items"] = [dict(id=r["id"], name=r["name"], phone=mask_phone(r["phone"]), platform=r["platform"], shift=r["shift"], gig_score=r["gig_score"],
                            status=r["status"], area=r["area"], city=r["city"], pincode=r["pincode"], plan=r["plan_code"], covers_until=clock.iso(r["covers_until"]),
                            claims=r["claims"], total_paid=r["total_paid"], sample=bool(r["is_sample"])) for r in result["items"]]
    return result


@router.get("/workers/{worker_id}")
async def get_worker(worker_id: str, user: dict = Depends(staff)):
    from services import records
    found = await records.profile(worker_id)
    if not found:
        raise HTTPException(404, "Worker not found")
    full = user["role"] == "admin"
    raw = await db.one("SELECT phone, upi_id FROM workers WHERE id = :i", i=worker_id)
    return dict(found, phone=raw["phone"] if full else mask_phone(raw["phone"]), upi=raw["upi_id"] if full else mask_upi(raw["upi_id"]),
                quotes=await policies.quotes(worker_id), history=await records.history(worker_id))


@router.post("/workers/{worker_id}/release")
async def release_worker(worker_id: str, user: dict = Depends(admin)):
    async with db.tx() as c:
        if not (await db.run(c, "UPDATE workers SET status = 'active' WHERE id = :i AND status IN ('held','suspended')", i=worker_id)).rowcount:
            raise HTTPException(409, "This account isn't on hold")
        await messaging.queue(c, worker_id, "account_released")
        await claims.log_activity(c, user["id"], "worker_released", worker_id)
    return {"status": "active"}


@router.get("/claims")
async def list_claims(status: str = "", page: int = Page, size: int = Size):
    params = {"s": status} if status else {}
    result = await _page("SELECT c.id, c.status, c.claim_date, c.lost_minutes, c.shift_minutes, c.baseline, c.multiplier, c.multiplier_source, c.loss_amount, "
                         "c.limit_amount, c.amount, c.fraud_score, c.fraud_source, c.reasons, c.review_due_at, c.created_at, c.assessed_at, w.id AS worker_id, "
                         "w.name AS worker, w.gig_score, z.area, z.city, e.cause, e.peak_score, e.is_simulated FROM claims c JOIN workers w ON w.id = c.worker_id "
                         "JOIN dci_events e ON e.id = c.event_id JOIN zones z ON z.pincode = e.pincode", ["c.status = :s"] if status else [], params,
                         "c.created_at DESC, c.id", page, size)
    for r in result["items"]:
        r.update(reasons=db.loads(r["reasons"]) or [], claim_date=str(r["claim_date"]), is_simulated=bool(r["is_simulated"]),
                 **{k: clock.iso(r[k]) for k in ("review_due_at", "created_at", "assessed_at")})
    return result


class Decision(BaseModel):
    approve: bool


async def _decide(work) -> dict:
    try:
        await work
    except claims.ClaimError as e:
        raise HTTPException(404 if "not found" in str(e) else 409, str(e)) from e
    return {"status": "saved"}


@router.post("/claims/{claim_id}/review")
async def review_claim(claim_id: str, body: Decision, user: dict = Depends(admin)):
    return await _decide(claims.decide_review(claim_id, body.approve, user["id"]))


@router.get("/appeals")
async def list_appeals():
    rows = await db.fetch("SELECT a.id, a.reason, a.status, a.created_at, a.due_at, c.id AS claim_id, c.reasons, c.loss_amount, c.limit_amount, w.name AS worker, "
                          "w.id AS worker_id FROM appeals a JOIN claims c ON c.id = a.claim_id JOIN workers w ON w.id = a.worker_id ORDER BY a.status = 'open' DESC, a.id DESC LIMIT 100")
    return [dict(r, reasons=db.loads(r["reasons"]) or [], created_at=clock.iso(r["created_at"]), due_at=clock.iso(r["due_at"])) for r in rows]


@router.post("/appeals/{appeal_id}")
async def decide_appeal(appeal_id: int, body: Decision, user: dict = Depends(admin)):
    return await _decide(claims.decide_appeal(appeal_id, body.approve, user["id"]))


@router.get("/phone-changes")
async def phone_changes():
    rows = await db.fetch("SELECT p.id, p.new_phone, p.created_at, w.name AS worker, w.phone FROM phone_changes p JOIN workers w ON w.id = p.worker_id "
                          "WHERE p.status = 'open' ORDER BY p.id")
    return [dict(r, phone=mask_phone(r["phone"]), new_phone=mask_phone(r["new_phone"]), created_at=clock.iso(r["created_at"])) for r in rows]


@router.post("/phone-changes/{change_id}")
async def decide_phone_change(change_id: int, body: Decision, user: dict = Depends(admin)):
    async with db.tx() as c:
        change = await db.row(c, "SELECT * FROM phone_changes WHERE id = :i AND status = 'open' FOR UPDATE", i=change_id)
        if not change:
            raise HTTPException(409, "This request isn't open")
        if body.approve:
            if await db.row(c, "SELECT id FROM workers WHERE phone = :p", p=change["new_phone"]):
                raise HTTPException(409, "That number already has an account")
            await db.run(c, "UPDATE workers SET phone = :p WHERE id = :w", p=change["new_phone"], w=change["worker_id"])
        await db.run(c, "UPDATE phone_changes SET status = :s, decided_by = :a WHERE id = :i", s="approved" if body.approve else "rejected", a=user["id"], i=change_id)
        await claims.log_activity(c, user["id"], "phone_change", f"{change_id}: {'approved' if body.approve else 'rejected'}")
    return {"status": "saved"}


@router.get("/payouts")
async def list_payouts(status: str = "", q: str = Query("", max_length=60), page: int = Page, size: int = Size):
    where, params = [], {}
    if status:
        where.append("p.status = :s"); params["s"] = status
    if q:
        where.append("(w.name LIKE :q OR p.gateway_ref LIKE :q)"); params["q"] = _like(q)
    result = await _page("SELECT p.id, p.part, p.amount, p.upi_id, p.status, p.gateway, p.gateway_ref, p.attempts, p.last_error, p.hold_until, p.created_at, p.paid_at, "
                         "p.claim_id, w.id AS worker_id, w.name AS worker, z.area, z.city, e.cause, e.is_simulated FROM payouts p JOIN claims c ON c.id = p.claim_id "
                         "JOIN workers w ON w.id = c.worker_id JOIN dci_events e ON e.id = c.event_id JOIN zones z ON z.pincode = e.pincode", where, params,
                         "p.created_at DESC, p.id", page, size)
    for r in result["items"]:
        r.update(upi_id=mask_upi(r["upi_id"]), is_simulated=bool(r["is_simulated"]), **{k: clock.iso(r[k]) for k in ("hold_until", "created_at", "paid_at")})
    result["by_status"] = {r["status"]: dict(count=r["n"], amount=r["total"]) for r in await db.fetch(
        "SELECT status, COUNT(*) AS n, SUM(amount) AS total FROM payouts GROUP BY status")}
    return result


@router.get("/payouts/{payout_id}")
async def get_payout(payout_id: str):
    p = await db.one("SELECT id, amount, status, last_error FROM payouts WHERE id = :i", i=payout_id)
    if not p:
        raise HTTPException(404, "Payout not found")
    tries = await db.fetch("SELECT attempt_no, outcome, detail, created_at FROM payout_attempts WHERE payout_id = :i ORDER BY id", i=payout_id)
    trail = await db.fetch("SELECT old_status, new_status, created_at FROM audit_log WHERE table_name = 'payouts' AND row_id = :i ORDER BY id", i=payout_id)
    return dict(p, attempts=[dict(t, created_at=clock.iso(t["created_at"])) for t in tries], audit=[dict(t, created_at=clock.iso(t["created_at"])) for t in trail])


@router.post("/payouts/{payout_id}/retry")
async def retry_payout(payout_id: str, user: dict = Depends(admin)):
    if not await payouts.retry_now(payout_id):
        raise HTTPException(409, "Only a payout that is held, retrying or lapsed can be sent again")
    async with db.tx() as c:
        await claims.log_activity(c, user["id"], "payout_retried", payout_id)
    return {"status": "queued"}


class PlanIn(BaseModel):
    code: str = Field(pattern="^(basic|plus|pro)$")
    weekly_price: float = Field(ge=1, le=1000)
    coverage_pct: int = Field(ge=1, le=100)


class SettingsIn(BaseModel):
    trigger_score: int | None = Field(None, ge=30, le=95)
    loss_ratio_alert: int | None = Field(None, ge=10, le=200)
    city_baseline: dict[str, float] | None = None
    plans: list[PlanIn] = []

    @model_validator(mode="after")
    def _known(self):
        from config.cities import CITY_BASELINE
        for city, amount in (self.city_baseline or {}).items():
            if city not in CITY_BASELINE or not 100 <= amount <= 5000:
                raise ValueError("Daily earnings must be between ₹100 and ₹5,000 for a known city")
        return self


@router.get("/settings")
async def read_settings():
    return dict(await app_settings.all_values(), plans=await db.fetch("SELECT * FROM plans ORDER BY weekly_price"))


@router.put("/settings")
async def save_settings(body: SettingsIn, user: dict = Depends(admin)):
    values = body.model_dump(exclude_none=True, exclude={"plans"})
    if "city_baseline" in values:
        values["city_baseline"] = {**await app_settings.get("city_baseline"), **values["city_baseline"]}
    async with db.tx() as c:
        await app_settings.save(c, values)
        for p in body.plans:
            await db.run(c, "UPDATE plans SET weekly_price = :a, coverage_pct = :b WHERE code = :c", a=p.weekly_price, b=p.coverage_pct, c=p.code)
        await claims.log_activity(c, user["id"], "settings_saved", json.dumps(body.model_dump(exclude_none=True), default=str))
    await cache.drop("settings", "dashboard")
    return await read_settings()


class CalendarIn(BaseModel):
    kind: str = Field(pattern="^(festival|scheduled)$")
    name: str = Field(min_length=2, max_length=120)
    city: str = Field("*", max_length=40)
    start_date: date
    end_date: date

    @model_validator(mode="after")
    def _order(self):
        if self.end_date < self.start_date:
            raise ValueError("The end date is before the start date")
        return self


@router.get("/calendar")
async def read_calendar():
    return [dict(r, start_date=str(r["start_date"]), end_date=str(r["end_date"])) for r in await db.fetch("SELECT * FROM calendar_events ORDER BY start_date")]


@router.post("/calendar", status_code=201)
async def add_calendar(body: CalendarIn, _: dict = Depends(admin)):
    new_id = await db.insert("INSERT INTO calendar_events (kind, name, city, start_date, end_date) VALUES (:kind, :name, :city, :start_date, :end_date) "
                             "ON DUPLICATE KEY UPDATE end_date = :end_date, id = LAST_INSERT_ID(calendar_events.id)", **body.model_dump())
    return {"id": new_id}


@router.delete("/calendar/{event_id}", status_code=204)
async def remove_calendar(event_id: int, _: dict = Depends(admin)):
    if not await db.write("DELETE FROM calendar_events WHERE id = :i", i=event_id):
        raise HTTPException(404, "Not found")


@router.get("/jobs/dead")
async def dead_jobs():
    return [dict(r, updated_at=clock.iso(r["updated_at"])) for r in await db.fetch(
        "SELECT id, topic, job, last_error, attempts, updated_at FROM outbox WHERE status = 'dead' ORDER BY id DESC LIMIT 50")]


@router.post("/jobs/{job_id}/retry")
async def retry_job(job_id: int, _: dict = Depends(admin)):
    if not await jobs.retry_dead(job_id):
        raise HTTPException(409, "This job isn't in the failed list")
    return {"status": "queued"}
