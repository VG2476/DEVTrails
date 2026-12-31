"""Queues, caching and locks against a real Redis, including with Redis switched off."""
import asyncio
from datetime import timedelta

import pytest

import cache
import db
from queueing import jobs, leader, streams
from utils import clock


@pytest.fixture
def ran():
    seen = []

    async def ok(payload):
        seen.append(payload["n"])

    async def bad(payload):
        seen.append("tried")
        raise RuntimeError("always fails")

    jobs.HANDLERS.update({"test.ok": ok, "test.bad": bad})
    yield seen
    for name in ("test.ok", "test.bad"):
        jobs.HANDLERS.pop(name)


@pytest.fixture
async def redis():
    await cache.client().flushdb()
    await streams.ensure_groups()
    yield cache.client()


@pytest.fixture
async def no_redis(monkeypatch):
    from redis.asyncio import Redis
    monkeypatch.setattr(cache, "_client", Redis(host="127.0.0.1", port=1, socket_connect_timeout=0.2))
    cache.reset_breaker()
    yield
    cache.reset_breaker()


async def add(name="test.ok", n=1, key=None):
    async with db.tx() as c:
        await jobs.enqueue(c, "claims", name, {"n": n}, key=key)


async def statuses():
    return [r["status"] for r in await db.fetch("SELECT status FROM outbox ORDER BY id")]


async def test_job_travels_through_redis(redis, ran):
    await add()
    assert await streams.relay() == 1
    assert await streams.consume("w1") == 1
    assert ran == [1] and await statuses() == ["done"]
    assert (await redis.xpending("gk:claims", "workers"))["pending"] == 0


async def test_same_key_is_queued_once(redis, ran):
    await add(key="a"); await add(key="a")
    assert await db.scalar("SELECT COUNT(*) FROM outbox") == 1


async def test_job_is_not_queued_if_the_transaction_fails(redis):
    with pytest.raises(RuntimeError):
        async with db.tx() as c:
            await jobs.enqueue(c, "claims", "test.ok", {"n": 1})
            raise RuntimeError
    assert await statuses() == []


async def test_a_job_delivered_twice_runs_once(redis, ran):
    await add()
    await streams.relay()
    job = await db.scalar("SELECT id FROM outbox")
    await redis.xadd("gk:claims", {"id": job})
    await asyncio.gather(streams.consume("w1"), streams.consume("w2"))
    assert ran == [1]


async def test_another_worker_finishes_a_crashed_workers_job(redis, ran):
    await add()
    await streams.relay()
    await redis.xreadgroup("workers", "crashed", {"gk:claims": ">"})  # took it, then died
    assert await streams.consume("w2") == 0
    assert await streams.take_over("w2", idle_ms=0) == 1
    assert ran == [1] and await statuses() == ["done"]


async def test_five_failures_go_to_the_dead_letter_queue(redis, ran):
    clock.set_fixed(clock.utcnow())
    await add("test.bad"); await add(n=7)
    for _ in range(6):
        await streams.relay(); await streams.consume("w1")
        clock.set_fixed(clock.utcnow() + timedelta(minutes=10))
    assert ran.count("tried") == 5 and 7 in ran  # the good job was not held up
    assert await statuses() == ["dead", "done"]
    assert await redis.xlen("gk:dead") == 1


async def test_jobs_finish_with_redis_switched_off(no_redis, ran):
    await add(); await add(n=2)
    assert await streams.relay() == 0
    assert await jobs.run_from_mysql() == 2
    assert sorted(ran) == [1, 2] and await statuses() == ["done", "done"]


async def test_redis_wiped_mid_storm_loses_nothing(redis, ran):
    clock.set_fixed(clock.utcnow())
    await add()
    await streams.relay()
    await redis.flushdb()
    clock.set_fixed(clock.utcnow() + timedelta(minutes=11))
    assert await jobs.requeue_stuck() == 1
    await streams.ensure_groups()
    await streams.relay(); await streams.consume("w1")
    assert ran == [1]


async def test_cache_reads_once_for_a_crowd(redis):
    calls = 0

    async def load():
        nonlocal calls
        calls += 1
        await asyncio.sleep(0.1)
        return {"v": 1}

    got = await asyncio.gather(*(cache.cached("k", 30, load) for _ in range(20)))
    assert calls == 1 and got == [{"v": 1}] * 20


async def test_cache_falls_back_to_the_loader_without_redis(no_redis):
    async def load():
        return 5
    assert await cache.cached("k", 30, load) == 5
    assert await cache.get("k") is None


async def test_only_one_scheduler_leads_and_the_other_takes_over(redis):
    a, b = leader.Leader("a"), leader.Leader("b")
    assert await a.lead() and not await b.lead()
    assert await a.lead()
    await redis.delete("lock:scheduler")  # what expiry does when "a" dies
    assert await b.lead() and not await a.lead()
    await a.close(); await b.close()


async def test_mysql_picks_the_scheduler_when_redis_is_off(no_redis):
    a, b = leader.Leader("a"), leader.Leader("b")
    assert await a.lead() and not await b.lead()
    await a.close()
    assert await b.lead()
    await b.close()


async def test_a_job_for_an_unknown_queue_is_set_aside_and_the_rest_still_run(redis):
    """One damaged row must never hold up everyone's payouts."""
    await db.write("INSERT INTO outbox (topic, job, payload, available_at, created_at, updated_at) VALUES ('gone', 'old.job', '{}', :n, :n, :n)", n=clock.utcnow())
    async with db.tx() as c:
        await jobs.enqueue(c, "messages", "messages.deliver", {"message_id": 0})
    assert await streams.relay() == 1
    rows = {r["topic"]: r for r in await db.fetch("SELECT topic, status, last_error FROM outbox")}
    assert rows["messages"]["status"] == "queued"
    assert rows["gone"]["status"] == "dead" and "gone" in rows["gone"]["last_error"]


async def test_nothing_changed_while_redis_was_off_comes_back_when_it_returns(redis, monkeypatch):
    """Redis keeps its data on disk, so after an outage it can hold a login that was ended or a chat step that is long past."""
    from redis.asyncio import Redis

    from services import auth
    from services.chat import state
    login = await auth._open_session("someone", "worker", "S")
    assert (await auth.verify(login["access_token"]))["id"] == "someone"
    await state.save("+919800000001", {"flow": "signup", "step": "upi"})
    await state.save("+919800000002", {"flow": "renew", "step": "pay"})
    working = cache.client()
    monkeypatch.setattr(cache, "_client", Redis(host="127.0.0.1", port=1, socket_connect_timeout=0.2))
    await auth.logout(login["refresh_token"])
    await state.save("+919800000001", {"flow": "signup", "step": "plan"})
    await state.clear("+919800000002")
    monkeypatch.setattr(cache, "_client", working)
    cache.reset_breaker()
    assert (await state.load("+919800000001"))["step"] == "plan"
    assert await state.load("+919800000002") is None
    with pytest.raises(auth.AuthError):
        await auth.verify(login["access_token"])
    with pytest.raises(auth.AuthError):
        await auth.refresh(login["refresh_token"])


async def test_after_a_redis_outage_only_the_newest_login_code_works(redis, monkeypatch):
    from redis.asyncio import Redis

    from services import auth
    await db.write("INSERT INTO workers (id, phone, name, platform, shift, language, upi_id, id_masked, status, created_at) VALUES "
                   "('w1', '+919800000003', 'W', 'zomato', 'day', 'en', 'w@upi', 'X', 'active', :n)", n=clock.utcnow())
    codes = iter((111111, 222222))
    monkeypatch.setattr(auth.secrets, "randbelow", lambda _: next(codes))
    await auth.send_code("+919800000003")
    working = cache.client()
    monkeypatch.setattr(cache, "_client", Redis(host="127.0.0.1", port=1, socket_connect_timeout=0.2))
    await auth.send_code("+919800000003")
    monkeypatch.setattr(cache, "_client", working)
    cache.reset_breaker()
    with pytest.raises(auth.AuthError):
        await auth.worker_login("+919800000003", "111111")
    assert (await auth.worker_login("+919800000003", "222222"))["role"] == "worker"
