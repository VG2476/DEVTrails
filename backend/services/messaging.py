"""Saves outgoing messages and delivers them. A failed message never affects a payment."""
import asyncio
import logging
import time
from datetime import timedelta

import cache
import db
from channels.base import Busy, ChannelError, channel_for
from channels.sms_mock import SmsMockChannel
from config.settings import get_settings
from queueing import jobs
from services.texts import render
from utils import clock

log = logging.getLogger("gigkavach.messages")
IN_ORDER_SECONDS = 8  # how long a message waits for an earlier one to the same phone; a job is locked for 60


async def queue(c, worker_id: str, kind: str, key: str | None = None, buttons: list | None = None, **values) -> None:
    w = await db.row(c, "SELECT phone, language FROM workers WHERE id = :w", w=worker_id)
    text, default_buttons = render(kind, w["language"], **values)
    await queue_text(c, w["phone"], text, kind=kind, worker_id=worker_id, key=key, buttons=buttons or default_buttons,
                     data=dict(values, view=kind, language=w["language"]))


async def queue_text(c, phone: str, text: str, kind: str, worker_id: str | None = None, key: str | None = None, buttons=None, data=None) -> None:
    r = await db.run(c, "INSERT INTO messages (worker_id, phone, direction, channel, kind, body, buttons, data, status, dedupe_key, created_at) "
                        "VALUES (:w, :p, 'out', :ch, :k, :b, :bt, :data, 'queued', :d, :n) ON DUPLICATE KEY UPDATE messages.id = messages.id",
                     w=worker_id, p=phone, ch=(await channel_for(phone)).name, k=kind, b=text, bt=buttons or None, data=data, d=key, n=clock.utcnow())
    if r.rowcount == 1 and r.lastrowid:
        await jobs.enqueue(c, "messages", "messages.deliver", {"message_id": r.lastrowid}, key=f"msg:{r.lastrowid}")


@jobs.handler("messages.deliver")
async def deliver(payload: dict) -> None:
    m = await db.one("SELECT * FROM messages WHERE id = :i", i=payload["message_id"])
    if not m or m["status"] != "queued":
        return
    await _after_earlier(m)
    try:
        status = await (await channel_for(m["phone"])).send(m)
        await db.write("UPDATE messages SET status = :s WHERE id = :i", s=status, i=m["id"])
    except ChannelError as e:
        await _fall_back_to_sms(m, str(e))
    except Busy as e:
        if not await _later("messages.deliver", payload, e):
            await _fall_back_to_sms(m, str(e))
    await cache.publish("chat", phone=m["phone"])


async def _after_earlier(m: dict) -> None:
    """Two workers may each hold an answer for the same person. The one asked for first goes first."""
    end = time.monotonic() + IN_ORDER_SECONDS
    while time.monotonic() < end and await db.scalar(
            "SELECT COUNT(*) FROM messages WHERE phone = :p AND id < :i AND direction = 'out' AND status = 'queued' AND created_at > :t",
            p=m["phone"], i=m["id"], t=m["created_at"] - timedelta(minutes=1)):
        await asyncio.sleep(0.1)


async def track(c, claim_id: str) -> None:
    """Move the worker's claim message to its new stage, if it is on Telegram. The simulator reads the stage itself."""
    if get_settings().CHAT_CHANNEL != "telegram":
        return
    m = await db.row(c, "SELECT id FROM messages WHERE dedupe_key = :k AND channel = 'telegram'", k=f"alert:{claim_id}")
    if m:
        await jobs.enqueue(c, "messages", "messages.refresh", {"message_id": m["id"]})


@jobs.handler("messages.refresh")
async def refresh(payload: dict) -> None:
    m = await db.one("SELECT * FROM messages WHERE id = :i", i=payload["message_id"])
    try:
        await (await channel_for(m["phone"])).refresh(m)
    except ChannelError as e:
        log.warning("could not update message %s: %s", m["id"], e)
    except Busy as e:
        await _later("messages.refresh", payload, e)


async def _later(job: str, payload: dict, busy: Busy) -> bool:
    """Try again when the service allows it, up to 10 times."""
    again = payload.get("again", 0) + 1
    if again > 10:
        return False
    async with db.tx() as c:
        await jobs.enqueue(c, "messages", job, dict(payload, again=again), delay=timedelta(seconds=busy.wait),
                           key=f"msg:{payload['message_id']}:{again}" if job == "messages.deliver" else None)
    return True


async def _fall_back_to_sms(m: dict, reason: str) -> None:
    sms = SmsMockChannel()
    status = await sms.send(m)
    async with db.tx() as c:
        await db.run(c, "UPDATE messages SET status = 'failed', error = :e WHERE id = :i", e=reason[:200], i=m["id"])
        await db.run(c, "INSERT INTO messages (worker_id, phone, direction, channel, kind, body, status, dedupe_key, created_at) "
                        "VALUES (:w, :p, 'out', 'sms', :k, :b, :s, :d, :n) ON DUPLICATE KEY UPDATE messages.id = messages.id",
                     w=m["worker_id"], p=m["phone"], k=m["kind"], b=m["body"], s=status, d=f"sms:{m['id']}", n=clock.utcnow())
