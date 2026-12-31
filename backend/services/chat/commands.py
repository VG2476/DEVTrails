"""Commands for registered workers. Each returns (message kind, language, values)."""
from datetime import timedelta

import cache
import db
from services import claims, payouts, policies, share
from services.chat import signup, state, views
from services.texts import LANGUAGES, SHIFT_ORDER, shift_name
from utils import clock


async def current_score(pincode: str) -> dict:
    held = await cache.get(f"dci:score:{pincode}")
    return held or await db.one("SELECT score, severity FROM dci_logs WHERE pincode = :p ORDER BY id DESC LIMIT 1", p=pincode) or {"score": 0, "severity": "none"}


async def current_policy(worker_id: str) -> dict | None:
    return await db.one("SELECT p.*, pl.name AS plan_name FROM policies p JOIN plans pl ON pl.code = p.plan_code WHERE p.worker_id = :w "
                        "AND p.status = 'active' AND p.covers_until > :n ORDER BY p.covers_from LIMIT 1", w=worker_id, n=clock.utcnow())


async def status(w, _):
    area = await db.one("SELECT pincode, area FROM v_worker_summary WHERE id = :w", w=w["id"])
    score = await current_score(area["pincode"])
    values = dict(area=area["area"], pin=area["pincode"], dci=score["score"])
    p = await current_policy(w["id"])
    if not p:
        return "status_no_cover", w["language"], values
    return "status_response", w["language"], dict(values, plan=p["plan_name"], until=signup.day(p["covers_until"]),
                                                  shift=shift_name(w["shift"], w["language"]), score=f"{w['gig_score']:g}")


async def risk(w, _):
    area = await db.one("SELECT pincode, area FROM v_worker_summary WHERE id = :w", w=w["id"])
    score = await current_score(area["pincode"])
    return "area_risk", w["language"], dict(area=area["area"], dci=score["score"], **await views.risk_of(area["pincode"]))


async def report(w, _):
    week = await views.week_of(w["id"])
    return "week_report", w["language"], dict(paid=f"{week['paid']:.2f}", week=week)


async def renew(w, _):
    await state.save(w["phone"], {"flow": "renew", "step": "plan"})
    return "ask_plan", w["language"], dict(plans=signup.plan_text(await policies.quotes(w["id"]), w["language"]))


async def shift(w, rest):
    choice = signup.pick(rest, SHIFT_ORDER)
    if not choice:
        await state.save(w["phone"], {"flow": "shift"})
        return "ask_shift", w["language"], {}
    await db.write("UPDATE workers SET shift = :s WHERE id = :w", s=choice, w=w["id"])
    await state.clear(w["phone"])
    return "shift_updated", w["language"], {}


async def language(w, rest):
    choice = signup.pick(rest, LANGUAGES)
    if not choice:
        await state.save(w["phone"], {"flow": "language"})
        return "welcome", w["language"], {}
    await db.write("UPDATE workers SET language = :l WHERE id = :w", l=choice, w=w["id"])
    await state.clear(w["phone"])
    return "language_updated", choice, {}


async def profile(w, _):
    return "profile_link", w["language"], dict(url=await share.create(w["id"], "profile"))


async def history(w, _):
    return "history_link", w["language"], dict(url=await share.create(w["id"], "history"))


async def begin_work(worker_id: str) -> None:
    await db.write("INSERT INTO work_sessions (worker_id, started_at) VALUES (:w, :n) ON DUPLICATE KEY UPDATE work_sessions.id = work_sessions.id",
                   w=worker_id, n=clock.utcnow())


async def end_work(worker_id: str) -> bool:
    return bool(await db.write("UPDATE work_sessions SET ended_at = GREATEST(:n, started_at) WHERE worker_id = :w AND ended_at IS NULL",
                               n=clock.utcnow(), w=worker_id))


async def start(w, _):
    await begin_work(w["id"])
    return "start_link", w["language"], dict(url=await share.create(w["id"], "start", days=1))


async def stop(w, _):
    return ("shift_stopped" if await end_work(w["id"]) else "not_working"), w["language"], {}


async def appeal(w, rest):
    try:
        await claims.open_appeal(w["id"], rest or "No reason given")
    except claims.ClaimError:
        return "appeal_none", w["language"], {}
    return "appeal_received", w["language"], {}


async def help_(w, _):
    return "help", w["language"], {}


COMMANDS = {"STATUS": status, "RISK": risk, "REPORT": report, "RENEW": renew, "SHIFT": shift, "LANG": language, "PROFILE": profile, "HISTORY": history,
            "START": start, "STOP": stop, "APPEAL": appeal, "HELP": help_}


async def continue_renewal(w, text, s):
    quotes = await policies.quotes(w["id"])
    if s["step"] == "plan":
        quote = signup.pick(text, quotes)
        if not quote:
            return "ask_plan", w["language"], dict(plans=signup.plan_text(quotes, w["language"]))
        upcoming = await db.scalar("SELECT COUNT(*) FROM policies WHERE worker_id = :w AND status = 'active' AND covers_until > :n",
                                   w=w["id"], n=clock.utcnow())
        if upcoming >= 2:
            await state.clear(w["phone"])
            return "already_renewed", w["language"], {}
        await state.save(w["phone"], {"flow": "renew", "step": "pay", "plan": quote["plan"]})
        return "ask_payment", w["language"], dict(name=quote["name"], price=f"{quote['price']:g}")
    quote = next(q for q in quotes if q["plan"] == s["plan"])
    if text.strip().upper() != "PAY":
        return "ask_payment", w["language"], dict(name=quote["name"], price=f"{quote['price']:g}")
    await state.clear(w["phone"])
    try:
        p = await policies.buy(w["id"], s["plan"])
    except policies.PolicyError:
        return "already_renewed", w["language"], {}
    return "renewed", w["language"], dict(plan=quote["name"], price=f"{p['premium']:g}", start=signup.day(p["covers_from"]), end=signup.day(p["covers_until"]))


async def fix_upi(w, text):
    waiting = await payouts.new_upi(w["id"], text.strip())
    return "upi_updated", w["language"], dict(count=waiting)


async def request_move(new_phone: str, rest: str) -> bool:
    """Move an account to a new phone. It needs the account's UPI ID, and an admin must approve."""
    parts = rest.split()
    if len(parts) != 2:
        return False
    w = await db.one("SELECT id FROM workers WHERE phone = :p AND upi_id = :u", p=parts[0], u=parts[1])
    if not w:
        return False
    if not await db.scalar("SELECT COUNT(*) FROM phone_changes WHERE worker_id = :w AND status = 'open'", w=w["id"]):
        await db.write("INSERT INTO phone_changes (worker_id, new_phone, created_at) VALUES (:w, :p, :n)", w=w["id"], p=new_phone, n=clock.utcnow())
    return True


SESSION_LIMIT = timedelta(hours=16)


async def close_forgotten_shifts() -> int:
    """A shift nobody stopped ends after 16 hours."""
    n = clock.utcnow()
    return await db.write("UPDATE work_sessions SET ended_at = started_at + INTERVAL 16 HOUR WHERE ended_at IS NULL AND started_at < :t", t=n - SESSION_LIMIT)
