"""Takes one incoming message, decides who should answer it, and queues the reply."""
import re

import cache
import db
from services import messaging
from services.chat import commands, signup, state
from services.texts import render
from utils import clock

_LONG_NUMBER = re.compile(r"(?<!\+)\b(?:\d[ -]?){8}(\d{4})\b")


def mask_ids(text: str) -> str:
    """Hide anything that looks like a 12-digit ID before it is saved."""
    return _LONG_NUMBER.sub(r"XXXXXXXX\1", text)


async def receive(phone: str, text: str, channel: str, network: str | None = None, message_key: str | None = None) -> None:
    text = text.strip()[:500]
    async with db.tx() as c:
        r = await db.run(c, "INSERT IGNORE INTO messages (phone, direction, channel, kind, body, status, dedupe_key, created_at) VALUES "
                            "(:p, 'in', :ch, 'chat', :b, 'read', :k, :n)",
                         p=phone, ch=channel, b=mask_ids(text), k=message_key, n=clock.utcnow())
        if r.rowcount != 1:
            return  # the same message arrived twice
        await db.run(c, "UPDATE messages SET status = 'read' WHERE phone = :p AND direction = 'out' AND status = 'delivered'", p=phone)
    worker = await db.one("SELECT * FROM workers WHERE phone = :p", p=phone)
    kind, language, values, error, error_values = await _answer(phone, text, worker, network, channel == "simulator")
    body, buttons = render(kind, language, **values)
    data = dict(values, view=kind, language=language, error=error)
    if error:
        body, kind = f"{render(error, language, **error_values)[0]}\n\n{body}", error
    async with db.tx() as c:
        await messaging.queue_text(c, phone, body, kind=kind, worker_id=worker and worker["id"], buttons=buttons, data=data)
    await cache.publish("chat", phone=phone)


async def _answer(phone, text, worker, network, sample):
    plain = lambda reply: (*reply, None, {})
    word, _, rest = text.partition(" ")
    word = word.upper()
    s = await state.load(phone)
    if worker is None:
        if word == "JOIN":
            return plain(await signup.start(phone))
        if word == "MOVE" and await commands.request_move(phone, rest):
            return plain(("move_requested", "en", {}))
        if s and s.get("flow") == "signup":
            return await signup.answer(phone, text, s, network, sample)
        return plain(("not_registered", s["language"] if s and "language" in s else "en", {}))
    if word == "JOIN":
        return plain(("already_onboarded", worker["language"], {}))
    if word in commands.COMMANDS:
        return plain(await commands.COMMANDS[word](worker, rest))
    if signup.UPI.match(text):
        return plain(await commands.fix_upi(worker, text))
    flow = (s or {}).get("flow")
    if flow == "renew":
        return plain(await commands.continue_renewal(worker, text, s))
    if flow == "shift":
        return plain(await commands.shift(worker, text))
    if flow == "language":
        return plain(await commands.language(worker, text))
    return plain(await commands.help_(worker, ""))
