"""The sign-up conversation: language, platform, shift, ID, UPI, areas, plan, payment."""
import re
import uuid
from datetime import timedelta

import db
from services import areas, policies
from services.chat import state
from services.texts import LANGUAGES, SHIFT_ORDER, render
from utils import clock

UPI = re.compile(r"^[a-zA-Z0-9._-]{2,64}@[a-zA-Z][a-zA-Z0-9]{1,30}$")
PLANS = ("basic", "plus", "pro")
HOLD_AFTER = 5
NUMBERS = ("1️⃣", "2️⃣", "3️⃣")


def pick(text: str, options):
    text = text.strip()
    return options[int(text) - 1] if text.isdigit() and 1 <= int(text) <= len(options) else None


def day(utc) -> str:
    return clock.to_ist(utc).strftime("%d %b, %I:%M %p")


def plan_text(quotes: list[dict], language: str) -> str:
    return "\n".join(render("plan_line", language, n=n, name=q["name"], price=f"{q['price']:g}", pct=q["coverage_pct"])[0]
                     for n, q in zip(NUMBERS, quotes))


async def list_prices() -> list[dict]:
    """Prices before we know the worker; there is no trust record yet, so no discount."""
    return [dict(plan=p["code"], name=p["name"], price=p["weekly_price"], coverage_pct=p["coverage_pct"])
            for p in await db.fetch("SELECT * FROM plans ORDER BY weekly_price")]


STEPS = ("language", "platform", "shift", "id", "upi", "pincodes", "plan", "pay")
MAX_AREAS = 5


async def _question(s: dict):
    """The message that asks for the current step: (kind, values)."""
    step, language, values = s["step"], s["language"], {"signup": True}
    if step == "pincodes":
        values |= dict(city=s.get("city"), picked=s.get("picked", []))
    elif step == "plan":
        values["plans"] = plan_text(await list_prices(), language)
    elif step == "pay":
        quote = next(q for q in await list_prices() if q["plan"] == s["plan"])
        values |= dict(name=quote["name"], price=f"{quote['price']:g}")
    kind = dict(language="welcome", platform="ask_platform", shift="ask_shift", id="ask_verification", upi="ask_upi", pincodes="ask_pincode",
                plan="ask_plan", pay="ask_payment")[step]
    return kind, values


async def start(phone: str):
    await state.save(phone, {"flow": "signup", "step": "language", "language": "en"})
    return "welcome", "en", {"signup": True}


async def answer(phone: str, text: str, s: dict, network: str | None, sample: bool):
    """Returns (message kind, language, values, error kind or None, error values)."""
    step = s["step"]

    async def ask(next_step: str, **changes):
        s.update(changes, step=next_step)
        await state.save(phone, s)
        kind, values = await _question(s)
        return kind, s["language"], values, None, {}

    async def again(error: str, **values):
        kind, own = await _question(s)
        return kind, s["language"], own, error, values

    if text.upper() == "BACK":
        if step == "pincodes" and s.get("city"):
            return await ask(step, city=None)
        return await ask(STEPS[max(0, STEPS.index(step) - 1)])
    if step == "language":
        choice = pick(text, LANGUAGES)
        return await ask("platform", language=choice) if choice else await again("invalid_choice")
    if step == "platform":
        choice = pick(text, ("zomato", "swiggy"))
        return await ask("shift", platform=choice) if choice else await again("invalid_choice")
    if step == "shift":
        choice = pick(text, SHIFT_ORDER)
        return await ask("id", shift=choice) if choice else await again("invalid_choice")
    if step == "id":
        digits = re.sub(r"\s", "", text)
        return await ask("upi", id_masked="X" * 8 + digits[-4:]) if re.fullmatch(r"\d{12}", digits) else await again("invalid_id")
    if step == "upi":
        return await ask("pincodes", upi=text.strip()) if UPI.match(text.strip()) else await again("invalid_upi")
    if step == "pincodes":
        return await _areas(text, s, ask, again)
    if step == "plan":
        choice = pick(text, await list_prices())
        return await ask("pay", plan=choice["plan"]) if choice else await again("invalid_choice")
    # step == "pay"
    if text.strip().upper() != "PAY":
        return await again("invalid_choice")
    return (*await finish(phone, s, network, sample), None, {})


async def _areas(text: str, s: dict, ask, again):
    """Areas can be typed as pin codes, or picked with buttons: a city, then its areas, then DONE."""
    known, picked = {z["pincode"]: z for z in await areas.everything()}, s.get("picked", [])
    if text.upper().startswith("CITY ") and (city := next((z["city"] for z in known.values() if z["city"].upper() == text[5:].strip().upper()), None)):
        return await ask("pincodes", city=city)
    if text.startswith("+") and text[1:] in known:
        pin = text[1:]
        return await ask("pincodes", city=known[pin]["city"], picked=[p for p in picked if p != pin] if pin in picked else (picked + [pin])[:MAX_AREAS])
    if text.upper() == "DONE" and picked:
        return await ask("plan", pincodes=picked)
    wanted = list(dict.fromkeys(re.findall(r"\S+", text.replace(",", " "))))[:MAX_AREAS]
    bad = [p for p in wanted if p not in known]
    if wanted and not bad:
        return await ask("plan", pincodes=wanted, picked=wanted)
    near = [z for z in known.values() if bad and z["pincode"][:2] == bad[0][:2]] or list(known.values())
    return await again("invalid_pincode", bad=", ".join(bad)[:60] or "?", known=", ".join(f"{z['area']} {z['pincode']}" for z in near[:5]))


async def finish(phone: str, s: dict, network: str | None, sample: bool):
    worker_id, now = str(uuid.uuid4()), clock.utcnow()
    async with db.tx() as c:
        # Many sign-ups from one place in a day look like a fake-account farm.
        recent = await db.row(c, "SELECT COUNT(*) AS n FROM workers WHERE created_at > :t AND signup_network = :net",
                              t=now - timedelta(hours=24), net=network)
        held = recent["n"] >= HOLD_AFTER
        await db.run(c, "INSERT INTO workers (id, phone, name, platform, shift, language, upi_id, id_masked, status, signup_network, "
                        "is_sample, created_at) VALUES (:i, :p, :name, :pl, :s, :l, :u, :m, :st, :net, :sample, :n)", i=worker_id, p=phone,
                     name=f"Worker {phone[-4:]}", pl=s["platform"], s=s["shift"], l=s["language"], u=s["upi"], m=s["id_masked"],
                     st="held" if held else "active", net=network, sample=sample, n=now)
        for i, pin in enumerate(s["pincodes"], 1):
            await db.run(c, "INSERT INTO worker_pincodes VALUES (:w, :p, :i)", w=worker_id, p=pin, i=i)
    policy = await policies.buy(worker_id, s["plan"], list_price=True)
    await state.clear(phone)
    if held:
        return "signup_held", s["language"], {}
    name = next(q["name"] for q in await list_prices() if q["plan"] == s["plan"])
    return "onboarding_complete", s["language"], dict(plan=name, start=day(policy["covers_from"]), end=day(policy["covers_until"]))
