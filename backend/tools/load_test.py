"""Speed measurements against the running stack. Started by scripts/load-test.sh, on demo data only."""
import asyncio
import statistics
import sys
import time
import uuid

import httpx

import db
from config.settings import get_settings
from services import claims, fraud
from utils import clock


def p95(times):
    return statistics.quantiles(times, n=20)[-1] * 1000


async def pages():
    s = get_settings()
    async with httpx.AsyncClient(base_url="http://web/api/v1", timeout=30, limits=httpx.Limits(max_connections=60)) as api:
        r = await api.post("/auth/login", json=dict(email=s.ADMIN_EMAIL, password=s.ADMIN_PASSWORD))
        api.headers["Authorization"] = f"Bearer {r.json()['access_token']}"

        async def measure(name, target, path, users, total=1000):
            times, failed, left = [], 0, iter(range(total))

            async def user():
                nonlocal failed
                for _ in left:
                    a = time.perf_counter()
                    failed += (await api.get(path)).status_code != 200
                    times.append(time.perf_counter() - a)
            began = time.perf_counter()
            await asyncio.gather(*(user() for _ in range(users)))
            rate = total / (time.perf_counter() - began)
            print(f"{name:<42}{p95(times):8.0f} ms  target {target} ms   {rate:6.0f} requests/s, {users} users, {failed} failed")
        await measure("Area scores (cached), 95th percentile", 50, "/zones", 10)
        await measure("Dashboard, 95th percentile", 300, "/dashboard", 20)
        await measure("Worker list, 95th percentile", 300, "/workers?page=3", 20)

        phone, times = "+910000099001", []
        await db.write("DELETE FROM messages WHERE phone = :p", p=phone)
        for i in range(20):
            a = time.perf_counter()
            await api.post("/chat/inbound", json=dict(phone=phone, text="HELP"))
            while await db.scalar("SELECT COUNT(*) FROM messages WHERE phone = :p AND direction = 'out' AND status IN ('delivered', 'read')", p=phone) <= i and time.perf_counter() - a < 5:
                await asyncio.sleep(0.01)
            times.append(time.perf_counter() - a)
        print(f"{'Chat reply delivered, 95th percentile':<42}{p95(times):8.0f} ms  target 1000 ms")
        await db.write("DELETE FROM messages WHERE phone = :p", p=phone)

    rows = await db.fetch("SELECT c.*, e.kind, e.cause, e.pincode, e.peak_score, e.started_at, e.ended_at FROM claims c JOIN dci_events e ON e.id = c.event_id LIMIT 100")
    times = []
    for row in rows:
        a = time.perf_counter()
        await fraud.judge(row, row["ended_at"], 0.3)
        times.append(time.perf_counter() - a)
    print(f"{'Fraud check per claim, 95th percentile':<42}{p95(times):8.0f} ms  target 100 ms")


async def payouts(label):
    """1,000 approved claims, paid by whichever workers are running."""
    now = clock.utcnow()
    workers = await db.fetch("SELECT w.id, w.upi_id, (SELECT id FROM policies p WHERE p.worker_id = w.id LIMIT 1) AS policy FROM workers w WHERE w.phone LIKE '+910000000%' LIMIT 200")
    batch = uuid.uuid4().hex[:8]
    async with db.tx() as c:
        for n in range(5):
            r = await db.run(c, "INSERT INTO dci_events (pincode, cause, peak_score, started_at, ended_at, last_checked_at, is_simulated) "
                                "VALUES ('560034', 'weather', 90, :n, :n, :n, TRUE)", n=now)
            for w in workers:
                cid = str(uuid.uuid4())
                await db.run(c, "INSERT INTO claims (id, worker_id, event_id, policy_id, claim_date, status, amount, loss_amount, limit_amount, reasons, created_at, assessed_at) "
                                "VALUES (:i, :w, :e, :p, :d, 'approved', 10, 10, 10, :b, :n, :n)", i=cid, w=w["id"], e=r.lastrowid, p=w["policy"], d=clock.ist_today(now), b=[batch], n=now)
                await claims.add_payout(c, cid, "main", 10, w["upi_id"])
    began = time.perf_counter()
    while (left := await db.scalar("SELECT COUNT(*) FROM payouts WHERE status <> 'paid'")) and time.perf_counter() - began < 90:
        await asyncio.sleep(0.1)
    took = time.perf_counter() - began
    print(f"{'Payouts with ' + label:<42}{(1000 - left) / took * 60:8.0f} a minute  target 500   (1,000 in {took:.1f} s, {left} unpaid)")


async def main():
    await (pages() if sys.argv[1] == "pages" else payouts(sys.argv[2]))
    await db.dispose()


asyncio.run(main())
