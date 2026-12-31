"""Demo data: 200 sample workers in four cities with eight weeks of history.

Usage: python -m db.seed [--reset]
Phone numbers start with +9100000, which is never a real Indian mobile number.
"""
import asyncio
import random
import sys
import uuid
from datetime import date, datetime, time, timedelta

import bcrypt

import db
from config.cities import CITY_BASELINE, ZONES
from config.settings import get_settings
from utils import clock

WORKERS = 200
WEEKS = 8
SHIFTS = {"morning": (6, 8), "day": (9, 12), "night": (18, 8), "flexible": (10, 8)}  # start hour, length
FIRST = ("Ravi Meena Arjun Lakshmi Imran Priya Suresh Fatima Kiran Deepa Vijay Anita Manoj Sana Ganesh Kavya "
         "Rahul Divya Ajay Pooja Naveen Rekha Salim Asha Prakash").split()
LAST = "Kumar Reddy Sharma Khan Patil Nair Das Iyer Singh Gowda Shetty Rao Yadav Joshi Pillai".split()
# Child tables first, so foreign keys are never broken.
WIPE = ("demo_runs payout_attempts payouts mock_transfers appeals fraud_flags claims dci_events dci_logs premium_payments policies "
        "work_days telemetry_pings work_sessions share_tokens phone_changes messages login_codes "
        "onboarding_states simulator_phones outbox worker_pincodes workers audit_log activity_log").split()


async def ensure_admins() -> None:
    s = get_settings()
    for email, password, name, role in ((s.ADMIN_EMAIL, s.ADMIN_PASSWORD, "Admin", "admin"),
                                        (s.DEMO_EMAIL, s.DEMO_PASSWORD, "Demo visitor", "demo")):
        if password:
            digest = bcrypt.hashpw(password.encode(), bcrypt.gensalt(12)).decode()
            await db.write("INSERT INTO admins VALUES (:i, :e, :h, :n, :r, :t) "
                           "ON DUPLICATE KEY UPDATE password_hash = :h, role = :r",
                           i=str(uuid.uuid4()), e=email, h=digest, n=name, r=role, t=clock.utcnow())


async def ensure_reference() -> None:
    async with db.tx() as c:
        await db.run_many(c, "INSERT IGNORE INTO zones (pincode, area, city, state, lat, lng) "
                             "VALUES (:p, :a, :c, :s, :lat, :lng)",
                          [dict(zip(("p", "a", "c", "s", "lat", "lng"), z)) for z in ZONES])
        year = clock.ist_today().year
        await db.run_many(c, "INSERT IGNORE INTO calendar_events (kind, name, start_date, end_date) "
                             "VALUES ('festival', :n, :d, :d)",
                          [dict(n=n, d=date(y, m, d)) for y in (year, year + 1)
                           for n, m, d in (("New Year", 1, 1), ("Independence Day", 8, 15), ("Christmas", 12, 25))])


async def run(reset: bool = False) -> bool:
    """Returns False if data was already there."""
    await ensure_admins()
    await ensure_reference()
    if reset:
        async with db.tx() as c:
            for table in WIPE:
                await db.run(c, f"DELETE FROM {table}")
            await db.run(c, "UPDATE zones SET last_checked_at = NULL, weather_down_since = NULL")
    elif await db.scalar("SELECT COUNT(*) FROM workers WHERE is_sample"):
        return False
    await _fill(random.Random(481), clock.utcnow())
    return True


async def _fill(rng: random.Random, now: datetime) -> None:
    uid = lambda: str(uuid.UUID(int=rng.getrandbits(128), version=4))
    today = clock.ist_today(now)
    plans = {r["code"]: r for r in await db.fetch("SELECT * FROM plans")}
    workers, pins, days, policies, premiums = [], [], [], [], []
    for i in range(WORKERS):
        zone = ZONES[i % len(ZONES)]
        wid = uid()
        base = CITY_BASELINE[zone[2]] * rng.uniform(0.8, 1.25)
        shift = rng.choices(("day", "morning", "night", "flexible"), (50, 20, 20, 10))[0]
        plan = plans[rng.choices(("basic", "plus", "pro"), (45, 35, 20))[0]]
        workers.append(dict(id=wid, phone=f"+91{i + 1:010d}", name=f"{rng.choice(FIRST)} {rng.choice(LAST)}",
                            platform=rng.choice(("zomato", "swiggy")), shift=shift,
                            language={"Bengaluru": "kn", "Chennai": "ta"}.get(zone[2], "hi") if rng.random() < .6 else "en",
                            upi=f"sample{i + 1}@demoupi", mask=f"XXXXXXXX{rng.randint(1000, 9999)}",
                            score=round(rng.triangular(55, 98, 84), 1), device=f"sample-device-{i + 1}",
                            created=now - timedelta(days=rng.randint(70, 240)), base=base, plan=plan, zone=zone))
        same_city = [z for z in ZONES if z[2] == zone[2] and z is not zone]
        for pos, z in enumerate([zone, *rng.sample(same_city, rng.randint(0, 1))], 1):
            pins.append(dict(w=wid, p=z[0], pos=pos))
        for d in range(1, WEEKS * 7 + 1):
            if rng.random() < 0.87:
                days.append(dict(w=wid, d=today - timedelta(days=d), a=round(base * rng.gauss(1, 0.12), 2)))
        first = now - timedelta(days=rng.uniform(2, 6))
        for week in range(WEEKS + 1):
            start = first - timedelta(days=7 * week)
            pid = uid()
            price = round(plan["weekly_price"] * rng.uniform(0.78, 1.0))
            policies.append(dict(i=pid, w=wid, p=plan["code"], ws=clock.ist_today(start), pct=plan["coverage_pct"],
                                 a=price, s="active" if week == 0 else "expired", f=start, u=start + timedelta(days=7)))
            premiums.append(dict(i=uid(), p=pid, a=price, r=f"SEED-{pid[:18]}", t=start - timedelta(days=1)))
    events, claims, payouts, transfers, flags, scores = _history(rng, uid, now, workers, policies,
                                                               0.55 * sum(p["a"] for p in premiums))
    async with db.tx() as c:
        await db.run_many(c, "INSERT INTO workers (id, phone, name, platform, shift, language, upi_id, id_masked, gig_score, "
                             "device_id, is_sample, created_at) VALUES (:id, :phone, :name, :platform, :shift, :language, "
                             ":upi, :mask, :score, :device, TRUE, :created)",
                          [{k: v for k, v in w.items() if k not in ("base", "plan", "zone")} for w in workers])
        await db.run_many(c, "INSERT INTO worker_pincodes VALUES (:w, :p, :pos)", pins)
        await db.run_many(c, "INSERT INTO work_days VALUES (:w, :d, :a)", days)
        await db.run_many(c, "INSERT INTO policies (id, worker_id, plan_code, week_start, coverage_pct, premium, status, "
                             "covers_from, covers_until, created_at) VALUES (:i, :w, :p, :ws, :pct, :a, :s, :f, :u, :f)", policies)
        await db.run_many(c, "INSERT INTO premium_payments VALUES (:i, :p, :a, :r, :t)", premiums)
        await db.run_many(c, "INSERT INTO dci_events (id, pincode, cause, peak_score, started_at, ended_at, last_checked_at, "
                             "is_simulated) VALUES (:id, :p, :cause, :s, :a, :b, :b, TRUE)", events)
        await db.run_many(c, "INSERT INTO claims (id, worker_id, event_id, policy_id, claim_date, status, lost_minutes, "
                             "shift_minutes, baseline, multiplier, multiplier_source, loss_amount, limit_amount, amount, "
                             "fraud_score, fraud_source, reasons, created_at, assessed_at, review_due_at) VALUES (:i, :w, :e, :p, :d, :st, "
                             ":lost, :shift, :base, :m, 'model', :loss, :lim, :a, :f, 'model', :why, :t, :done, :due)", claims)
        await db.run_many(c, "INSERT INTO payouts (id, claim_id, part, amount, upi_id, status, gateway, gateway_ref, attempts, "
                             "created_at, updated_at, paid_at) VALUES (:i, :c, :part, :a, :u, 'paid', 'mock', :r, 1, :t, :p, :p)", payouts)
        await db.run_many(c, "INSERT INTO mock_transfers VALUES (:i, :r, :u, :a, :p)", transfers)
        await db.run_many(c, "INSERT INTO fraud_flags (worker_id, claim_id, rule, severity, detail, created_at) "
                             "VALUES (:w, :c, :rule, :s, :d, :t)", flags)
        await db.run_many(c, "INSERT INTO dci_logs (pincode, score, severity, weather, aqi, heat, social, platform, "
                             "official_alert, signals_used, is_simulated, detail, created_at) VALUES (:p, :s, :sev, :w, :a, :h, "
                             ":so, :pl, :o, 5, TRUE, '{}', :t)", scores)


def _history(rng, uid, now, workers, policies, budget):
    """Past storms, with claims that follow the live payout formula."""
    by_worker = {}
    for p in policies:
        by_worker.setdefault(p["w"], []).append(p)
    events, claims, payouts, transfers, flags = [], [], [], [], []
    spent, today, used = 0.0, clock.ist_today(now), set()
    while spent < budget and len(events) < 150:
        zone, day = rng.choice(ZONES), today - timedelta(days=rng.randint(2, WEEKS * 7 - 2))
        if (zone[2], day) in used:
            continue
        used.add((zone[2], day))
        hours = rng.choice((2, 3, 3, 4))
        start = clock.to_utc(datetime.combine(day, time(rng.choice((10, 12, 14, 18, 19)))))
        end = start + timedelta(hours=hours)
        event = dict(id=len(events) + 1, p=zone[0], cause=rng.choices(("weather", "heat", "aqi", "social"), (6, 2, 1, 1))[0],
                     s=rng.randint(68, 97), a=start, b=end)
        events.append(event)
        for w in (w for w in workers if w["zone"] is zone):
            begin, length = SHIFTS[w["shift"]]
            s0 = clock.to_utc(datetime.combine(day, time(begin)))
            midnight = clock.ist_day_bounds(day)[1]
            lost = int((min(end, s0 + timedelta(hours=length), midnight) - max(start, s0)).total_seconds() // 60)
            policy = next((p for p in by_worker[w["id"]] if p["f"] <= start < p["u"]), None)
            if lost <= 0 or policy is None:
                continue
            base, mult = round(w["base"], 2), round(rng.uniform(1.0, 1.35), 3)
            loss, limit = round(base * lost / (length * 60) * mult, 2), round(base * policy["pct"] / 100, 2)
            amount = round(min(loss, limit), 2)
            roll = rng.random()
            status = "blocked" if roll < .015 else "review" if roll < .04 else "approved"
            fraud = rng.uniform(*{"blocked": (.75, .95), "review": (.35, .65), "approved": (.02, .28)}[status])
            claim_id = uid()
            # A review is always settled within 48 hours, so only very recent ones can still be waiting.
            done = end + timedelta(minutes=10)
            reviewed = status == "review"
            if reviewed and done + timedelta(hours=48) <= now:
                status = "approved"
            reason = {"blocked": "The same device was used by several accounts",
                      "review": "Location readings didn't match the affected area"}.get("review" if reviewed else status)
            claims.append(dict(i=claim_id, w=w["id"], e=event["id"], p=policy["i"], d=day, st=status, lost=lost,
                               shift=length * 60, base=base, m=mult, loss=loss, lim=limit,
                               a=0 if status == "blocked" else amount, f=round(fraud, 4),
                               why=[reason] if reason else [], t=start, done=done, due=done + timedelta(hours=48) if status == "review" else None))
            if reason:
                flags.append(dict(w=w["id"], c=claim_id, rule="shared_device" if status == "blocked" else "zone_mismatch",
                                  s="block" if status == "blocked" else "review", d=reason, t=end))
            if status == "blocked":
                continue
            # A reviewed claim is paid in two halves.
            half = round(amount / 2, 2)
            parts = [("main", half if reviewed else amount, timedelta(seconds=rng.randint(2, 90)))]
            if reviewed and status == "approved":
                parts.append(("balance", round(amount - half, 2), timedelta(hours=rng.randint(3, 40))))
            for part, pay, after in parts:
                pid, ref, approved = uid(), f"MOCK-SEED-{len(payouts) + 1:06d}", done if part == "main" else done + after
                paid = done + after if part == "main" else approved + timedelta(seconds=rng.randint(2, 90))
                payouts.append(dict(i=pid, c=claim_id, part=part, a=pay, u=w["upi"], r=ref, t=approved, p=paid))
                transfers.append(dict(i=pid, r=ref, u=w["upi"], a=pay, p=paid))
                spent += pay
    return events, claims, payouts, transfers, flags, _scores(rng, now, events)


def _scores(rng, now, events):
    from services.dci_engine import get_severity_tier
    rows = []
    for zone in ZONES:
        mine = [e for e in events if e["p"] == zone[0]]
        for step in range(30 * 8):  # every three hours for 30 days
            t = now - timedelta(hours=3 * step + 1)
            event = next((e for e in mine if e["a"] <= t < e["b"]), None)
            score = event["s"] if event else int(rng.triangular(0, 45, 12))
            high = 100 if event else 0
            rows.append(dict(p=zone[0], s=score, sev=get_severity_tier(score), o=bool(event), t=t,
                             w=high if event and event["cause"] == "weather" else rng.choice((0, 0, 0, 40)),
                             a=high if event and event["cause"] == "aqi" else rng.choice((0, 40)),
                             h=high if event and event["cause"] == "heat" else 0,
                             so=high if event and event["cause"] == "social" else 0, pl=high // 2))
    return rows


async def _main():
    from db import migrate
    await migrate.run()
    added = await run(reset="--reset" in sys.argv)
    print("Demo data loaded" if added else "Demo data was already there")
    await db.dispose()


if __name__ == "__main__":
    asyncio.run(_main())
