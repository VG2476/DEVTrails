"""Each process says it is alive every 15 seconds; the health page lists them."""
import asyncio
import logging

import db
from utils import clock

log = logging.getLogger("gigkavach.heartbeat")


async def beat(kind: str, name: str, detail: str = "") -> None:
    await db.write("INSERT INTO heartbeats VALUES (:n, :k, :d, :t) ON DUPLICATE KEY UPDATE detail = :d, seen_at = :t",
                   n=f"{kind}:{name}"[:80], k=kind, d=detail, t=clock.utcnow())


async def beat_forever(kind: str, name: str, detail=lambda: "") -> None:
    while True:
        try:
            await beat(kind, name, detail())
        except Exception as e:
            log.warning("heartbeat failed: %s", type(e).__name__)
        await asyncio.sleep(15)
