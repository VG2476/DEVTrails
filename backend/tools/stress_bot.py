"""Stress test for the Telegram bot: many people at once, against a stand-in that behaves like Telegram on a bad day.

It uses its own test database and never contacts Telegram. Run it with scripts/stress-bot.sh [people].
"""
import asyncio
import json
import os
import random
import statistics
import sys
import time
from collections import Counter, deque

PEOPLE = int(sys.argv[1]) if len(sys.argv) > 1 else 60
AT_ONCE = int(sys.argv[2]) if len(sys.argv) > 2 else 40
os.environ.update(APP_ENV="test", MYSQL_DATABASE="gigkavach_test_stress", REDIS_DB="15", LIVE_SIGNALS="false", CHAT_CHANNEL="telegram",
                  TELEGRAM_BOT_TOKEN="0:stress", PUBLIC_WEB_URL="http://localhost:8080")

import httpx

import cache
import db
from channels import telegram
from db import migrate, seed
import run_worker
from queueing import jobs, streams
from services import demo
from utils import clock

chats: dict[int, dict[int, dict]] = {}
seen, sent_at, effects, waits = Counter(), deque(), Counter(), {}
next_id = 1000
dice = random.Random(481)
trouble = True


def field(request, name):
    body = request.content
    if request.headers["content-type"].startswith("application/json"):
        return json.loads(body).get(name)
    mark = f'name="{name}"'.encode()
    at = body.find(mark)
    if at < 0:
        return None
    start = body.index(b"\r\n\r\n", at) + 4
    return body[start:body.index(b"\r\n--", start)].decode("utf-8", "replace")


async def pretend(request: httpx.Request) -> httpx.Response:
    """20-90 ms per call, 30 messages a second at most, and 2% of calls fail in some way."""
    global next_id
    method = request.url.path.rsplit("/", 1)[1]
    seen[method] += 1
    await asyncio.sleep(dice.uniform(0.02, 0.09))
    now = time.perf_counter()
    if method.startswith(("send", "edit")) and method != "sendChatAction":
        while sent_at and now - sent_at[0] > 1:
            sent_at.popleft()
        if len(sent_at) >= 30:
            seen["told to wait"] += 1
            return httpx.Response(429, json={"ok": False, "description": "Too Many Requests", "parameters": {"retry_after": 1}})
        sent_at.append(now)
    if trouble and method in ("sendChatAction", "answerCallbackQuery", "editMessageText") and dice.random() < 0.02:
        seen["made to fail"] += 1
        return httpx.Response(400, json={"ok": False, "description": "Bad Request: message can't be edited"})
    chat, result = int(field(request, "chat_id") or 0), True
    if not chat:
        return httpx.Response(200, json={"ok": True, "result": True})
    box = chats.setdefault(chat, {})
    if method in ("sendMessage", "sendPhoto", "sendSticker"):
        next_id += 1
        box[next_id] = dict(method=method, markup=field(request, "reply_markup"), text=field(request, "text") or field(request, "caption") or "")
        result = {"message_id": next_id}
    elif method.startswith("editMessage"):
        i = int(field(request, "message_id"))
        if i not in box:
            return httpx.Response(400, json={"ok": False, "description": "Bad Request: message to edit not found"})
        media = field(request, "media")
        media = json.loads(media) if isinstance(media, str) else media
        box[i] = dict(method=method, markup=field(request, "reply_markup"), text=field(request, "text") or field(request, "caption") or (media or {}).get("caption", ""))
    elif method == "deleteMessage":
        box.pop(int(field(request, "message_id")), None)
    if chat in waits and method in ("editMessageText", "editMessageMedia", "sendMessage", "sendPhoto"):
        waits.pop(chat).set()
    return httpx.Response(200, json={"ok": True, "result": result})


update_id = 0


async def person(n: int, replies: list[float]) -> None:
    """Signs up with a few mistakes, double taps and nonsense on the way."""
    global update_id
    chat, phone, mood = 5000 + n, f"9198{n:08d}", random.Random(n)

    async def give(times=1, **what):
        global update_id
        waits[chat] = answered = asyncio.Event()
        began = time.perf_counter()
        for _ in range(times):
            update_id += 1
            await telegram.handle({"update_id": update_id, **what})
        try:
            await asyncio.wait_for(answered.wait(), 30)
            replies.append(time.perf_counter() - began)
        except asyncio.TimeoutError:
            seen["no reply in 30 s"] += 1
        waits.pop(chat, None)

    who = {"id": chat, "type": "private"}
    say = lambda t: give(message={"message_id": 1, "chat": who, "from": {"id": chat}, "text": t})

    async def tap(data, times=1):
        await give(times, callback_query={"id": "1", "data": data, "from": {"id": chat}, "message": {"message_id": max(chats[chat]), "chat": who}})

    await give(message={"message_id": 1, "chat": who, "from": {"id": chat}, "contact": {"user_id": chat, "phone_number": phone, "first_name": mood.choice(("Asha", "<b>", "रवि", "🛵" * 30))}})
    await tap(str(mood.randint(1, 5)), times=mood.choice((1, 1, 2)) if mood.random() < 0.1 else 1)
    if mood.random() < 0.3:
        await tap("BACK")
        await tap("1")
    # Read where the form really is each time, as a person would, instead of trusting a script.
    from services.chat import state
    answers = dict(language="1", platform="1", shift="2", id="123412341234", upi=f"p{n}@upi", plan=str(mood.randint(1, 3)), pay="PAY")
    for _ in range(40):
        s = await state.load("+" + phone)
        if not s:
            break
        step = s["step"]
        if mood.random() < 0.08:
            await say(mood.choice(("??", "12", "'; DROP TABLE workers; --", "क्या?", "x" * 600, "0")))
            continue
        if step == "pincodes":
            await tap("CITY Bengaluru") if not s.get("city") else await tap("DONE") if "560034" in s.get("picked", []) else await tap("+560034")
        elif step in ("id", "upi"):
            await say(answers[step])
        else:
            await tap(answers[step], times=2 if step == "pay" and mood.random() < 0.3 else 1)


async def workers(stop: asyncio.Event) -> None:
    """What two worker programs run."""
    await streams.ensure_groups()
    await asyncio.gather(*(run_worker.keep(w, stop) for _ in range(2) for w in (run_worker.relay, *map(run_worker.consume, jobs.TOPICS))))


UNSENT = "SELECT COUNT(*) FROM outbox WHERE topic = 'messages' AND status IN ('pending', 'queued')"


async def main() -> int:
    global trouble
    telegram._transport = httpx.MockTransport(pretend)
    await migrate.recreate_test_database()
    await cache.client().flushdb()
    await seed.ensure_reference()
    stop, replies = asyncio.Event(), []
    crew = asyncio.create_task(workers(stop))
    began = time.perf_counter()
    gate = asyncio.Semaphore(AT_ONCE)

    async def visit(n):
        async with gate:
            await person(n, replies)
    results = await asyncio.gather(*(visit(n) for n in range(PEOPLE)), return_exceptions=True)
    crashed = [r for r in results if isinstance(r, BaseException)]
    while await db.scalar("SELECT COUNT(*) FROM outbox WHERE status IN ('pending', 'queued')"):
        await asyncio.sleep(0.1)
    joined, took = await db.scalar("SELECT COUNT(*) FROM workers"), time.perf_counter() - began
    print(f"Sign-ups finished          {joined} of {PEOPLE} in {took:.0f} s, {AT_ONCE} at once")
    print(f"Reply time                 half within {statistics.median(replies) * 1000:.0f} ms, 95% within {statistics.quantiles(replies, n=20)[-1] * 1000:.0f} ms, over {len(replies)} messages")
    trouble = False

    await db.write("UPDATE policies SET covers_from = covers_from - INTERVAL 8 DAY")
    storm = time.perf_counter()
    await demo.start("560034", "storm", 2)
    while time.perf_counter() - storm < 150:
        await asyncio.sleep(0.25)
        done = await db.scalar("SELECT COUNT(*) FROM messages WHERE kind = 'payout_sent' AND status IN ('delivered', 'read')")
        if done >= joined and not await db.scalar(UNSENT):
            break
    paid = await db.scalar("SELECT COUNT(DISTINCT c.worker_id) FROM payouts p JOIN claims c ON c.id = p.claim_id WHERE p.status = 'paid'")
    twice = await db.scalar("SELECT COUNT(*) FROM (SELECT claim_id FROM payouts GROUP BY claim_id, part HAVING COUNT(*) > 1) x")
    print(f"Storm for everyone         {paid} of {joined} paid and told in {time.perf_counter() - storm:.0f} s")
    stop.set()
    await crew
    receipts = [sum("<blockquote expandable>" in m["text"] for m in box.values()) for box in chats.values()]
    timelines = [sum("●" in m["text"] and "₹" in m["text"] for m in box.values()) for box in chats.values()]
    sms = await db.scalar("SELECT COUNT(*) FROM messages WHERE channel = 'sms'")
    dead = await db.scalar("SELECT COUNT(*) FROM outbox WHERE status = 'dead'")
    policies = await db.scalar("SELECT COUNT(*) FROM policies")
    checks = {
        "Nobody's sign-up crashed or stalled": not crashed and joined == PEOPLE and not seen["no reply in 30 s"],
        "Double taps on Pay charged once": policies == joined,
        "Everyone covered was paid once": paid == joined and not twice,
        "One receipt each": all(r == 1 for r in receipts),
        "One claim timeline each, ending at Paid": all(t == 1 for t in timelines),
        "No message lost or sent as SMS instead": not sms and not dead,
    }
    print(f"Calls to Telegram          {sum(v for k, v in seen.items() if k[0].islower() and ' ' not in k)}, told to wait {seen['told to wait']} times, {seen['made to fail']} made to fail")
    for name, ok in checks.items():
        print(f"{'PASS' if ok else 'FAIL'}  {name}")
    if crashed:
        print("First crash:", repr(crashed[0])[:400])
    if not all(checks.values()):
        print("receipts", Counter(receipts), "timelines", Counter(timelines), "sms", sms, "dead", dead, "policies", policies, "no reply", seen["no reply in 30 s"])
        for r in await db.fetch("SELECT kind, error, COUNT(*) AS n FROM messages WHERE error IS NOT NULL GROUP BY 1, 2 LIMIT 5"):
            print(r)
        for r in await db.fetch("SELECT job, last_error, COUNT(*) AS n FROM outbox WHERE status = 'dead' GROUP BY 1, 2 LIMIT 5"):
            print(r)
    await db.dispose()
    return 0 if all(checks.values()) else 1


sys.exit(asyncio.run(main()))
