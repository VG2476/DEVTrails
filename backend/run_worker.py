"""Runs background jobs: claims, payouts and messages. Start as many as you like."""
import asyncio
import logging
import signal
import socket
import time

import cache
import db
from ml import models
from queueing import jobs, streams
from utils import errors
from utils.heartbeat import beat_forever

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)
log = logging.getLogger("gigkavach.worker")
NAME = socket.gethostname()


async def keep(work, stop: asyncio.Event) -> None:
    """Repeat work() until told to stop, and survive any failure."""
    while not stop.is_set():
        try:
            await work()
        except asyncio.CancelledError:
            raise
        except cache.DOWN as e:
            cache.mark_down(e)
        except db.DatabaseDown:
            log.warning("main database unavailable; waiting")
            await asyncio.sleep(2)
        except Exception as e:
            log.exception("unexpected failure; carrying on")
            await errors.note("worker", work.__name__, e)
            await asyncio.sleep(1)


async def relay():
    if not await streams.relay():
        await asyncio.sleep(0.2)


async def from_mysql():
    if cache.is_up() or not await jobs.run_from_mysql():
        await asyncio.sleep(0.5)


async def rescue():
    if cache.is_up():
        await streams.take_over(NAME)
    await asyncio.sleep(15)


def consume(topic):
    # One reader per queue, so slow claims can't hold up messages.
    async def work():
        if cache.is_up():
            await streams.consume(NAME, (topic,), count=20, block_ms=1000)
        else:
            await asyncio.sleep(0.5)
    return work


async def main():
    stop = asyncio.Event()
    for s in (signal.SIGTERM, signal.SIGINT):
        asyncio.get_running_loop().add_signal_handler(s, stop.set)
    models.status()
    await streams.ensure_groups()
    beat = asyncio.create_task(beat_forever("worker", NAME))
    log.info("worker %s ready", NAME)
    began = time.monotonic()
    await asyncio.gather(*(keep(w, stop) for w in (relay, from_mysql, rescue, *map(consume, jobs.TOPICS))))
    beat.cancel()
    log.info("worker stopped cleanly after %.0fs", time.monotonic() - began)
    await cache.close()
    await db.dispose()


if __name__ == "__main__":
    asyncio.run(main())
