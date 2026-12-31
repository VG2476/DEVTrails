"""Counts unexpected errors for the monitoring page. The full story is in the process's own log."""
import logging

import db
from utils import clock

log = logging.getLogger("gigkavach.errors")


async def note(source: str, place: str, error: BaseException) -> None:
    now = clock.utcnow()
    try:
        await db.write("INSERT INTO error_log (hour, source, place, error, last_at) VALUES (:h, :s, :p, :e, :n) "
                       "ON DUPLICATE KEY UPDATE times = times + 1, last_at = :n",
                       h=now.replace(minute=0, second=0, microsecond=0), s=source, p=place[:100], e=type(error).__name__[:80], n=now)
    except Exception as e:  # reporting a problem must never cause another
        log.warning("could not record an error: %s", type(e).__name__)
