"""Small helpers that put valid rows in the database."""
import itertools
import uuid
from datetime import datetime, timedelta

import db
from utils import clock

_seq = itertools.count(1)
PIN = "560034"


async def zone(pincode=PIN, city="Bengaluru", lat=12.9279, lng=77.6271):
    await db.write("INSERT IGNORE INTO zones (pincode, area, city, state, lat, lng) "
                   "VALUES (:p, 'Test area', :c, 'Test state', :lat, :lng)", p=pincode, c=city, lat=lat, lng=lng)
    return pincode


async def worker(pincodes=(PIN,), created_days_ago=60, **over):
    n = next(_seq)
    for p in pincodes:
        await zone(p)
    row = dict(id=str(uuid.uuid4()), phone=f"+9190000{n:05d}", name=f"Worker {n}", platform="zomato", shift="day",
               language="en", upi_id=f"worker{n}@upi", id_masked="XXXXXXXX1234", gig_score=80, status="active",
               device_id=f"device-{n}", signup_network=None, is_sample=True,
               created_at=clock.utcnow() - timedelta(days=created_days_ago))
    row.update(over)
    cols = ", ".join(row)
    await db.write(f"INSERT INTO workers ({cols}) VALUES ({', '.join(':' + k for k in row)})", **row)
    for i, p in enumerate(pincodes, 1):
        await db.write("INSERT INTO worker_pincodes VALUES (:w, :p, :i)", w=row["id"], p=p, i=i)
    return row


async def policy(worker_id, plan="basic", start: datetime | None = None, days=7, status="active", pct=None):
    start = start or clock.utcnow() - timedelta(days=2)
    pid = str(uuid.uuid4())
    pct = pct or {"basic": 40, "plus": 50, "pro": 70}[plan]
    await db.write("INSERT INTO policies (id, worker_id, plan_code, week_start, coverage_pct, premium, status, "
                   "covers_from, covers_until, created_at) VALUES (:i, :w, :p, :ws, :pct, 69, :s, :f, :u, :f)",
                   i=pid, w=worker_id, p=plan, ws=clock.ist_today(start), pct=pct, s=status, f=start,
                   u=start + timedelta(days=days))
    return pid


async def event(pincode=PIN, started=None, ended=None, kind="disruption", score=95, simulated=False):
    started = started or clock.utcnow() - timedelta(hours=2)
    return await db.insert("INSERT INTO dci_events (pincode, kind, cause, peak_score, started_at, ended_at, "
                           "last_checked_at, is_simulated) VALUES (:p, :k, 'weather', :s, :a, :b, :l, :sim)",
                           p=pincode, k=kind, s=score, a=started, b=ended, l=ended or started, sim=simulated)


async def claim(worker_id, event_id, policy_id, day=None, status="open", amount=None):
    cid = str(uuid.uuid4())
    await db.write("INSERT INTO claims (id, worker_id, event_id, policy_id, claim_date, status, amount, created_at) "
                   "VALUES (:i, :w, :e, :p, :d, :s, :a, :n)", i=cid, w=worker_id, e=event_id, p=policy_id,
                   d=day or clock.ist_today(), s=status, a=amount, n=clock.utcnow())
    return cid


async def earnings(worker_id, amount, days=28, end=None):
    end = end or clock.ist_today()
    async with db.tx() as c:
        for i in range(1, days + 1):
            await db.run(c, "INSERT INTO work_days VALUES (:w, :d, :a) ON DUPLICATE KEY UPDATE earnings = :a",
                         w=worker_id, d=end - timedelta(days=i), a=amount)
