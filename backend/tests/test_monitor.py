"""The monitoring page must show real work only, and say plainly when something is wrong."""
from datetime import datetime, timedelta

import httpx
import pytest

import db
from main import app
from queueing import jobs
from services import monitor
from tests import factories as f
from tests.test_api import api, login  # noqa: F401  (api is a fixture)
from utils import clock, errors

WELL = dict(redis=True, live_signals=True, last_check_minutes=2, weather_down=0, models=True, standby=dict(up=True, seconds_behind=0.1),
            workers=2, schedulers=2, in_charge=True, oldest_wait=0.2, failed=0, stuck=0, errors=0)


def found(**change):
    return [(p["level"], p["text"]) for p in monitor.problems(WELL | change)]


def test_nothing_is_wrong_when_everything_works():
    assert found() == []
    assert found(standby=None) == []  # a standby copy is optional
    assert found(live_signals=False, last_check_minutes=None) == []  # live checks are switched off on purpose


@pytest.mark.parametrize("change, level, words", [
    (dict(workers=0), "bad", "No worker"), (dict(schedulers=0, in_charge=False), "bad", "No scheduler"), (dict(in_charge=False), "warn", "in charge"),
    (dict(last_check_minutes=16), "bad", "16 minutes"), (dict(last_check_minutes=None), "bad", "never"),
    (dict(oldest_wait=61), "warn", "1 minute"), (dict(oldest_wait=301), "bad", "5 minutes"),
    (dict(failed=1), "bad", "1 job"), (dict(failed=2), "bad", "2 jobs"), (dict(stuck=3), "bad", "3 payouts"),
    (dict(redis=False), "warn", "Redis"), (dict(standby=dict(up=False, seconds_behind=None)), "warn", "standby"),
    (dict(standby=dict(up=True, seconds_behind=61)), "warn", "behind"), (dict(models=False), "warn", "model"),
    (dict(weather_down=4), "warn", "4 areas"), (dict(errors=5), "warn", "5 unexpected errors")])
def test_each_fault_is_named(change, level, words):
    (seen, text), = found(**change)
    assert seen == level and words in text


def test_the_worst_problem_comes_first():
    assert [level for level, _ in found(redis=False, workers=0, errors=1, failed=1)] == ["bad", "bad", "warn", "warn"]


async def test_a_dead_main_database_is_the_only_thing_reported(monkeypatch):
    async def down():
        return False
    monkeypatch.setattr(monitor, "mysql_up", down)
    seen = await monitor.overview()
    assert seen["status"] == "bad" and [p["text"][:26] for p in seen["problems"]] == ["The main database is down."]


async def payout(seconds, ago=timedelta(minutes=5), by_queue=True, status="paid"):
    now = clock.utcnow() - ago
    w = await f.worker()
    c = await f.claim(w["id"], await f.event(ended=clock.utcnow()), await f.policy(w["id"]), status="approved", amount=100)
    pid = await db.scalar("SELECT UUID()")
    await db.write("INSERT INTO payouts (id, claim_id, amount, upi_id, status, gateway_ref, created_at, updated_at, paid_at) "
                   "VALUES (:i, :c, 100, 'a@upi', :s, :r, :a, :b, :p)", i=pid, c=c, s=status, r=pid if status == "paid" else None,
                   a=now - timedelta(seconds=seconds), b=now if status == "paid" else now - timedelta(seconds=seconds), p=now if status == "paid" else None)
    if by_queue:
        async with db.tx() as tx:
            await jobs.enqueue(tx, "payouts", "payouts.send", {"payout_id": pid}, key=f"pay:{pid}")
        await db.write("UPDATE outbox SET status = 'done'")


async def test_payout_speed_counts_only_payouts_the_queue_sent():
    await f.zone()
    for s in (1, 2, 3, 40):
        await payout(s)
    await payout(9999, by_queue=False)  # made-up demo history
    await payout(500, ago=timedelta(hours=25))
    speed = (await monitor.numbers())["payouts"]
    assert (speed["count"], speed["typical"], speed["slow"]) == (4, 2, 40)
    assert sum(h["count"] for h in speed["hours"]) == 4 and len(speed["hours"]) == 24


async def test_the_hours_are_clock_hours_in_india_and_end_with_this_one():
    clock.set_fixed(clock.to_utc(datetime(2026, 12, 31, 14, 20)))
    await f.zone()
    await payout(1, ago=timedelta(minutes=5)); await payout(1, ago=timedelta(minutes=21))
    hours = (await monitor.numbers())["payouts"]["hours"]
    assert [(h["at"], h["count"]) for h in hours[-2:]] == [("2026-12-31T07:30:00.000Z", 1), ("2026-12-31T08:30:00.000Z", 1)]


async def test_with_no_payouts_there_is_no_speed_to_show():
    speed = (await monitor.numbers())["payouts"]
    assert (speed["count"], speed["typical"], speed["slow"]) == (0, None, None)


async def test_queues_show_what_is_ready_late_and_failed():
    now = clock.utcnow()
    async with db.tx() as c:
        for n in range(3):
            await jobs.enqueue(c, "messages", "x", {}, key=f"m{n}")
        await jobs.enqueue(c, "claims", "x", {}, key="later", delay=timedelta(hours=1))
    await db.write("UPDATE outbox SET available_at = :t WHERE dedupe_key = 'm0'", t=now - timedelta(seconds=90))
    await db.write("UPDATE outbox SET status = 'dead' WHERE dedupe_key = 'm1'")
    queues = {q["topic"]: q for q in (await monitor.numbers())["queues"]}
    assert set(queues) == set(jobs.TOPICS)
    assert (queues["messages"]["waiting"], queues["messages"]["failed"]) == (2, 1) and 89 < queues["messages"]["oldest"] < 100
    assert (queues["claims"]["waiting"], queues["claims"]["later"], queues["claims"]["oldest"]) == (0, 1, 0)


async def test_a_payout_not_sent_within_five_minutes_is_stuck_but_a_planned_retry_is_not():
    await f.zone()
    await payout(400, ago=timedelta(), status="queued")
    await payout(400, ago=timedelta(), status="retrying")
    await payout(10, ago=timedelta(), status="queued")
    assert (await monitor.numbers())["stuck"] == 1


async def test_repeats_of_an_error_are_counted_in_one_row_without_its_message():
    for _ in range(3):
        await errors.note("job", "payouts.send", ValueError("secret: +919999999999"))
    await errors.note("job", "payouts.send", KeyError("x"))
    rows = await db.fetch("SELECT * FROM error_log ORDER BY times DESC")
    assert [(r["error"], r["times"]) for r in rows] == [("ValueError", 3), ("KeyError", 1)]
    assert "9999" not in str(rows)


async def test_noting_an_error_never_causes_another(monkeypatch):
    monkeypatch.setattr(db, "_primary", db.make_engine("127.0.0.1"))
    await errors.note("api", "GET /x", ValueError())


async def test_a_failed_job_and_a_crashed_request_are_both_recorded(api, monkeypatch):
    @jobs.handler("test.crash")
    async def crash(payload):
        raise ValueError("no")
    async with db.tx() as c:
        await jobs.enqueue(c, "claims", "test.crash", {})
    await jobs.run_from_mysql()

    async def broken():
        raise RuntimeError("no")
    head = await login(api)
    monkeypatch.setattr("api.insights.cache.cached", lambda *a: broken())
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app, raise_app_exceptions=False), base_url="http://test/api/v1") as client:
        assert (await client.get("/dashboard", headers=head)).status_code == 500
    rows = await db.fetch("SELECT source, place, error FROM error_log ORDER BY source")
    assert [tuple(r.values()) for r in rows] == [("api", "GET /dashboard", "RuntimeError"), ("job", "test.crash", "ValueError")]


async def test_the_page_and_the_bell_say_when_no_worker_runs(api):
    head = await login(api)
    body = (await api.get("/monitoring", headers=head)).json()
    assert body["status"] == "bad" and any("No worker" in p["text"] for p in body["problems"])
    bell = (await api.get("/notifications", headers=head)).json()
    assert any(n["kind"] == "system" and "No worker" in n["text"] for n in bell)
