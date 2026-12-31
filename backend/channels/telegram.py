"""The Telegram bot. Set CHAT_CHANNEL=telegram and TELEGRAM_BOT_TOKEN to use it.

Menus and forms live in one message (the "panel") that is edited in place. Cards worth
keeping, such as receipts, get a message of their own and are never overwritten.
"""
import asyncio
import hashlib
import json
import logging
import random
import time
from html import escape
from pathlib import Path

import httpx

import cache
import db
from channels.base import Busy, Channel, ChannelError
from config.settings import get_settings
from queueing import jobs
from services import areas
from services.chat import cards, state, views
from services.chat.labels import word
from services.texts import LANGUAGES
from utils import clock

log = logging.getLogger("gigkavach.telegram")
_transport = None  # tests replace this
_http = None
_sticker_id = None
_STICKER = Path(__file__).resolve().parent.parent / "assets" / "welcome.tgs"
_PHOTO = _STICKER.with_name("bot-photo.jpg")
_PARTY = "5046509860389126442"  # Telegram's own confetti effect
_MARK = {"done": "●", "now": "◉", "todo": "○", "bad": "✕"}
COMMANDS = {"menu": "HELP", "cover": "STATUS", "area": "RISK", "week": "REPORT", "payouts": "HISTORY", "begin": "START", "end": "STOP", "renew": "RENEW",
            "hours": "SHIFT", "language": "LANG"}


SLOT, PER_SLOT = 0.2, 5  # 25 messages a second, evenly spread, because Telegram looks at any one second, not at the clock
PATIENCE = 10  # seconds. A job is locked for 60, so nothing here may take longer than that in total.


def _client() -> httpx.AsyncClient:
    global _http
    if _transport:
        return httpx.AsyncClient(transport=_transport)
    if _http is None or _http.is_closed:
        _http = httpx.AsyncClient(limits=httpx.Limits(max_connections=20))
    return _http


async def _pause(seconds: float) -> None:
    await asyncio.sleep(seconds * random.uniform(1, 1.5))  # spread out, so everyone doesn't come back at once


async def _take_turn() -> None:
    """One speed limit for every worker together, counted in Redis. Without Redis, Telegram's own replies set the pace."""
    for _ in range(int(PATIENCE / SLOT)):
        now = time.time()
        slot = int(now / SLOT)

        async def count(r):
            async with r.pipeline() as p:
                p.incr(f"gk:telegram:{slot}")
                p.expire(f"gk:telegram:{slot}", 5)
                return (await p.execute())[0]
        n = await cache.attempt(count)
        if n is None or n <= PER_SLOT:
            return
        # Skip as many slots as the queue ahead needs, instead of everyone trying the next one.
        await asyncio.sleep((n - 1) // PER_SLOT * SLOT - now % SLOT + random.uniform(0, SLOT))


async def call(method: str, wait: float = 15, files: dict | None = None, **body):
    """Telegram allows about 30 messages a second. A short wait is taken here; a long one raises Busy."""
    waited = 0
    if method != "sendChatAction" and method.startswith(("send", "edit")):
        await _take_turn()
    while True:
        try:
            return await _call(method, wait, files, body)
        except Busy as e:
            waited += max(1, e.wait) * 1.5
            if waited > PATIENCE:
                raise
            await _pause(max(1, e.wait))


async def _call(method: str, wait: float, files: dict | None, body: dict):
    # The address contains the bot token, so errors are re-raised without it.
    url = f"https://api.telegram.org/bot{get_settings().TELEGRAM_BOT_TOKEN}/{method}"
    try:
        if files:
            fields = {k: json.dumps(v) if isinstance(v, (dict, list)) else str(v) for k, v in body.items()}
            r = await _client().post(url, data=fields, files=files, timeout=wait)
        else:
            r = await _client().post(url, json=body, timeout=wait)
        answer = r.json()
    except (httpx.HTTPError, ValueError) as e:
        raise ChannelError(f"Telegram unreachable ({type(e).__name__})") from None
    if not answer.get("ok"):
        if r.status_code == 429:
            raise Busy(answer.get("parameters", {}).get("retry_after", 1))
        raise ChannelError(f"Telegram refused: {answer.get('description', r.status_code)}")
    return answer["result"]


async def _try(method: str, **body):
    """For extras that must never stop a message, such as "typing"."""
    try:
        return await call(method, wait=10, **body)
    except (ChannelError, Busy) as e:
        log.info("%s skipped: %s", method, e)


def html(v: views.View, language: str) -> str:
    parts = []
    if v.step:
        n, t = v.step
        parts.append(f"{'▰' * n}{'▱' * (t - n)}  {word('step', language, n=n, t=t)}")
    if v.title or v.lines:
        parts.append("\n".join(([f"<b>{escape(v.title)}</b>"] if v.title else []) + [escape(line) for line in v.lines]))
    if v.timeline:
        parts.insert(1, "\n".join(f"{_MARK[s]}  <b>{escape(t)}</b>" if s == "now" else f"{_MARK[s]}  {escape(t)}" for s, t in v.timeline))
    if v.error:
        parts.append(f"<blockquote>{escape(v.error)}</blockquote>")
    if v.details:
        parts.append(f"<blockquote expandable><b>{escape(v.details[0])}</b>\n" + "\n".join(escape(x) for x in v.details[1]) + "</blockquote>")
    return "\n\n".join(parts)


def keyboard(v: views.View) -> dict:
    rows = []
    for row in v.rows:
        out = []
        for b in row:
            if b["url"] and not b["url"].startswith("https://"):
                continue  # Telegram refuses links to this computer
            out.append({"text": b["label"], **({"style": b["style"]} if b["style"] else {}), **({"url": b["url"]} if b["url"] else {"callback_data": b["send"][:64]})})
        if out:
            rows.append(out)
    return {"inline_keyboard": rows}


class TelegramChannel(Channel):
    name = "telegram"

    async def send(self, m):
        link = await db.one("SELECT chat_id, panel_id FROM telegram_links WHERE phone = :p", p=m["phone"])
        if link is None:
            raise ChannelError("This phone isn't linked to Telegram")
        chat, panel = link["chat_id"], link["panel_id"]
        v = await views.build(m)
        language = (db.loads(m["data"]) or {}).get("language", "en")
        text, markup = html(v, language), keyboard(v)
        photo = await asyncio.to_thread(cards.draw, v.card[0], language, v.card[1]) if v.card else None
        sent = None
        if v.panel and panel:
            sent = await self._edit(chat, panel, text, markup, photo)
        if sent is None:
            if v.sticker and not panel:
                await _wave(chat)
            extra = {"message_effect_id": _PARTY} if v.celebrate else {}
            if photo:
                sent = (await call("sendPhoto", files={"photo": ("card.jpg", photo, "image/jpeg")}, chat_id=chat, caption=text, parse_mode="HTML", reply_markup=markup, **extra))["message_id"]
            else:
                sent = (await call("sendMessage", chat_id=chat, text=text, parse_mode="HTML", reply_markup=markup, link_preview_options={"is_disabled": True}, **extra))["message_id"]
        await db.write("UPDATE messages SET provider_id = :i WHERE id = :m", i=sent, m=m["id"])
        if v.panel:
            await db.write("UPDATE telegram_links SET panel_id = :i WHERE phone = :p", i=None if v.keep else sent, p=m["phone"])
        if v.timeline:  # the claim may have moved while this was being sent
            now = await views.build(m)
            if now.timeline != v.timeline:  # as its own job, so a failure can't send this message again
                async with db.tx() as c:
                    await jobs.enqueue(c, "messages", "messages.refresh", {"message_id": m["id"]})
        return "delivered"

    async def _edit(self, chat, panel, text, markup, photo):
        """Returns the message's id, or None if it has to be sent as a new one."""
        try:
            if photo:
                media = {"type": "photo", "media": "attach://card", "caption": text, "parse_mode": "HTML"}
                await call("editMessageMedia", files={"card": ("card.jpg", photo, "image/jpeg")}, chat_id=chat, message_id=panel, media=media, reply_markup=markup)
            else:
                await call("editMessageText", chat_id=chat, message_id=panel, text=text, parse_mode="HTML", reply_markup=markup, link_preview_options={"is_disabled": True})
            return panel
        except ChannelError as e:
            if "not modified" in str(e):
                return panel
            if "refused" not in str(e):
                raise
            await _try("deleteMessage", chat_id=chat, message_id=panel)  # for example, a picture can't turn back into text
            return None

    async def refresh(self, m):
        chat = await db.scalar("SELECT chat_id FROM telegram_links WHERE phone = :p", p=m["phone"])
        if not chat or not m["provider_id"]:
            return
        v = await views.build(m)
        try:
            await call("editMessageCaption", chat_id=chat, message_id=m["provider_id"], caption=html(v, (db.loads(m["data"]) or {}).get("language", "en")),
                       parse_mode="HTML", reply_markup=keyboard(v))
        except ChannelError as e:
            if "not modified" not in str(e):
                raise


async def _wave(chat: int) -> None:
    """The animated shield. Telegram keeps the file, so it is uploaded once."""
    global _sticker_id
    if _sticker_id:
        await _try("sendSticker", chat_id=chat, sticker=_sticker_id, reply_markup={"remove_keyboard": True})
        return
    sent = await _try("sendSticker", files={"sticker": ("welcome.tgs", _STICKER.read_bytes(), "application/x-tgsticker")}, chat_id=chat, reply_markup={"remove_keyboard": True})
    if isinstance(sent, dict):
        _sticker_id = sent.get("sticker", {}).get("file_id")


async def _link(chat: int, contact: dict, message_key: str) -> None:
    from services.chat import router
    phone = "+" + contact["phone_number"].lstrip("+")
    async with db.tx() as c:
        await db.run(c, "DELETE FROM telegram_links WHERE phone = :p OR chat_id = :c", p=phone, c=chat)
        await db.run(c, "INSERT INTO telegram_links (phone, chat_id, name, created_at) VALUES (:p, :c, :name, :n)", p=phone, c=chat,
                     name=(contact.get("first_name") or "")[:80] or None, n=clock.utcnow())
    known = await db.scalar("SELECT COUNT(*) FROM workers WHERE phone = :p", p=phone)
    if known:
        await _wave(chat)
    await router.receive(phone, "HELP" if known else "JOIN", channel="telegram", message_key=message_key)


async def _location(phone: str, where: dict) -> None:
    """The phone's own live location counts, but only during a shift."""
    worker = await db.scalar("SELECT w.id FROM workers w JOIN work_sessions s ON s.worker_id = w.id AND s.ended_at IS NULL WHERE w.phone = :p", p=phone)
    if worker:
        area = await areas.nearest(where["latitude"], where["longitude"])
        await db.write("INSERT INTO telemetry_pings (worker_id, lat, lng, pincode, is_mocked, created_at) VALUES (:w, :a, :b, :p, FALSE, :n)",
                       w=worker, a=where["latitude"], b=where["longitude"], p=area and area["pincode"], n=clock.utcnow())


async def handle(update: dict) -> None:
    from services.chat import router
    pressed = update.get("callback_query")
    message = pressed["message"] if pressed else update.get("message") or update.get("edited_message") or {}
    if message.get("chat", {}).get("type") != "private":
        return
    chat = message["chat"]["id"]
    if pressed:
        await _try("answerCallbackQuery", callback_query_id=pressed["id"])
    elif (contact := message.get("contact")) and contact.get("user_id") == message["from"]["id"]:
        await _link(chat, contact, f"tg:{update['update_id']}")  # only the sender's own number, not someone else's contact card
        return
    link = await db.one("SELECT l.phone, l.panel_id, w.id AS worker_id FROM telegram_links l LEFT JOIN workers w ON w.phone = l.phone WHERE l.chat_id = :c", c=chat)
    if link is None:
        if not update.get("edited_message"):
            await call("sendMessage", chat_id=chat, parse_mode="HTML", text="<b>Rain stops work. It shouldn't stop pay.</b>\nGigKavach pays you automatically when the city stops. "
                       "Share your number to begin.",
                       reply_markup={"keyboard": [[{"text": "Share phone number", "request_contact": True, "style": "primary"}]], "resize_keyboard": True, "one_time_keyboard": True})
        return
    phone = link["phone"]
    if message.get("location") and not pressed:
        # A pin can be dropped anywhere on the map, and a forwarded location is somebody else's.
        if message["location"].get("live_period") and not message.get("forward_origin"):
            await _location(phone, message["location"])
        elif not update.get("edited_message"):
            language = await db.scalar("SELECT language FROM workers WHERE phone = :p", p=phone) or "en"
            await _try("sendMessage", chat_id=chat, text=word("location", language))
        return
    if update.get("edited_message"):
        return
    text = pressed["data"] if pressed else message.get("text", "")
    if not text:
        return
    if pressed:
        await _use_panel(phone, message["message_id"])
        if text == "PAY":
            language = (await state.load(phone) or {}).get("language") or await db.scalar("SELECT language FROM workers WHERE phone = :p", p=phone) or "en"
            await _try("editMessageText", chat_id=chat, message_id=message["message_id"], text=f"<b>{word('paying', language)}</b>\n▰▰▰▰▰▰▰▱", parse_mode="HTML")
    elif text.startswith("/"):
        command = text[1:].split()[0].split("@")[0].lower() if len(text) > 1 else ""
        text = COMMANDS.get(command, "HELP") if link["worker_id"] else "JOIN"
        await db.write("UPDATE telegram_links SET panel_id = NULL WHERE phone = :p", p=phone)
    elif await state.load(phone):
        # Answers to a form are removed, so the form stays the only message and the ID number isn't left in the chat.
        await _try("deleteMessage", chat_id=chat, message_id=message["message_id"])
    else:
        await db.write("UPDATE telegram_links SET panel_id = NULL WHERE phone = :p", p=phone)
    await _try("sendChatAction", chat_id=chat, action="upload_photo" if text in ("PAY", "STATUS", "RISK", "REPORT") else "typing")
    await router.receive(phone, text, channel="telegram", message_key=f"tg:{update['update_id']}")


async def _use_panel(phone: str, message_id: int) -> None:
    kind = await db.scalar("SELECT kind FROM messages WHERE phone = :p AND provider_id = :i AND direction = 'out' ORDER BY id DESC LIMIT 1", p=phone, i=message_id)
    await db.write("UPDATE telegram_links SET panel_id = :i WHERE phone = :p", i=None if kind in views.KEEP else message_id, p=phone)


async def poll(offset: int) -> int:
    """Wait for new messages. Telegram keeps unread ones for a day, so a short outage loses none."""
    updates = await call("getUpdates", wait=40, timeout=30, offset=offset, limit=50, allowed_updates=["message", "edited_message", "callback_query"])
    chats: dict[int, list[dict]] = {}
    for u in updates:
        m = (u.get("callback_query") or {}).get("message") or u.get("message") or u.get("edited_message") or {}
        chats.setdefault(m.get("chat", {}).get("id", 0), []).append(u)
    # People are answered side by side, but one person's messages stay in order.
    await asyncio.gather(*(_in_order(theirs) for theirs in chats.values()))
    return max((u["update_id"] + 1 for u in updates), default=offset)


async def _in_order(updates: list[dict]) -> None:
    for update in updates:
        try:
            await handle(update)
        except db.DatabaseDown:
            raise  # the whole batch is fetched again when the database is back; what was already answered is skipped
        except Exception:  # Telegram repeats a batch until it is accepted, so one bad message would stop the bot for everyone
            log.exception("could not handle a Telegram message")


async def listen() -> None:
    """Fetch messages for as long as this scheduler is in charge."""
    await introduce()
    offset = 0
    while True:
        try:
            offset = await poll(offset)
        except (ChannelError, Busy, db.DatabaseDown) as e:
            log.warning("Telegram: %s; trying again", e)
            await asyncio.sleep(3)


async def introduce() -> None:
    """Fill in the bot's command menu and profile, in each language."""
    for language in LANGUAGES:
        code = {} if language == "en" else {"language_code": language}
        await _try("setMyCommands", commands=[{"command": c, "description": word(name, language)} for c, name in COMMANDS.items()], **code)
    await _try("setMyShortDescription", short_description="Income protection for delivery workers. Pays automatically when the city stops.")
    await _try("setMyDescription", description="GigKavach watches rain, heat, air and strikes in your area. When it gets too risky to work, it pays part of your lost "
               "earnings by UPI. You never fill in a claim.\n\nThis is a student project. All payments are pretend.")
    image = _PHOTO.read_bytes()
    known = hashlib.sha256(image).hexdigest()
    if await cache.get("telegram:photo") != known:  # sent only when the picture changes
        if await _try("setMyProfilePhoto", files={"symbol": ("symbol.jpg", image, "image/jpeg")}, photo={"type": "static", "photo": "attach://symbol"}):
            await cache.put("telegram:photo", known, 90 * 86400)
