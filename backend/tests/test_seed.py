import db
from db import seed
from utils import clock


async def test_demo_data_is_complete_and_believable():
    await seed.run()
    count = lambda t, w="1=1": db.scalar(f"SELECT COUNT(*) FROM {t} WHERE {w}")
    assert await count("workers") == 200
    cities = await db.fetch("SELECT city, COUNT(*) n FROM v_worker_summary GROUP BY city")
    assert {r["city"] for r in cities} == {"Bengaluru", "Chennai", "Delhi", "Mumbai"}
    assert await db.scalar("SELECT DATEDIFF(MAX(work_date), MIN(work_date)) FROM work_days") >= 50
    # Every worker is insured now, no payout exceeds the claim, no claim exceeds its limit.
    now = clock.utcnow()
    assert await db.scalar("SELECT COUNT(DISTINCT worker_id) FROM policies WHERE status = 'active' "
                           "AND :n BETWEEN covers_from AND covers_until", n=now) == 200
    assert await count("claims", "amount > limit_amount") == 0
    assert await db.scalar("SELECT COUNT(*) FROM (SELECT c.id FROM claims c JOIN payouts p ON p.claim_id = c.id "
                           "GROUP BY c.id, c.amount HAVING SUM(p.amount) > c.amount) x") == 0
    ratio = await db.scalar("SELECT SUM(payouts) / SUM(premiums) FROM v_daily_money")
    assert 0.3 < ratio < 0.8
    assert await db.scalar("SELECT COUNT(*) FROM policies p LEFT JOIN premium_payments m ON m.policy_id = p.id "
                           "WHERE p.status IN ('active','expired') AND m.id IS NULL") == 0


async def test_seeding_twice_does_not_duplicate():
    await seed.run()
    await seed.run()
    assert await db.scalar("SELECT COUNT(*) FROM workers") == 200
    assert await db.scalar("SELECT COUNT(*) FROM admins") == 2


async def test_demo_reviews_follow_the_48_hour_rule():
    await seed.run()
    assert await db.scalar("SELECT COUNT(*) FROM claims WHERE status = 'review' AND (review_due_at IS NULL OR review_due_at <= :n)", n=clock.utcnow()) == 0
    assert await db.scalar("SELECT COUNT(*) FROM payouts WHERE part = 'balance'") > 0
    # Everything approved was paid in full.
    assert await db.scalar("SELECT COUNT(*) FROM (SELECT c.id FROM claims c LEFT JOIN payouts p ON p.claim_id = c.id WHERE c.status = 'approved' "
                           "GROUP BY c.id, c.amount HAVING ABS(COALESCE(SUM(p.amount), 0) - c.amount) > 0.01) x") == 0
