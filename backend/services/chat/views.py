"""How each message looks in a chat that supports buttons, pictures and editing.

The message itself (its kind and values) is decided elsewhere. Telegram and the
website's simulator both draw from here, so they always match.
"""
import re
from dataclasses import dataclass, field
from datetime import timedelta

import db
from services import areas
from services.chat.labels import word
from services.texts import LANGUAGE_NAMES, LANGUAGES, TEXTS, shift_name
from utils import clock

STEPS = {"welcome": 1, "ask_platform": 2, "ask_shift": 3, "ask_verification": 4, "ask_upi": 5, "ask_pincode": 6, "ask_plan": 7, "ask_payment": 8}
SIGNALS = ("weather", "aqi", "heat", "social", "platform")
# These replace the menu or form on screen; everything else is worth a message of its own.
_PANEL = {*STEPS, "help", "status_response", "status_no_cover", "area_risk", "week_report", "history_link", "profile_link", "start_link", "shift_stopped",
          "not_working", "shift_updated", "language_updated", "already_onboarded", "already_renewed", "not_registered", "renewed", "signup_held",
          "onboarding_complete", "appeal_none", "appeal_received"}
KEEP = {"onboarding_complete", "renewed", "payout_sent", "disruption_alert", "claim_blocked", "renewal_reminder"}
_ICON = re.compile(r"^[^\w₹{<]+(?=\w|₹)|\s*🛡️", re.U)
_OPTION = re.compile(r"^\d️⃣")
_URL = re.compile(r"\n?https?://\S+")


@dataclass
class View:
    lines: list[str]
    title: str = ""
    error: str = ""
    step: tuple[int, int] | None = None
    timeline: list[tuple[str, str]] = field(default_factory=list)  # (done, now, todo or bad; words)
    details: tuple[str, list[str]] | None = None
    rows: list[list[dict]] = field(default_factory=list)
    card: tuple[str, dict] | None = None
    panel: bool = False
    keep: bool = False
    sticker: bool = False
    celebrate: bool = False


def known(kind: str) -> bool:
    return kind in TEXTS


def as_json(v: View) -> dict:
    return dict(title=v.title, lines=v.lines, error=v.error, step=v.step and list(v.step), rows=v.rows, card=v.card and v.card[0],
                timeline=[dict(state=s, label=t) for s, t in v.timeline], details=v.details and dict(title=v.details[0], lines=v.details[1]))


def button(label: str, send: str | None = None, style: str | None = None, url: str | None = None) -> dict:
    return dict(label=label, send=send, style=style, url=url)


def pairs(items: list) -> list[list]:
    return [items[i:i + 2] for i in range(0, len(items), 2)]


def plain(body: str) -> list[str]:
    """The message without its icon, option list and link, which are shown as buttons."""
    lines = [_ICON.sub("", line).strip() for line in _URL.sub("", body).split("\n") if not _OPTION.match(line)]
    return [line for line in lines if line]


async def build(m: dict) -> View:
    data = m["data"] if isinstance(m["data"], dict) else db.loads(m["data"]) or {}
    kind = data.get("view") or m["kind"]
    lang = data.get("language") or "en"
    w = await db.one("SELECT * FROM workers WHERE phone = :p", p=m["phone"])
    if w and (own := await db.scalar("SELECT name FROM telegram_links WHERE phone = :p", p=m["phone"])):
        w = dict(w, name=own)  # only in their own chat; the dashboard shows "Worker 1234"
    error, body = "", m["body"]
    if data.get("error"):
        error, _, body = body.partition("\n\n")
        error = " ".join(plain(error))
    lines = plain(body)
    v = View(lines=lines[1:], title=lines[0] if lines else "", error=error, panel=kind in _PANEL, keep=kind in KEEP)
    say = lambda key, **x: word(key, lang, **x)
    cmd = lambda name, style=None: button(say(name), name, style)
    if data.get("signup"):
        v.step, v.sticker = (STEPS[kind], len(STEPS)), kind == "welcome" and not error
    await _FILL.get(kind, _simple)(v, kind, data, lang, w, m, say, cmd)
    if v.step and v.step[0] > 1:
        v.rows.append([button(say("back"), "BACK")])
    return v


async def _simple(v, kind, data, lang, w, m, say, cmd):
    if w:
        v.rows = [[cmd("STATUS"), cmd("HELP")]] if kind not in ("login_code", "move_requested") else []


async def _choices(v, kind, data, lang, w, m, say, cmd):
    if kind == "welcome":
        v.rows = pairs([button(LANGUAGE_NAMES[code], str(i)) for i, code in enumerate(LANGUAGES, 1)])
    elif kind == "ask_platform":
        v.rows = [[button("Zomato", "1"), button("Swiggy", "2")]]
    elif kind == "ask_shift":
        times = ("6AM–2PM", "9AM–9PM", "6PM–2AM", "")
        v.rows = pairs([button(f"{shift_name(s, lang)} {t}".strip(), str(i)) for i, (s, t) in enumerate(zip(("morning", "day", "night", "flexible"), times), 1)])
    elif kind == "ask_verification":
        v.rows = [[button(say("sample"), "4812 0099 " + m["phone"][-4:])]]
    elif kind == "ask_upi":
        v.rows = [[button(say("sample"), f"demo{m['phone'][-4:]}@upi")]]
    elif kind == "ask_plan":
        plans = [line for line in m["body"].split("\n") if _OPTION.match(line)]
        v.lines = [re.sub(r"^\d️⃣\s*", "", p) for p in plans]
        v.rows = [[button(p.split(":")[0].removeprefix("Shield "), str(i), "primary" if i == 2 else None) for i, p in enumerate(v.lines, 1)]]
    elif kind == "ask_payment":
        v.rows = [[button(say("pay", price=data["price"]), "PAY", "success")]]


async def _areas(v, kind, data, lang, w, m, say, cmd):
    everything, picked = await areas.everything(), data.get("picked") or []
    if not data.get("city"):
        v.title, v.lines = say("city"), []
        v.rows = pairs([button(c, f"CITY {c}") for c in dict.fromkeys(z["city"] for z in everything)])
        return
    names = {z["pincode"]: z["area"] for z in everything}
    v.title, v.lines = say("areas"), [", ".join(names[p] for p in picked)] if picked else []
    v.rows = pairs([button(("✓ " if z["pincode"] in picked else "") + z["area"], f"+{z['pincode']}") for z in everything if z["city"] == data["city"]])
    if picked:
        v.rows.append([button(say("continue"), "DONE", "primary")])


async def _menu(v, kind, data, lang, w, m, say, cmd):
    v.title, v.lines = w["name"] if w else "GigKavach", []
    v.rows = await _shift_row(w, cmd) + pairs([cmd(c) for c in ("STATUS", "RISK", "REPORT", "HISTORY", "SHIFT", "LANG")]) + [[cmd("RENEW"), cmd("PROFILE")]]


async def _shift_row(w, cmd):
    working = await db.scalar("SELECT COUNT(*) FROM work_sessions WHERE worker_id = :w AND ended_at IS NULL", w=w["id"])
    return [[cmd("STOP", "danger") if working else cmd("START", "primary")]]


async def _status(v, kind, data, lang, w, m, say, cmd):
    covered = kind == "status_response"
    v.title, v.lines = (f"{data['area']} ({data['pin']})", [] if covered else v.lines[-1:])
    v.card = ("status", dict(area=data["area"], score=int(data["dci"]), plan=data.get("plan"), until=data.get("until"), shift=data.get("shift"), trust=data.get("score")))
    v.rows = (await _shift_row(w, cmd) if covered else [[cmd("RENEW", "primary")]]) + [[cmd("RISK"), cmd("REPORT")], [cmd("HELP")]]


async def _risk(v, kind, data, lang, w, m, say, cmd):
    v.lines = []
    v.card = ("risk", dict(area=data["area"], score=data["dci"], signals=data["signals"], trend=data["trend"], when=data["when"]))
    v.rows = [[cmd("STATUS"), cmd("REPORT")], [cmd("HELP")]]


async def _week(v, kind, data, lang, w, m, say, cmd):
    week = data.get("week") or (await week_of(w["id"]) if w else None)
    if week:
        v.card = ("week", week)
    if kind == "week_report":
        v.title, v.lines = say("week"), [] if week["paid"] else [say("week_quiet")]
        v.rows = [[cmd("STATUS"), cmd("HISTORY")], [cmd("HELP")]]
    else:
        v.rows = [[cmd("RENEW", "primary")]]


async def week_of(worker_id: str) -> dict:
    today = clock.ist_today(clock.utcnow())
    days = [today - timedelta(days=i) for i in range(6, -1, -1)]
    paid = await db.fetch("SELECT c.claim_date AS d, SUM(p.amount) AS n FROM payouts p JOIN claims c ON c.id = p.claim_id WHERE c.worker_id = :w "
                          "AND p.status = 'paid' AND c.claim_date >= :a GROUP BY c.claim_date", w=worker_id, a=days[0])
    by = {r["d"]: float(r["n"]) for r in paid}
    price = await db.scalar("SELECT premium FROM policies WHERE worker_id = :w ORDER BY covers_from DESC LIMIT 1", w=worker_id)
    return dict(days=[[d.strftime("%d %b"), by.get(d, 0.0)] for d in days], paid=sum(by.values()), count=len(by), premium=float(price or 0))


async def _member(v, kind, data, lang, w, m, say, cmd):
    if w and (p := await db.one("SELECT p.*, pl.name AS plan_name FROM policies p JOIN plans pl ON pl.code = p.plan_code WHERE p.worker_id = :w "
                                "ORDER BY p.created_at DESC LIMIT 1", w=w["id"])):
        area = await db.scalar("SELECT area FROM v_worker_summary WHERE id = :w", w=w["id"])
        day = lambda t: clock.to_ist(t).strftime("%d %b, %I:%M %p")
        v.lines = []  # the buttons say what to do next
        v.card = ("member", dict(name=w["name"], plan=p["plan_name"], pct=int(p["coverage_pct"]), area=area, shift=shift_name(w["shift"], lang),
                                 start=day(p["covers_from"]), end=day(p["covers_until"]), number=p["id"][:8].upper()))
        v.rows = [[cmd("STATUS", "primary"), cmd("RISK")], [cmd("HELP")]]


async def _claim(v, kind, data, lang, w, m, say, cmd):
    """The alert stays one message and moves through its stages."""
    claim_id = (m["dedupe_key"] or "").removeprefix("alert:")
    v.card = ("alert", dict(area=data["area"], score=int(data["dci"])))
    c = await db.one("SELECT c.status, c.assessed_at, c.amount FROM claims c WHERE c.id = :i", i=claim_id)
    pays = await db.fetch("SELECT status, amount FROM payouts WHERE claim_id = :i ORDER BY created_at", i=claim_id)
    status = c["status"] if c else "open"
    v.lines = []
    done = [("done", say("s_detected"))]
    if status == "open":
        v.timeline = done + [("now", say("s_checked")), ("todo", say("s_approved")), ("todo", say("s_paid"))]
        v.lines = [say("s_wait")]
        return
    done.append(("done", say("s_checked")))
    if status in ("blocked", "not_payable") and not pays:
        v.timeline = done + [("bad" if status == "blocked" else "done", say(f"s_{status}"))]
        return
    done.append(("now" if status == "review" else "done", say("s_review" if status == "review" else "s_approved")))
    last = pays[-1]["status"] if pays else "queued"
    if last in ("retrying", "on_hold", "lapsed"):
        v.timeline = done + [("bad" if last == "lapsed" else "now", say(f"s_{last}"))]
    elif last == "paid":
        v.timeline = done + [("done", f"{say('s_paid')}: ₹{sum(p['amount'] for p in pays if p['status'] == 'paid'):,.2f}")]
    else:
        v.timeline = done + [("now", say("s_paid"))]


async def _receipt(v, kind, data, lang, w, m, say, cmd):
    p = await db.one("SELECT p.amount, p.paid_at, c.baseline, c.multiplier, c.lost_minutes, c.shift_minutes, c.limit_amount, z.area FROM payouts p JOIN claims c ON c.id = p.claim_id "
                     "JOIN dci_events e ON e.id = c.event_id JOIN zones z ON z.pincode = e.pincode WHERE p.id = :i", i=(m["dedupe_key"] or "").removeprefix("paid:"))
    v.title, v.lines, v.celebrate = f"₹{data['amount']}, {say('s_paid').lower()}", [f"{say('to')}: {data['upi']}"], True
    v.rows = [[cmd("HISTORY"), cmd("REPORT")]]
    if not p:
        return
    hours = lambda minutes: say("hours", h=f"{minutes / 60:.1f}".removesuffix(".0"))
    facts = [[say("usual"), f"₹{p['baseline']:,.0f}"], [say("lost"), f"{hours(p['lost_minutes'])} / {hours(p['shift_minutes'])}"], [say("severity"), f"× {p['multiplier']:.2f}"], [say("limit"), f"₹{p['limit_amount']:,.0f}"]]
    v.details = (say("how"), [f"{a}: {b}" for a, b in facts] + [f"{say('ref')}: {data['ref']}"])
    v.card = ("payout", dict(amount=float(p["amount"]), area=p["area"], to=data["upi"], ref=data["ref"], when=clock.to_ist(p["paid_at"]).strftime("%d %b, %I:%M %p"),
                             lost=p["lost_minutes"] / max(1, p["shift_minutes"]), lost_text=facts[1][1]))


async def _history(v, kind, data, lang, w, m, say, cmd):
    rows = await db.fetch("SELECT p.amount, p.status, c.claim_date, z.area FROM payouts p JOIN claims c ON c.id = p.claim_id JOIN dci_events e ON e.id = c.event_id "
                          "JOIN zones z ON z.pincode = e.pincode WHERE c.worker_id = :w ORDER BY p.created_at DESC LIMIT 5", w=w["id"])
    v.title = say("HISTORY")
    v.lines = [f"₹{r['amount']:,.2f}, {r['area']}, {r['claim_date']:%d %b}" + ("" if r["status"] == "paid" else f" ({say('s_' + r['status'])})" if r["status"] in ("retrying", "on_hold", "lapsed") else "")
               for r in rows] or [say("no_payouts")]
    v.rows = [[button(say("open"), url=data["url"])], [cmd("REPORT"), cmd("HELP")]]


async def _profile(v, kind, data, lang, w, m, say, cmd):
    v.title = w["name"]
    v.lines = [f"{say('shift')}: {shift_name(w['shift'], lang)}", f"UPI: {w['upi_id'][:2]}•••@{w['upi_id'].split('@')[1]}", f"GigScore: {w['gig_score']:g}"]
    v.rows = [[button(say("open"), url=data["url"])], [cmd("SHIFT"), cmd("LANG")], [cmd("HELP")]]


async def _working(v, kind, data, lang, w, m, say, cmd):
    v.lines = [say("location")]
    v.title = v.title.split(".")[0].split("।")[0] + "."
    v.rows = [[button(say("open"), url=data["url"])], [cmd("STOP", "danger")], [cmd("STATUS"), cmd("HELP")]]


async def _blocked(v, kind, data, lang, w, m, say, cmd):
    v.rows = [[cmd("APPEAL", "primary"), cmd("HISTORY")]]


async def _join(v, kind, data, lang, w, m, say, cmd):
    v.rows = [[cmd("JOIN", "primary")]]


_FILL = {**{k: _choices for k in STEPS}, "ask_pincode": _areas, "help": _menu, "status_response": _status, "status_no_cover": _status, "area_risk": _risk,
         "week_report": _week, "renewal_reminder": _week, "onboarding_complete": _member, "renewed": _member, "disruption_alert": _claim, "payout_sent": _receipt,
         "history_link": _history, "profile_link": _profile, "start_link": _working, "claim_blocked": _blocked, "not_registered": _join}


async def risk_of(pincode: str) -> dict:
    """The latest reading for an area, and how the last day went."""
    last = await db.one("SELECT * FROM dci_logs WHERE pincode = :p ORDER BY id DESC LIMIT 1", p=pincode)
    now = clock.utcnow()
    trend = await db.fetch("SELECT TIMESTAMPDIFF(HOUR, created_at, :n) AS ago, MAX(score) AS s FROM dci_logs WHERE pincode = :p AND created_at > :t AND created_at <= :n "
                           "GROUP BY ago", p=pincode, n=now, t=now - timedelta(hours=24))
    by = {int(r["ago"]): int(r["s"]) for r in trend}
    return dict(signals=[[s, last and last[s]] for s in SIGNALS], trend=[by.get(h) for h in range(23, -1, -1)],
                when=clock.to_ist(last["created_at"] if last else now).strftime("%d %b, %I:%M %p"))
