"""The database itself must refuse anything that could lose or double money."""
import asyncio
import uuid
from datetime import timedelta

import pytest
from sqlalchemy.exc import IntegrityError, OperationalError

import db
from db import migrate
from tests import factories as f
from utils import clock

PAY = ("INSERT INTO payouts (id, claim_id, part, amount, upi_id, created_at, updated_at) "
       "VALUES (:i, :c, :part, :a, 'a@upi', :n, :n)")


async def a_claim():
    w = await f.worker()
    p, e = await f.policy(w["id"]), await f.event()
    return w, p, e, await f.claim(w["id"], e, p)


async def test_duplicate_claim_is_refused():
    w, p, e, _ = await a_claim()
    with pytest.raises(IntegrityError):
        await f.claim(w["id"], e, p)


async def test_same_event_on_the_next_day_is_a_second_claim():
    w, p, e, _ = await a_claim()
    await f.claim(w["id"], e, p, day=clock.ist_today() + timedelta(days=1))
    assert await db.scalar("SELECT COUNT(*) FROM claims") == 2


async def test_duplicate_payout_is_refused():
    *_, c = await a_claim()
    args = dict(c=c, a=100, n=clock.utcnow())
    await db.write(PAY, i=str(uuid.uuid4()), part="main", **args)
    await db.write(PAY, i=str(uuid.uuid4()), part="balance", **args)
    with pytest.raises(IntegrityError):
        await db.write(PAY, i=str(uuid.uuid4()), part="main", **args)


async def test_simultaneous_duplicate_claims_leave_one_row():
    w = await f.worker()
    p, e = await f.policy(w["id"]), await f.event()
    results = await asyncio.gather(*(f.claim(w["id"], e, p) for _ in range(8)), return_exceptions=True)
    assert sum(isinstance(r, str) for r in results) == 1
    assert await db.scalar("SELECT COUNT(*) FROM claims") == 1


async def test_only_one_open_event_per_pincode():
    await f.zone()
    await f.event(ended=clock.utcnow())
    await f.event()
    with pytest.raises(IntegrityError):
        await f.event()


@pytest.mark.parametrize("sql", [
    "UPDATE claims SET limit_amount = 100, amount = 101",
    "UPDATE claims SET amount = -1",
    "UPDATE workers SET gig_score = 101",
    "UPDATE dci_events SET ended_at = started_at - INTERVAL 1 HOUR",
])
async def test_impossible_values_are_refused(sql):
    await a_claim()
    with pytest.raises((IntegrityError, OperationalError)):
        await db.write(sql)


async def test_a_payout_cannot_be_marked_paid_without_a_reference():
    *_, c = await a_claim()
    await db.write(PAY, i="p1", c=c, part="main", a=5, n=clock.utcnow())
    with pytest.raises((IntegrityError, OperationalError)):
        await db.write("UPDATE payouts SET status = 'paid' WHERE id = 'p1'")


async def test_trigger_records_every_payout_status_change():
    *_, c = await a_claim()
    await db.write(PAY, i="p1", c=c, part="main", a=5, n=clock.utcnow())
    await db.write("UPDATE payouts SET status = 'sending' WHERE id = 'p1'")
    await db.write("UPDATE payouts SET attempts = 1 WHERE id = 'p1'")  # not a status change
    rows = await db.fetch("SELECT old_status, new_status FROM audit_log WHERE table_name = 'payouts' ORDER BY id")
    assert [(r["old_status"], r["new_status"]) for r in rows] == [(None, "queued"), ("queued", "sending")]


async def test_a_failed_transaction_saves_nothing():
    w = await f.worker()
    with pytest.raises(RuntimeError):
        async with db.tx() as c:
            await db.run(c, "UPDATE workers SET name = 'changed' WHERE id = :i", i=w["id"])
            raise RuntimeError("stop")
    assert await db.scalar("SELECT name FROM workers WHERE id = :i", i=w["id"]) == w["name"]


async def test_indian_languages_are_stored_exactly():
    text = "ನಮಸ್ಕಾರ வணக்கம் నమస్కారం नमस्ते 🛡️"
    w = await f.worker(name=text)
    assert await db.scalar("SELECT name FROM workers WHERE id = :i", i=w["id"]) == text


async def test_plan_prices():
    rows = await db.fetch("SELECT code, weekly_price, coverage_pct FROM plans ORDER BY weekly_price")
    assert [(r["code"], int(r["weekly_price"]), r["coverage_pct"]) for r in rows] == [
        ("basic", 69, 40), ("plus", 89, 50), ("pro", 99, 70)]


async def test_running_migrations_again_changes_nothing():
    assert await migrate.run() == []
