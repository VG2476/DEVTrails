"""Detection, claims, assessment and payment, on a real database with a clock we control."""
import asyncio
from datetime import date, datetime, timedelta

import pytest

import cache
import db
from queueing import jobs
from services import claims, events, payouts, policies
from tests import factories as f
from utils import clock

NOON = datetime(2026, 12, 30, 14, 0)  # a Wednesday, 2 PM Indian time
STORM = dict(scores=dict(weather=100, aqi=40, heat=0, social=0, platform=80), official_alert=True, weather_ok=True, detail={})
CLEAR = dict(scores=dict(weather=0, aqi=40, heat=0, social=0, platform=0), official_alert=False, weather_ok=True, detail={})
DOWN = dict(scores=dict(weather=None, aqi=40, heat=None, social=0, platform=None), official_alert=False, weather_ok=False, detail={})


def at(hours=0, minutes=0, base=NOON):
    now = clock.to_utc(base + timedelta(hours=hours, minutes=minutes))
    clock.set_fixed(now)
    return now


async def check(reading, hours=0, minutes=0, base=NOON, pin=f.PIN):
    await events.process_zone(pin, reading, at(hours, minutes, base))


async def storm(hours=2, base=NOON, pin=f.PIN):
    for m in range(0, int(hours * 60), 15):
        await check(STORM, 0, m, base, pin)
    await check(CLEAR, hours, 0, base, pin)
    await check(CLEAR, hours, 5, base, pin)
    await jobs.drain()


async def insured(plan="basic", earns=1000, pings=True, **over):
    at()
    w = await f.worker(**over)
    await f.policy(w["id"], plan)
    await f.earnings(w["id"], earns)
    if pings:
        await locate(w["id"])
    return w


async def locate(worker_id, lat=12.9352, lng=77.6245, minutes=range(-30, 130, 20), base=NOON, mocked=False):
    for m in minutes:
        await db.write("INSERT INTO telemetry_pings (worker_id, lat, lng, pincode, is_mocked, created_at) "
                       "VALUES (:w, :a, :b, :p, :k, :t)", w=worker_id, a=lat, b=lng, p=f.PIN, k=mocked,
                       t=clock.to_utc(base + timedelta(minutes=m)))


@pytest.fixture(autouse=True)
def plain_multiplier(monkeypatch):
    from ml import models
    monkeypatch.setattr(models, "payout_multiplier", lambda **k: (1.3, "model"))


async def paid():
    return await db.fetch("SELECT c.worker_id, c.status, p.part, p.amount FROM payouts p JOIN claims c ON c.id = p.claim_id "
                          "WHERE p.status = 'paid'")


async def test_a_storm_pays_the_hand_checked_amount_once():
    # Day shift is 12 h: 1000 x 120/720 x 1.3 = 216.67, under the 400 limit.
    w = await insured()
    await storm()
    rows = await paid()
    assert [(r["worker_id"], r["amount"]) for r in rows] == [(w["id"], 216.67)]
    assert await db.scalar("SELECT COUNT(*) FROM mock_transfers") == 1
    kinds = {r["kind"] for r in await db.fetch("SELECT kind FROM messages WHERE worker_id = :w", w=w["id"])}
    assert {"disruption_alert", "payout_sent"} <= kinds


async def test_event_closes_after_two_low_checks_and_ends_at_the_first():
    await insured()
    await check(STORM)
    await check(CLEAR, 0, 15)
    assert await db.scalar("SELECT ended_at FROM dci_events") is None
    await check(CLEAR, 0, 20)
    assert await db.scalar("SELECT ended_at FROM dci_events") == clock.to_utc(NOON + timedelta(minutes=15))


async def test_a_brief_dip_does_not_split_the_event():
    await insured()
    for m, r in ((0, STORM), (15, CLEAR), (20, STORM), (40, STORM)):
        await check(r, 0, m)
    assert await db.scalar("SELECT COUNT(*) FROM dci_events") == 1
    assert await db.scalar("SELECT low_checks FROM dci_events") == 0


async def test_repeating_a_check_changes_nothing():
    await insured()
    await check(STORM)
    await asyncio.gather(*(events.process_zone(f.PIN, STORM, clock.utcnow()) for _ in range(5)))
    assert await db.scalar("SELECT COUNT(*) FROM dci_events") == 1
    assert await db.scalar("SELECT COUNT(*) FROM claims") == 1


@pytest.mark.parametrize("why,change", [
    ("cover starts tomorrow", "UPDATE policies SET covers_from = :n + INTERVAL 1 HOUR"),
    ("cover started after the storm did", "UPDATE policies SET covers_from = :n + INTERVAL 1 SECOND"),
    ("not paid", "UPDATE policies SET status = 'unpaid'"),
    ("cover ended beyond the 12-hour grace", "UPDATE policies SET covers_until = :n - INTERVAL 13 HOUR"),
    ("suspended", "UPDATE workers SET status = 'suspended'"),
    ("held for review", "UPDATE workers SET status = 'held'"),
    ("off shift", "UPDATE workers SET shift = 'night'"),
    ("seen in another area", "UPDATE telemetry_pings SET pincode = '560102'"),
])
async def test_who_does_not_get_a_claim(why, change):
    await insured()
    await db.write(change, n=clock.utcnow())
    await check(STORM)
    assert await db.scalar("SELECT COUNT(*) FROM claims") == 0, why


async def test_cover_continues_through_the_12_hour_grace_period():
    await insured()
    await db.write("UPDATE policies SET covers_until = :n - INTERVAL 11 HOUR", n=clock.utcnow())
    await check(STORM)
    assert await db.scalar("SELECT COUNT(*) FROM claims") == 1


async def test_live_location_decides_the_area():
    w = await insured(pincodes=("560102",))  # registered elsewhere, but working in 560034
    await f.zone(f.PIN)
    await check(STORM)
    assert await db.scalar("SELECT worker_id FROM claims") == w["id"]


async def test_second_storm_within_four_hours_is_not_a_second_claim():
    await insured()
    await storm(1)
    await storm(1, NOON + timedelta(hours=2))
    assert await db.scalar("SELECT COUNT(*) FROM claims") == 1


async def test_a_days_total_stops_at_one_daily_baseline():
    morning = datetime(2026, 12, 30, 9, 0)
    w = await insured("pro", 1000)  # 70% limit: two full claims would be 1400
    await locate(w["id"], base=morning)
    await storm(4, morning)
    await locate(w["id"], base=morning + timedelta(hours=6), minutes=range(0, 300, 20))
    await db.write("UPDATE claims SET amount = 700, limit_amount = 700")
    await db.write("UPDATE claims SET status = 'approved'")
    from ml import models
    models.payout_multiplier = lambda **k: (5.0, "model")
    await storm(5, morning + timedelta(hours=6))
    amounts = [r["amount"] for r in await db.fetch("SELECT amount FROM claims ORDER BY created_at")]
    assert amounts == [700, 300]


async def test_storm_across_midnight_makes_one_claim_per_day():
    late = datetime(2026, 12, 30, 23, 0)
    w = await insured(shift="night")
    await locate(w["id"], base=late, minutes=range(-20, 130, 20))
    await storm(2, late)
    rows = await db.fetch("SELECT claim_date, lost_minutes FROM claims ORDER BY claim_date")
    assert [(r["claim_date"], r["lost_minutes"]) for r in rows] == [(date(2026, 12, 30), 60), (date(2026, 12, 31), 60)]


async def test_yesterdays_claims_are_assessed_even_if_the_storm_goes_on():
    late = datetime(2026, 12, 30, 23, 0)
    w = await insured(shift="night")
    await locate(w["id"], base=late)
    for m in range(0, 75, 15):
        await check(STORM, 0, m, late)
    await claims.sweep_finished_days(at(1, 10, late))
    await jobs.drain()
    rows = await db.fetch("SELECT status, lost_minutes FROM claims ORDER BY claim_date")
    assert [(r["status"], r["lost_minutes"]) for r in rows] == [("approved", 60), ("open", None)]


async def test_scheduled_strike_is_not_covered_but_rain_that_day_is():
    await insured()
    day = clock.ist_today()
    await db.write("INSERT INTO calendar_events (kind, name, city, start_date, end_date) "
                   "VALUES ('scheduled', 'Announced strike', 'Bengaluru', :d, :d)", d=day)
    strike = dict(scores=dict(weather=0, aqi=0, heat=0, social=100, platform=None), official_alert=True,
                  alert_cause="social", weather_ok=True, detail={})
    await check(strike)
    assert await db.scalar("SELECT excluded_reason FROM dci_events") == "Scheduled in advance: Announced strike"
    assert await db.scalar("SELECT COUNT(*) FROM claims") == 0
    await check(CLEAR, 1); await check(CLEAR, 1, 5)
    await check(STORM, 2)
    assert await db.scalar("SELECT COUNT(*) FROM claims") == 1


async def test_very_heavy_rain_pays_without_any_other_signal_even_on_a_strike_day():
    w = await insured()
    await db.write("INSERT INTO calendar_events (kind, name, city, start_date, end_date) "
                   "VALUES ('scheduled', 'Announced strike', 'Bengaluru', :d, :d)", d=clock.ist_today())
    calm = dict(weather=0, aqi=0, heat=0, social=100, platform=None)
    await db.write("INSERT INTO app_settings VALUES ('trigger_score', CAST('70' AS JSON), :t)", t=clock.utcnow())
    await cache.drop("settings")
    await check(dict(scores=calm, official_alert=False, very_heavy_rain=False, weather_ok=True, detail={}))
    assert await db.scalar("SELECT COUNT(*) FROM dci_events") == 0
    for m in range(5, 65, 15):
        await check(dict(scores=calm, official_alert=False, very_heavy_rain=True, weather_ok=True, detail={}), 0, m)
    event = await db.one("SELECT cause, peak_score, excluded_reason FROM dci_events")
    assert (event["cause"], event["peak_score"], event["excluded_reason"]) == ("weather", 70, None)
    await check(CLEAR, 1, 5); await check(CLEAR, 1, 10)
    await jobs.drain()
    assert [r["worker_id"] for r in await paid()] == [w["id"]]


async def test_weather_outage_over_30_minutes_pays_half():
    await insured()
    for m in range(0, 126, 5):
        await check(DOWN, 0, m)
    assert await db.scalar("SELECT kind FROM dci_events") == "outage"
    await check(CLEAR, 2, 10); await check(CLEAR, 2, 15)
    await jobs.drain()
    row = (await paid())[0]
    # Outage counted from the first failed check: 130 minutes; 1000 x 130/720 x 1.0 / 2
    assert row["amount"] == 90.28


async def test_switching_the_server_off_is_not_a_weather_outage():
    await insured()
    await check(DOWN)
    await check(DOWN, 5)
    assert await db.scalar("SELECT COUNT(*) FROM dci_events") == 0


async def test_storm_open_when_the_server_stopped_ends_at_the_last_check():
    await insured()
    for m in (0, 15, 30):
        await check(STORM, 0, m)
    await check(CLEAR, 9)
    assert await db.scalar("SELECT ended_at FROM dci_events") == clock.to_utc(NOON + timedelta(minutes=30))


async def test_no_location_data_is_reviewed_not_blocked():
    await insured(pings=False)
    await storm()
    row = (await paid())[0]
    assert row["status"] == "review" and row["amount"] == 108.34  # half now


async def test_unreviewed_claims_are_released_after_48_hours():
    await insured(pings=False)
    await storm()
    await claims.release_due_reviews(at(47)); await jobs.drain()
    assert len(await paid()) == 1
    await claims.release_due_reviews(at(51)); await jobs.drain()
    assert sorted(r["amount"] for r in await paid()) == [108.33, 108.34]


async def test_rejecting_a_review_pays_nothing_more_and_an_appeal_can_reverse_it():
    w = await insured(pings=False)
    await storm()
    cid = await db.scalar("SELECT id FROM claims")
    await claims.decide_review(cid, approve=False, actor="admin")
    await claims.release_due_reviews(at(60)); await jobs.drain()
    assert len(await paid()) == 1
    at(5)
    appeal = await claims.open_appeal(w["id"], "I was working")
    await claims.decide_appeal(appeal, accept=True, actor="admin")
    await jobs.drain()
    assert sum(r["amount"] for r in await paid()) == pytest.approx(216.67)


async def test_fake_gps_is_blocked_and_the_worker_is_told():
    w = await insured(pings=False)
    await locate(w["id"], mocked=True)
    await storm()
    assert await db.scalar("SELECT status FROM claims") == "blocked"
    assert await paid() == []
    assert await db.scalar("SELECT COUNT(*) FROM messages WHERE kind = 'claim_blocked'") == 1


async def test_two_family_members_are_reviewed_and_three_accounts_on_one_phone_are_blocked():
    a = await insured(device_id="shared"); await insured(device_id="shared")
    await storm()
    assert {r["status"] for r in await db.fetch("SELECT status FROM claims")} == {"review"}
    await insured(device_id="shared")
    tomorrow = NOON + timedelta(days=1)
    for r in await db.fetch("SELECT id FROM workers"):
        await locate(r["id"], base=tomorrow)
    await storm(2, tomorrow)
    assert {r["status"] for r in await db.fetch("SELECT status FROM claims WHERE claim_date = :d", d=tomorrow.date())} == {"blocked"}


HOME, MUMBAI = (12.9352, 77.6245), (19.07, 72.87)


async def track(worker_id, places, every=10):
    for i, (lat, lng) in enumerate(places):
        await locate(worker_id, lat, lng, minutes=[-30 + i * every])
        if (lat, lng) == MUMBAI:
            await db.write("UPDATE telemetry_pings SET pincode = NULL WHERE lat = :a", a=lat)


@pytest.mark.parametrize("why,places,expected", [
    ("steady", [HOME] * 9, "approved"),
    ("one wrong reading in the middle", [HOME] * 4 + [MUMBAI] + [HOME] * 4, "review"),
    ("one wrong reading at the start", [MUMBAI] + [HOME] * 8, "review"),
    ("jumping back and forth", [HOME, MUMBAI] * 4 + [HOME], "blocked"),
])
async def test_one_wrong_gps_reading_is_looked_at_but_never_blocks(why, places, expected):
    w = await insured(pings=False)
    await track(w["id"], places)
    await storm()
    assert await db.scalar("SELECT status FROM claims") == expected, why


async def test_accounts_paid_into_one_upi_id_are_noticed():
    a = await insured(upi_id="one@upi"); await insured(upi_id="ONE@upi")
    await storm()
    assert {r["status"] for r in await db.fetch("SELECT status FROM claims")} == {"review"}
    await insured(upi_id="one@upi")
    tomorrow = NOON + timedelta(days=1)
    for r in await db.fetch("SELECT id FROM workers"):
        await locate(r["id"], base=tomorrow)
    await storm(2, tomorrow)
    assert {r["status"] for r in await db.fetch("SELECT status FROM claims WHERE claim_date = :d", d=tomorrow.date())} == {"blocked"}
    assert "UPI" in await db.scalar("SELECT detail FROM fraud_flags WHERE worker_id = :w AND severity = 'block'", w=a["id"])


@pytest.mark.parametrize("pings,expected", [(True, "review"), ("elsewhere", "blocked")])
async def test_the_model_alone_never_refuses_money_but_can_with_a_second_sign(monkeypatch, pings, expected):
    from ml import models
    monkeypatch.setattr(models, "fraud_score", lambda row: 0.95)
    w = await insured(pings=pings is True)
    if pings == "elsewhere":
        await locate(w["id"])
        await db.write("UPDATE telemetry_pings SET pincode = '560102' WHERE created_at < :n", n=clock.to_utc(NOON - timedelta(minutes=1)))
        await db.write("UPDATE telemetry_pings SET pincode = '560102' WHERE created_at > :n", n=clock.to_utc(NOON + timedelta(minutes=20)))
        await locate(w["id"], minutes=[-1])
    await storm()
    assert await db.scalar("SELECT status FROM claims") == expected


async def test_the_same_payment_job_delivered_many_times_pays_once():
    await insured()
    await storm()
    pid = await db.scalar("SELECT id FROM payouts")
    await db.write("UPDATE payouts SET status = 'queued'")
    await asyncio.gather(*(payouts.send(pid) for _ in range(6)))
    assert await db.scalar("SELECT COUNT(*) FROM mock_transfers") == 1
    assert len(await paid()) == 1


async def test_gateway_timeout_is_looked_up_not_paid_again():
    await insured(upi_id="ravi@timeout")
    await storm()
    assert await db.scalar("SELECT status FROM payouts") == "sending"
    at(2, 20)
    await jobs.drain()
    assert await db.scalar("SELECT status FROM payouts") == "paid"
    assert await db.scalar("SELECT COUNT(*) FROM mock_transfers") == 1


async def test_bad_upi_is_tried_three_times_held_then_fixed_by_the_worker():
    w = await insured(upi_id="ravi@fail")
    await storm()
    for minutes in (45, 90):
        at(2, 5 + minutes); await jobs.drain()
    row = await db.one("SELECT status, attempts FROM payouts")
    assert (row["status"], row["attempts"]) == ("on_hold", 3)
    assert await db.scalar("SELECT COUNT(*) FROM messages WHERE kind = 'upi_failed'") == 1
    await payouts.new_upi(w["id"], "ravi@okbank")
    await jobs.drain()
    assert await db.scalar("SELECT status FROM payouts") == "paid"


async def test_held_payout_lapses_after_48_hours():
    await insured(upi_id="ravi@fail")
    await storm()
    for minutes in (45, 90):
        at(2, 5 + minutes); await jobs.drain()
    await payouts.lapse_expired(at(60))
    assert await db.scalar("SELECT status FROM payouts") == "lapsed"


async def test_festival_week_is_left_out_of_the_baseline():
    w = await insured(earns=1000)
    from services import baseline
    normal = await baseline.for_worker(w["id"], clock.ist_today())
    for i in range(1, 15):
        await db.write("UPDATE work_days SET earnings = 5000 WHERE worker_id = :w AND work_date = :d",
                       w=w["id"], d=clock.ist_today() - timedelta(days=i))
    for i in (3, 10):
        d = clock.ist_today() - timedelta(days=i)
        await db.write("INSERT INTO calendar_events (kind, name, start_date, end_date) VALUES ('festival', :n, :d, :d)", n=f"f{i}", d=d)
    assert normal == 1000
    assert await baseline.for_worker(w["id"], clock.ist_today()) in (1000, 1000.0)


async def test_joining_covers_from_24_hours_and_renewing_leaves_no_gap():
    at()
    w = await f.worker()
    first = await policies.buy(w["id"], "plus")
    assert first["covers_from"] == clock.utcnow() + timedelta(hours=24)
    second = await policies.buy(w["id"], "pro")  # a plan change starts next week
    assert second["covers_from"] == first["covers_until"] and second["plan_code"] == "pro"
    with pytest.raises(policies.PolicyError):
        await policies.buy(w["id"], "pro")


async def test_two_reminders_then_cover_ends():
    at()
    w = await f.worker()
    p = await policies.buy(w["id"], "basic")
    end = clock.to_ist(p["covers_until"])
    for h in (-23, -22, 1, 2):
        await policies.run_reminders(at(h, base=end))
    await jobs.drain()
    assert await db.scalar("SELECT COUNT(*) FROM messages WHERE kind = 'renewal_reminder'") == 2
    await policies.run_reminders(at(13, base=end))
    assert await db.scalar("SELECT status FROM policies") == "expired"


async def test_1000_claims_are_created_within_10_seconds():
    at()
    await f.zone()
    now = clock.utcnow()
    async with db.tx() as c:
        ids = [f"{i:036d}" for i in range(1000)]
        await db.run_many(c, "INSERT INTO workers (id, phone, name, platform, shift, upi_id, id_masked, created_at) VALUES "
                             "(:i, :p, 'W', 'zomato', 'day', 'a@upi', 'X', :n)", [dict(i=i, p="+" + i[-12:], n=now) for i in ids])
        await db.run_many(c, "INSERT INTO worker_pincodes VALUES (:i, :z, 1)", [dict(i=i, z=f.PIN) for i in ids])
        await db.run_many(c, "INSERT INTO policies (id, worker_id, plan_code, week_start, coverage_pct, premium, status, covers_from, "
                             "covers_until, created_at) VALUES (:i, :i, 'basic', :d, 40, 69, 'active', :a, :b, :a)",
                          [dict(i=i, d=now.date(), a=now - timedelta(days=1), b=now + timedelta(days=5)) for i in ids])
    began = asyncio.get_running_loop().time()
    await check(STORM)
    assert asyncio.get_running_loop().time() - began < 10
    assert await db.scalar("SELECT COUNT(*) FROM claims") == 1000
