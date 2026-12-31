"""Decides when things happen. Several may run; only the one holding the lock acts."""
import asyncio
import logging
import signal
import socket
from datetime import timedelta

import cache
import db
from config.settings import get_settings
from db import seed
from queueing import jobs
from queueing.leader import Leader
from services import claims, payouts, policies
from services.chat import commands
from utils import clock, errors
from utils.heartbeat import beat_forever

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("gigkavach.scheduler")
CHECK_MINUTES = 5


def slot(now, minutes: int) -> int:
    return int((now - now.min).total_seconds()) // (minutes * 60)


async def check_areas(now) -> None:
    """Queue one check per area. The key means two schedulers can't queue it twice."""
    if not get_settings().LIVE_SIGNALS:
        return
    async with db.tx() as c:
        for z in await db.rows(c, "SELECT pincode FROM zones"):
            await jobs.enqueue(c, "zones", "zones.check", {"pincode": z["pincode"]}, key=f"check:{z['pincode']}:{slot(now, CHECK_MINUTES)}")


async def every_minute(now) -> None:
    await jobs.requeue_stuck()
    await payouts.requeue_stuck(now)
    await payouts.lapse_expired(now)
    await claims.release_due_reviews(now)
    await policies.run_reminders(now)
    # Just after midnight, so a claim covers the whole of the day before.
    await claims.sweep_finished_days(now)


async def hourly(now) -> None:
    await jobs.purge_done()
    await commands.close_forgotten_shifts()
    async with db.tx() as c:
        for table, column, days in (("dci_logs", "created_at", 90), ("telemetry_pings", "created_at", 30), ("sessions", "expires_at", 1), ("share_tokens", "expires_at", 7), ("error_log", "last_at", 7)):
            await db.run(c, f"DELETE FROM {table} WHERE {column} < :t LIMIT 20000", t=now - timedelta(days=days))


async def daily(now) -> None:
    if get_settings().APP_ENV == "public":  # visitors' changes last a day at most
        await seed.run(reset=True)


TASKS = ((CHECK_MINUTES, check_areas), (1, every_minute), (60, hourly), (24 * 60, daily))


async def main():
    stop = asyncio.Event()
    for s in (signal.SIGTERM, signal.SIGINT):
        asyncio.get_running_loop().add_signal_handler(s, stop.set)
    name = socket.gethostname()
    leader, leading = Leader(name), False
    beat = asyncio.create_task(beat_forever("scheduler", name, lambda: "in charge" if leading else "standing by"))
    done = {task: slot(clock.utcnow(), minutes) for minutes, task in TASKS if task is daily}
    telegram = None
    log.info("scheduler %s ready", name)
    while not stop.is_set():
        try:
            now_leading = await leader.lead()
            if now_leading != leading:
                log.info("scheduler %s is %s", name, "in charge" if now_leading else "standing by")
            leading = now_leading
            now = clock.utcnow()
            for minutes, task in TASKS if leading else ():
                if done.get(task) != slot(now, minutes):
                    await task(now)
                    done[task] = slot(now, minutes)
            if leading and get_settings().CHAT_CHANNEL == "telegram" and (telegram is None or telegram.done()):
                from channels.telegram import listen
                if telegram and not telegram.cancelled() and telegram.exception():
                    log.error("Telegram listener stopped", exc_info=telegram.exception())
                telegram = asyncio.create_task(listen())
            elif telegram and not leading:
                telegram.cancel()  # Telegram allows one listener, so the new leader takes over
        except db.DatabaseDown:
            leading = False
            if telegram:
                telegram.cancel()
            log.warning("main database unavailable; waiting")
        except Exception as e:
            log.exception("scheduled task failed; it will be tried again")
            await errors.note("schedule", "scheduled tasks", e)
        try:
            await asyncio.wait_for(stop.wait(), 5)
        except asyncio.TimeoutError:
            pass
    beat.cancel()
    if telegram:
        telegram.cancel()
    await leader.close()
    await cache.close()
    await db.dispose()


if __name__ == "__main__":
    asyncio.run(main())
