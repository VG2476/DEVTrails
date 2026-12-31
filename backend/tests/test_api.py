import hashlib
import hmac
import json

import httpx
import pytest

import cache
import db
from db import seed
from main import app
from queueing import jobs
from tests import factories as f
from utils import clock

OPEN = {("POST", "/api/v1/auth/login"), ("POST", "/api/v1/auth/refresh"), ("POST", "/api/v1/auth/logout"),
        ("POST", "/api/v1/auth/worker/code"), ("POST", "/api/v1/auth/worker/login"), ("POST", "/api/v1/webhooks/payments"),
        ("GET", "/api/v1/health"), ("GET", "/api/v1/alive"), ("GET", "/api/v1/live")}  # live checks its own one-time ticket


@pytest.fixture
async def api():
    cache.reset_breaker()
    await cache.client().flushdb()
    await seed.ensure_admins()
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test/api/v1") as client:
        yield client


async def login(api, who="admin"):
    r = await api.post("/auth/login", json=dict(email=f"{who}@gigkavach.local", password=f"{who}-pass-123"))
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _routes():
    found = []
    for path, methods in app.openapi()["paths"].items():
        found += [(m.upper(), path) for m in methods]
    return found


async def test_every_private_route_refuses_a_request_without_a_login(api):
    private = [r for r in _routes() if r not in OPEN]
    assert len(private) > 25
    for method, path in private:
        url = "http://test" + path.replace("{", "").replace("}", "")
        r = await api.request(method, url, json={})
        assert r.status_code == 401, (method, path, r.status_code)


async def test_wrong_password_and_forged_token(api):
    r = await api.post("/auth/login", json=dict(email="admin@gigkavach.local", password="nope"))
    assert r.status_code == 401 and r.json()["detail"] == "Wrong email or password"
    assert (await api.get("/dashboard", headers={"Authorization": "Bearer a.b.c"})).status_code == 401


async def test_refresh_then_logout_ends_the_session_at_once(api):
    r = (await api.post("/auth/login", json=dict(email="admin@gigkavach.local", password="admin-pass-123"))).json()
    fresh = await api.post("/auth/refresh", json=dict(refresh_token=r["refresh_token"]))
    head = {"Authorization": f"Bearer {fresh.json()['access_token']}"}
    assert (await api.get("/auth/me", headers=head)).json()["role"] == "admin"
    await api.post("/auth/logout", json=dict(refresh_token=r["refresh_token"]))
    assert (await api.get("/auth/me", headers=head)).status_code == 401
    assert (await api.post("/auth/refresh", json=dict(refresh_token=r["refresh_token"]))).status_code == 401


async def test_login_attempts_are_limited(api):
    codes = [(await api.post("/auth/login", json=dict(email="x@y.zz", password="p"))).status_code for _ in range(12)]
    assert codes[0] == 401 and codes[-1] == 429


async def worker_login(api, w):
    await api.post("/auth/worker/code", json=dict(phone=w["phone"]))
    await jobs.drain()
    body = await db.scalar("SELECT body FROM messages WHERE phone = :p AND kind = 'login_code' ORDER BY id DESC LIMIT 1", p=w["phone"])
    code = "".join(ch for ch in body.split(".")[0] if ch.isdigit())
    r = await api.post("/auth/worker/login", json=dict(phone=w["phone"], code=code))
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}, code


async def test_worker_sees_only_their_own_record(api):
    a, b = await f.worker(), await f.worker()
    head, code = await worker_login(api, a)
    me = (await api.get("/me/profile", headers=head)).json()
    assert me["name"] == a["name"]
    for path in (f"/workers/{b['id']}", "/workers", "/dashboard", "/payouts", "/settings"):
        assert (await api.get(path, headers=head)).status_code == 403, path
    again = await api.post("/auth/worker/login", json=dict(phone=a["phone"], code=code))
    assert again.status_code == 401  # a code works once


async def test_five_wrong_codes_cancel_the_code(api):
    w = await f.worker()
    await api.post("/auth/worker/code", json=dict(phone=w["phone"]))
    for _ in range(5):
        assert (await api.post("/auth/worker/login", json=dict(phone=w["phone"], code="000000"))).status_code == 401
    assert await db.scalar("SELECT COUNT(*) FROM login_codes") == 0


async def test_unknown_phone_gets_the_same_answer(api):
    known = await f.worker()
    a = await api.post("/auth/worker/code", json=dict(phone=known["phone"]))
    b = await api.post("/auth/worker/code", json=dict(phone="+910000000000"))
    assert (a.status_code, a.json()) == (b.status_code, b.json())


@pytest.fixture
async def data(api):
    await seed.run()
    return await login(api)


GETS = ["/dashboard", "/analytics", "/zones", "/zones/560034", "/events", "/workers", "/payouts", "/claims", "/fraud", "/appeals",
        "/phone-changes", "/settings", "/calendar", "/chat/contacts", "/activity", "/health/detail", "/monitoring", "/notifications", "/search?q=560034", "/jobs/dead"]


async def test_every_page_loads_with_real_data(api, data):
    for path in GETS:
        r = await api.get(path, headers=data)
        assert r.status_code == 200, (path, r.text[:300])


async def test_dashboard_numbers_match_the_database(api, data):
    d = (await api.get("/dashboard", headers=data)).json()
    assert d["active_workers"] == 200
    paid = await db.scalar("SELECT SUM(amount) FROM payouts WHERE status = 'paid' AND paid_at > :t", t=clock.utcnow() - __import__("datetime").timedelta(days=28))
    assert d["last_28_days"]["payouts"] == pytest.approx(paid, abs=0.01)


async def test_worker_list_pages_searches_and_hides_numbers(api, data):
    first = (await api.get("/workers?page=1&size=20", headers=data)).json()
    second = (await api.get("/workers?page=2&size=20", headers=data)).json()
    assert first["total"] == 200 and len(first["items"]) == 20
    assert not {w["id"] for w in first["items"]} & {w["id"] for w in second["items"]}
    assert all("****" in w["phone"] for w in first["items"])
    found = (await api.get("/workers", params=dict(q=first["items"][0]["name"]), headers=data)).json()
    assert found["total"] >= 1 and all(first["items"][0]["name"] in w["name"] for w in found["items"])
    assert (await api.get("/workers", params=dict(q="%"), headers=data)).json()["total"] == 0


async def test_search_text_is_never_run_as_sql(api, data):
    r = await api.get("/workers", params=dict(q="'; DROP TABLE workers; --"), headers=data)
    assert r.status_code == 200 and await db.scalar("SELECT COUNT(*) FROM workers") == 200


async def test_missing_and_bad_input_get_proper_codes(api, data):
    assert (await api.get("/workers/nope", headers=data)).status_code == 404
    assert (await api.get("/zones/000000", headers=data)).status_code == 404
    assert (await api.get("/workers?page=0", headers=data)).status_code == 422
    assert (await api.post("/claims/nope/review", json=dict(approve=True), headers=data)).status_code == 404


async def test_settings_save_and_are_used(api, data):
    r = await api.put("/settings", headers=data, json=dict(trigger_score=70, plans=[dict(code="basic", weekly_price=75, coverage_pct=40)]))
    assert r.status_code == 200
    now = (await api.get("/settings", headers=data)).json()
    assert now["trigger_score"] == 70 and next(p for p in now["plans"] if p["code"] == "basic")["weekly_price"] == 75
    assert (await api.put("/settings", headers=data, json=dict(trigger_score=5))).status_code == 422


async def test_demo_visitor_can_look_and_simulate_but_not_change_anything(api, data):
    demo = await login(api, "demo")
    assert (await api.get("/dashboard", headers=demo)).status_code == 200
    wid = await db.scalar("SELECT id FROM workers LIMIT 1")
    assert "****" in (await api.get(f"/workers/{wid}", headers=demo)).json()["phone"]
    for method, path in (("PUT", "/settings"), ("POST", "/claims/x/review"), ("POST", "/payouts/x/retry"), ("POST", "/calendar"), ("GET", "/activity")):
        assert (await api.request(method, path, headers=demo, json={})).status_code == 403, path
    real = await f.worker(is_sample=False)
    assert (await api.post("/chat/inbound", headers=demo, json=dict(phone=real["phone"], text="STATUS"))).status_code == 403


async def test_simulated_storm_runs_end_to_end(api, data):
    r = await api.post("/demo/storm", headers=data, json=dict(pincode="560034", kind="storm", hours=2))
    assert r.status_code == 202, r.text
    from datetime import timedelta
    for _ in range(4):
        await jobs.drain()
        clock.set_fixed(clock.utcnow() + timedelta(seconds=30))
    s = (await api.get(f"/demo/storm/{r.json()['id']}", headers=data)).json()
    assert s["finished"] and all(step["done"] for step in s["steps"])
    assert s["claims"] >= 3 and s["paid_count"] >= 3
    # The same area can be used again straight away.
    again = await api.post("/demo/storm", headers=data, json=dict(pincode="560034", kind="heatwave", hours=2))
    assert again.status_code == 202
    for _ in range(4):
        await jobs.drain()
        clock.set_fixed(clock.utcnow() + timedelta(seconds=30))
    s = (await api.get(f"/demo/storm/{again.json()['id']}", headers=data)).json()
    assert s["finished"] and s["claims"] >= 3


async def test_cities_stay_in_the_same_order_after_saving(api, data):
    before = (await api.get("/settings", headers=data)).json()["city_baseline"]
    after = (await api.put("/settings", headers=data, json=dict(city_baseline=dict(Delhi=960)))).json()["city_baseline"]
    assert list(after) == list(before) and after["Delhi"] == 960 and after["Mumbai"] == before["Mumbai"]


async def test_a_demo_ends_when_a_payout_fails_and_when_nobody_is_covered(api, data):
    async def play():
        run = (await api.post("/demo/storm", headers=data, json=dict(pincode="560034", kind="storm", hours=2))).json()["id"]
        await jobs.drain()
        await db.write("UPDATE outbox SET available_at = :n WHERE job = 'demo.close' AND status = 'pending'", n=clock.utcnow())
        await jobs.drain()
        return (await api.get(f"/demo/storm/{run}", headers=data)).json()

    await db.write("UPDATE workers SET upi_id = CONCAT(RIGHT(phone, 9), '@fail') LIMIT 1000")
    s = await play()
    assert s["finished"] and s["claims"] > 0 and s["paid_count"] == 0 and s["failed"] == s["payouts"] > 0
    await db.write("UPDATE policies SET status = 'expired' LIMIT 100000")
    s = await play()
    assert s["finished"] and s["claims"] == s["payouts"] == s["failed"] == 0


async def test_one_area_can_have_many_storms_in_a_demo(api, data):
    """Seven afternoons, then the mornings and evenings of the same days, and each one still pays."""
    from datetime import datetime, time, timedelta
    clock.set_fixed(clock.to_utc(datetime.combine(clock.ist_today(clock.utcnow()) + timedelta(days=1), time(17))))
    ids = []
    for _ in range(15):
        for key in await cache.client().keys("rate:storm:*"):  # the API allows ten a minute
            await cache.client().delete(key)
        r = await api.post("/demo/storm", headers=data, json=dict(pincode="560034", kind="storm", hours=2))
        assert r.status_code == 202, r.text
        ids.append(r.json()["id"])
        for _ in range(4):
            await jobs.drain()
            clock.set_fixed(clock.utcnow() + timedelta(seconds=30))
    runs = await db.fetch("SELECT starts_at, ends_at FROM demo_runs ORDER BY starts_at")
    assert all(a["ends_at"] <= b["starts_at"] for a, b in zip(runs, runs[1:])) and runs[-1]["ends_at"] < clock.utcnow()
    last = (await api.get(f"/demo/storm/{ids[-1]}", headers=data)).json()
    assert last["finished"] and last["paid_count"] >= 1
    long = await api.post("/demo/storm", headers=data, json=dict(pincode="560034", kind="storm", hours=6))
    assert long.status_code == 409  # six hours would run into the next storm, or past midnight


async def test_share_links_open_one_page_for_one_worker_and_can_expire(api):
    from services import share
    w = await f.worker()
    token = (await share.create(w["id"], "profile")).rsplit("/", 2)[1]
    head = {"X-Share-Token": token}
    assert (await api.get("/me/profile", headers=head)).json()["name"] == w["name"]
    assert (await api.get("/me/history", headers=head)).status_code == 403
    assert (await api.get("/me/profile", headers={"X-Share-Token": "wrong"})).status_code == 401
    await db.write("UPDATE share_tokens SET expires_at = :n", n=clock.utcnow())
    assert (await api.get("/me/profile", headers=head)).status_code == 401


async def test_location_is_saved_with_its_nearest_area(api):
    from services import share
    await seed.ensure_reference()
    w = await f.worker()
    token = (await share.create(w["id"], "start")).rsplit("/", 2)[1]
    r = await api.post("/me/location", headers={"X-Share-Token": token}, json=dict(lat=12.936, lng=77.625))
    assert r.status_code == 201 and r.json()["area"] == "Koramangala"
    assert (await api.post("/me/location", headers={"X-Share-Token": token}, json=dict(lat=999, lng=0))).status_code == 422


async def test_the_phone_that_shares_a_location_is_remembered_for_the_shared_phone_check(api):
    from services import share
    await seed.ensure_reference()
    w = await f.worker(device_id=None)
    token = {"X-Share-Token": (await share.create(w["id"], "start")).rsplit("/", 2)[1]}
    here = dict(lat=12.936, lng=77.625)
    assert (await api.post("/me/location", headers=token, json=dict(here, device="3f2c9a50-aaaa-4bbb-8ccc-1234567890ab"))).status_code == 201
    assert (await api.post("/me/location", headers=token, json=here)).status_code == 201  # an older page sends none; the known one stays
    assert await db.scalar("SELECT device_id FROM workers WHERE id = :i", i=w["id"]) == "3f2c9a50-aaaa-4bbb-8ccc-1234567890ab"
    assert (await api.post("/me/location", headers=token, json=dict(here, device="x" * 65))).status_code == 422


def signed(body: dict, secret="test-webhook-secret"):
    raw = json.dumps(body).encode()
    return raw, {"X-Razorpay-Signature": hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest(), "X-Razorpay-Event-Id": body.get("id", "e1")}


async def test_webhooks_need_a_valid_signature_and_run_once(api):
    raw, head = signed(dict(id="e1", event="payout.processed", payload={}), "wrong")
    assert (await api.post("/webhooks/payments", content=raw, headers=head)).status_code == 401
    assert (await api.post("/webhooks/payments", content=raw)).status_code == 401
    raw, head = signed(dict(id="e1", event="payout.processed", payload={}))
    assert (await api.post("/webhooks/payments", content=raw, headers=head)).json() == {"status": "accepted"}
    assert (await api.post("/webhooks/payments", content=raw, headers=head)).json() == {"status": "repeat"}


async def test_no_writes_when_mysql_is_down(api, monkeypatch):
    head = await login(api)
    monkeypatch.setattr(db, "_primary", db.make_engine("127.0.0.1"))
    r = await api.get("/workers", headers=head)
    assert r.status_code == 503 and "database" in r.json()["detail"].lower()
    h = await api.get("/health")
    assert h.status_code == 503 and h.json()["mysql"] is False


async def test_pages_load_from_the_standby_when_mysql_is_down(api, data, monkeypatch):
    monkeypatch.setattr(db, "_standby", db.make_engine("mysql"))
    monkeypatch.setattr(db, "_primary", db.make_engine("127.0.0.1"))
    await cache.client().flushdb()
    r = await api.get("/workers", headers=data)
    assert r.status_code == 200 and r.json()["total"] == 200
    assert r.headers["X-Read-Only"] == "true"
    assert (await api.put("/settings", headers=data, json=dict(trigger_score=70))).status_code == 503


async def test_login_and_pages_work_without_redis(api, data, monkeypatch):
    from redis.asyncio import Redis
    monkeypatch.setattr(cache, "_client", Redis(host="127.0.0.1", port=1, socket_connect_timeout=0.2))
    head = await login(api)
    assert (await api.get("/dashboard", headers=head)).status_code == 200
    h = (await api.get("/health")).json()
    assert h["redis"] is False and h["status"] == "degraded"
    cache.reset_breaker()


async def test_weekly_totals_start_on_mondays(api, data):
    from datetime import date
    weeks = (await api.get("/analytics?weeks=8", headers=data)).json()["weeks"]
    assert len(weeks) >= 8 and all(date.fromisoformat(w["week"]).weekday() == 0 for w in weeks)
