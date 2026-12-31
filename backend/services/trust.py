"""GigScore: how much a worker's record is trusted, from 0 to 100."""
import db

CHANGES = {"suspicious": -7.5, "blocked": -25, "renewal": 2, "severe_claim": 5, "appeal_won": 30}
SUSPEND_BELOW = 30


async def adjust(c, worker_id: str, reason: str) -> None:
    await db.run(c, "UPDATE workers SET gig_score = LEAST(100, GREATEST(0, gig_score + :d)), "
                    "status = CASE WHEN status = 'held' THEN 'held' WHEN gig_score < :limit THEN 'suspended' ELSE 'active' END WHERE id = :w",
                 d=CHANGES[reason], limit=SUSPEND_BELOW, w=worker_id)
