"""Where a phone is in a conversation. Kept in MySQL only: after an outage Redis could bring back a step that is long past."""
from datetime import timedelta

import db
from utils import clock

HOURS = 24


async def load(phone: str) -> dict | None:
    row = await db.one("SELECT state FROM onboarding_states WHERE phone = :p AND expires_at > :n", p=phone, n=clock.utcnow())
    return db.loads(row["state"]) if row else None


async def save(phone: str, state: dict) -> None:
    await db.write("INSERT INTO onboarding_states VALUES (:p, :s, :e) ON DUPLICATE KEY UPDATE state = :s, expires_at = :e",
                   p=phone, s=state, e=clock.utcnow() + timedelta(hours=HOURS))


async def clear(phone: str) -> None:
    await db.write("DELETE FROM onboarding_states WHERE phone = :p", p=phone)
