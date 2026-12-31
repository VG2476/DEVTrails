"""The Telegram bot, against a stand-in for Telegram's servers."""
import asyncio
import gzip
import io
import json
import re
from datetime import timedelta

import httpx
import pytest
from PIL import Image

import db
from channels import telegram
from channels.telegram import TelegramChannel
from config.settings import get_settings
from db import seed
from queueing import jobs
from services import demo, messaging
from services.chat import brand, cards, labels, router, views
from services.texts import LANGUAGES, TEXTS
from tests.test_texts import BLOCKS
from utils import clock

PHONE, CHAT, SIM = "+919800000001", 77, "+910000099999"


class FakeTelegram:
    """Keeps the chat as a phone would show it."""
    def __init__(self):
        self.calls, self.chat, self.next, self.fail, self.busy, self.retry_after = [], {}, 100, {}, 0, 1

    def handle(self, request):
        method = request.url.path.rsplit("/", 1)[1]
        if request.headers["content-type"].startswith("multipart"):
            parts = re.findall(rb'name="([^"]+)"(?:; filename="[^"]+")?\r\n(?:Content-[^\r]+\r\n)*\r\n(.*?)\r\n--', request.content, re.S)
            body = {k.decode(): v for k, v in parts}
            body = {k: v if k in ("sticker", "card", "symbol") or (k == "photo" and method != "setMyProfilePhoto") else v.decode() for k, v in body.items()}
            for k in ("reply_markup", "media"):
                if k in body:
                    body[k] = json.loads(body[k])
        else:
            body = json.loads(request.content)
        self.calls.append((method, body))
        if self.busy:
            self.busy -= 1
            return httpx.Response(429, json={"ok": False, "description": "Too Many Requests", "parameters": {"retry_after": self.retry_after}})
        if why := self.fail.pop(method, None):
            return httpx.Response(400, json={"ok": False, "description": why})
        result = True
        if method in ("sendMessage", "sendPhoto", "sendSticker"):
            self.next += 1
            self.chat[self.next] = (method, body)
            result = {"message_id": self.next}
        elif method.startswith("editMessage"):
            self.chat[int(body["message_id"])] = (method, body)
        elif method == "deleteMessage":
            self.chat.pop(int(body["message_id"]), None)
        return httpx.Response(200, json={"ok": True, "result": result})

    def buttons(self, message_id=None):
        body = self.chat[message_id or max(self.chat)][1]
        return [b for row in body["reply_markup"]["inline_keyboard"] for b in row]

    def text(self, message_id=None):
        body = self.chat[message_id or max(self.chat)][1]
        return body.get("text") or body.get("caption") or body["media"]["caption"]


@pytest.fixture
async def tg(monkeypatch):
    await seed.ensure_reference()
    fake = FakeTelegram()
    monkeypatch.setattr(telegram, "_transport", httpx.MockTransport(fake.handle))
    monkeypatch.setattr(get_settings(), "CHAT_CHANNEL", "telegram")
    fake.update = 0

    async def send(**what):
        fake.update += 1
        await telegram.handle({"update_id": fake.update, **what})
        await jobs.drain()

    async def say(text):
        fake.next += 1
        fake.chat[fake.next] = ("theirs", {"text": text})
        await send(message={"message_id": fake.next, "chat": {"id": CHAT, "type": "private"}, "from": {"id": CHAT}, "text": text})

    async def press(data, message_id=None):
        m = message_id or max(fake.chat)
        assert data in [b.get("callback_data") for b in fake.buttons(m)], (data, fake.buttons(m))
        await send(callback_query={"id": "1", "data": data, "message": {"message_id": m, "chat": {"id": CHAT, "type": "private"}, "from": {"id": 1}}})

    async def link():
        await send(message={"message_id": 1, "chat": {"id": CHAT, "type": "private"}, "from": {"id": CHAT},
                            "contact": {"user_id": CHAT, "phone_number": PHONE[1:], "first_name": "Asha <3"}})
    fake.send, fake.say, fake.press, fake.link = send, say, press, link
    return fake


async def join(tg):
    await tg.link()
    for data in ("1", "1", "2"):
        await tg.press(data)
    await tg.say("1234 1234 1234")
    await tg.say("asha@upi")
    for data in ("CITY Bengaluru", "+560034", "+560038", "DONE", "3", "PAY"):
        await tg.press(data)


async def test_sign_up_is_one_message_that_becomes_a_card(tg):
    await join(tg)
    kinds = [m for m, _ in tg.chat.values()]
    assert kinds == ["sendSticker", "editMessageMedia"]  # nothing else is left in the chat, not even the ID number
    card = tg.chat[max(tg.chat)][1]
    assert Image.open(io.BytesIO(card["card"])).size == cards.SIZE
    w = await db.one("SELECT * FROM workers WHERE phone = :p", p=PHONE)
    assert w["name"] == "Worker 0001" and w["id_masked"] == "XXXXXXXX1234"
    assert await db.fetch("SELECT pincode FROM worker_pincodes ORDER BY pincode") == [{"pincode": "560034"}, {"pincode": "560038"}]


async def test_each_step_shows_progress_and_can_go_back(tg):
    await tg.link()
    assert "Step 1 of 8" in tg.text() and "BACK" not in [b.get("callback_data") for b in tg.buttons()]
    rows = tg.chat[max(tg.chat)][1]["reply_markup"]["inline_keyboard"]
    assert max(len(r) for r in rows) == 2
    assert "1️⃣" not in tg.text()  # the buttons already say it
    await tg.press("1")
    await tg.press("2")
    assert "Step 3 of 8" in tg.text()
    await tg.press("BACK")
    assert "Step 2 of 8" in tg.text() and "Swiggy" in [b["text"] for b in tg.buttons()]
    await tg.press("BACK")
    await tg.press("3")
    assert "8 में से चरण 2" in tg.text()


async def test_a_wrong_answer_is_explained_in_place(tg):
    await tg.link()
    for data in ("1", "1", "2"):
        await tg.press(data)
    before = len(tg.chat)
    await tg.say("12")
    assert "exactly 12 digits" in tg.text() and "Step 4 of 8" in tg.text() and len(tg.chat) == before


async def test_menus_edit_one_message_but_cards_worth_keeping_stay(tg):
    await join(tg)
    card = max(tg.chat)
    await tg.press("STATUS")
    status = max(tg.chat)
    assert status != card and card in tg.chat
    await tg.press("RISK")
    await tg.press("REPORT")
    assert max(tg.chat) == status and tg.chat[status][0] == "editMessageMedia"


async def test_a_panel_that_can_no_longer_be_edited_is_replaced(tg):
    await tg.link()
    old = max(tg.chat)
    tg.fail["editMessageText"] = "Bad Request: message can't be edited"
    await tg.press("1")
    assert max(tg.chat) > old and old not in tg.chat and "Step 2" in tg.text()


async def test_an_unchanged_panel_is_not_an_error(tg):
    await tg.link()
    tg.fail["editMessageText"] = "Bad Request: message is not modified"
    await tg.press("1")
    assert await db.scalar("SELECT COUNT(*) FROM messages WHERE channel = 'sms'") == 0


async def test_a_storm_updates_one_timeline_and_sends_one_receipt(tg):
    await join(tg)
    assert await demo.skip_wait(PHONE) is False  # visitors can't change a real person's cover
    assert await demo.skip_wait(PHONE, admin=True)
    before = max(tg.chat)
    await demo.start("560034", "storm", 2)
    await jobs.drain()
    clock.set_fixed(clock.utcnow() + timedelta(seconds=10))
    await jobs.drain()
    new = {k: v for k, v in tg.chat.items() if k > before}
    assert len(new) == 2, [(m, b.get("caption")) for m, b in new.values()]
    timeline, receipt = sorted(new)
    assert tg.chat[timeline][0] == "editMessageCaption" and "Paid" in tg.text(timeline)
    assert tg.chat[receipt][0] == "sendPhoto" and "₹" in tg.text(receipt) and "<blockquote expandable>" in tg.text(receipt)


async def test_simulator_phones_keep_working_while_telegram_is_on(tg):
    await router.receive(SIM, "JOIN", channel="simulator")
    await jobs.drain()
    m = await db.one("SELECT channel, status FROM messages WHERE phone = :p AND direction = 'out'", p=SIM)
    assert m == {"channel": "simulator", "status": "delivered"} and not tg.calls


async def test_only_your_own_contact_card_links(tg):
    await tg.say("hello")
    assert tg.chat[max(tg.chat)][1]["reply_markup"]["keyboard"][0][0]["request_contact"] is True
    await tg.send(message={"message_id": 5, "chat": {"id": CHAT, "type": "private"}, "from": {"id": CHAT}, "contact": {"user_id": 5, "phone_number": "919"}})
    assert await db.scalar("SELECT COUNT(*) FROM telegram_links") == 0


async def test_slash_start_opens_the_menu_and_does_not_start_a_shift(tg):
    await join(tg)
    await tg.say("/start")
    assert await db.scalar("SELECT COUNT(*) FROM work_sessions") == 0
    await tg.say("/begin")
    assert await db.scalar("SELECT COUNT(*) FROM work_sessions WHERE ended_at IS NULL") == 1


async def test_live_location_counts_only_during_a_shift(tg):
    await join(tg)
    here = {"message_id": 9, "chat": {"id": CHAT, "type": "private"}, "from": {"id": CHAT}, "location": {"latitude": 12.935, "longitude": 77.624, "live_period": 3600}}
    await tg.send(message=here)
    assert await db.scalar("SELECT COUNT(*) FROM telemetry_pings") == 0
    await tg.say("/begin")
    await tg.send(edited_message=here)
    assert await db.scalar("SELECT pincode FROM telemetry_pings") == "560034"


@pytest.mark.parametrize("why,change", [
    ("a pin dropped by hand", dict(location={"latitude": 12.935, "longitude": 77.624})),
    ("somebody else's location, forwarded", dict(forward_origin={"type": "user"}, location={"latitude": 12.935, "longitude": 77.624, "live_period": 3600}))])
async def test_only_the_phones_own_live_location_counts(tg, why, change):
    await join(tg)
    await tg.say("/begin")
    await tg.send(message={"message_id": 9, "chat": {"id": CHAT, "type": "private"}, "from": {"id": CHAT}, **change})
    assert await db.scalar("SELECT COUNT(*) FROM telemetry_pings") == 0, why
    assert "Share live location" in tg.text()


async def test_local_links_are_left_out_because_telegram_refuses_them(tg, monkeypatch):
    await join(tg)
    await tg.press("STATUS")
    await tg.press("REPORT")
    await tg.press("HISTORY")
    assert not [b for b in tg.buttons() if "url" in b] and "localhost" not in tg.text()
    monkeypatch.setattr(get_settings(), "PUBLIC_WEB_URL", "https://example.com")
    await tg.press("REPORT")
    await tg.press("HISTORY")
    assert [b for b in tg.buttons() if b.get("url", "").startswith("https://example.com/link/")]


def test_every_message_has_a_view():
    missing = [k for k in TEXTS if not views.known(k)]
    assert not missing


@pytest.mark.parametrize("key", list(labels.WORDS))
def test_labels_are_complete_and_not_mixed(key):
    words = labels.WORDS[key]
    assert len(words) == len(LANGUAGES)
    fields = [sorted(re.findall(r"{(\w+)}", w)) for w in words]
    assert all(f == fields[0] for f in fields)
    for lang, w in zip(LANGUAGES, words):
        low, high = BLOCKS[lang]
        assert not [c for c in w if 0x0900 <= ord(c) <= 0x0D7F and not low <= ord(c) <= high], (lang, w)


@pytest.mark.parametrize("name", sorted(cards.CARDS))
@pytest.mark.parametrize("language", LANGUAGES)
def test_every_card_draws_small_enough_for_slow_phones(name, language):
    image = cards.draw(name, language, cards.SAMPLES[name])
    assert Image.open(io.BytesIO(image)).size == cards.SIZE and len(image) < 90_000


async def test_the_simulator_shows_the_same_design(tg):
    for text in ("JOIN", "1"):
        await router.receive(SIM, text, channel="simulator")
        await jobs.drain()
    m = await db.one("SELECT * FROM messages WHERE phone = :p AND direction = 'out' ORDER BY id DESC LIMIT 1", p=SIM)
    v = views.as_json(await views.build(m))
    assert v["step"] == [2, 8] and v["rows"][0][0] == {"label": "Zomato", "send": "1", "style": None, "url": None}


async def test_the_price_shown_is_the_price_charged(tg):
    await tg.link()
    for data in ("1", "1", "2", "4812 0099 0001", "demo0001@upi", "CITY Bengaluru", "+560034", "DONE", "3"):
        await tg.press(data)
    shown = re.search(r"₹(\d+)", tg.text())[1]
    await tg.press("PAY")
    assert float(await db.scalar("SELECT premium FROM policies")) == float(shown)


async def test_too_many_messages_waits_and_tries_again(tg, monkeypatch):
    waits = []

    async def sleep(seconds):
        waits.append(seconds)
    monkeypatch.setattr(telegram, "_pause", sleep, raising=False)
    tg.busy = 2
    await tg.link()
    assert "Step 1 of 8" in tg.text() and waits and await db.scalar("SELECT COUNT(*) FROM messages WHERE channel = 'sms'") == 0


async def test_a_batch_answers_different_people_at_the_same_time(monkeypatch):
    running, most = 0, 0
    order = []

    async def slow(update):
        nonlocal running, most
        running += 1
        most = max(most, running)
        await asyncio.sleep(0.02)
        order.append((update["message"]["chat"]["id"], update["update_id"]))
        running -= 1

    async def updates(method, **body):
        return [{"update_id": i, "message": {"chat": {"id": i % 3}}} for i in range(9)]
    monkeypatch.setattr(telegram, "handle", slow)
    monkeypatch.setattr(telegram, "call", updates)
    assert await telegram.poll(0) == 9
    assert most == 3 and all([u for c, u in order if c == chat] == sorted(u for c, u in order if c == chat) for chat in range(3))


async def _one_message(tg, retry_after):
    """Deliver one message while Telegram says to wait, as a worker would."""
    await tg.link()
    tg.calls.clear()
    tg.busy, tg.retry_after = 1, retry_after
    async with db.tx() as c:
        await messaging.queue_text(c, PHONE, "Hello", kind="note", key="busy")
    m = await db.one("SELECT id FROM messages WHERE dedupe_key = 'busy'")
    await messaging.deliver({"message_id": m["id"]})
    return m["id"]


async def test_two_quick_commands_are_answered_in_order_even_by_two_workers(tg, monkeypatch):
    await join(tg)
    for n, text in enumerate(("/cover", "/week"), 700):
        await telegram.handle({"update_id": n, "message": {"message_id": n, "chat": {"id": CHAT, "type": "private"}, "from": {"id": CHAT}, "text": text}})
    first, second = [r["id"] for r in await db.fetch("SELECT id FROM messages WHERE status = 'queued' ORDER BY id")]
    slow = TelegramChannel.send

    async def send(self, m):
        if m["id"] == first:
            await asyncio.sleep(0.4)  # the first worker is busy for a moment
        return await slow(self, m)
    monkeypatch.setattr(TelegramChannel, "send", send)
    await asyncio.gather(messaging.deliver({"message_id": second}), messaging.deliver({"message_id": first}))
    assert "HISTORY" in [b.get("callback_data") for b in tg.buttons()]  # the newest message answers the newest command
    assert await db.scalar("SELECT COUNT(*) FROM messages WHERE status = 'queued'") == 0


async def test_a_message_that_is_stuck_does_not_hold_up_the_next_one_for_long(tg, monkeypatch):
    await join(tg)
    await db.write("INSERT INTO messages (phone, direction, channel, kind, body, status, created_at) VALUES (:p, 'out', 'telegram', 'help', 'x', 'queued', :n)", p=PHONE, n=clock.utcnow())
    monkeypatch.setattr(messaging, "IN_ORDER_SECONDS", 0.3)
    await tg.say("/week")
    assert "HISTORY" in [b.get("callback_data") for b in tg.buttons()]


async def test_a_message_the_bot_cannot_handle_is_left_behind_and_everyone_else_is_answered(tg, monkeypatch):
    """Telegram repeats a batch until it is accepted, so one bad message must never stop the batch."""
    await join(tg)
    person = lambda chat, **what: {"message_id": 1, "chat": {"id": chat, "type": "private"}, "from": {"id": chat}, **what}
    batch = [{"update_id": 900, "message": person(5, contact={"user_id": 5, "phone_number": "9" * 40})}, {"update_id": 901, "callback_query": None}, {"update_id": 902, "message": person(CHAT, text="/week")}]
    handle = tg.handle

    def with_updates(request):
        return httpx.Response(200, json={"ok": True, "result": batch}) if request.url.path.endswith("getUpdates") else handle(request)
    monkeypatch.setattr(telegram, "_transport", httpx.MockTransport(with_updates))
    assert await telegram.poll(900) == 903
    await jobs.drain()
    assert await db.scalar("SELECT COUNT(*) FROM messages WHERE phone = :p AND kind = 'week_report'", p=PHONE) == 1


async def test_a_batch_repeated_after_a_database_outage_does_not_restart_a_sign_up(tg):
    contact = {"update_id": 50, "message": {"message_id": 1, "chat": {"id": CHAT, "type": "private"}, "from": {"id": CHAT}, "contact": {"user_id": CHAT, "phone_number": PHONE[1:]}}}
    await telegram.handle(contact)
    await jobs.drain()
    await tg.press("1")
    await telegram.handle(contact)
    await jobs.drain()
    assert "Step 2 of 8" in tg.text()


async def test_a_long_wait_goes_back_in_the_queue_and_is_never_slept_through(tg, monkeypatch):
    slept = []

    async def sleep(seconds):
        slept.append(seconds)
    monkeypatch.setattr(telegram, "_pause", sleep)
    i = await _one_message(tg, retry_after=120)
    assert sum(slept) <= 10  # a job's lock lasts 60 seconds; sleeping past it would send twice
    m = await db.one("SELECT status, channel FROM messages WHERE id = :i", i=i)
    assert (m["status"], m["channel"]) == ("queued", "telegram")
    later = await db.one("SELECT available_at, payload FROM outbox WHERE job = 'messages.deliver' AND dedupe_key = :k", k=f"msg:{i}:1")
    assert (later["available_at"] - clock.utcnow()).total_seconds() > 100
    await messaging.deliver(db.loads(later["payload"]))
    assert (await db.one("SELECT status FROM messages WHERE id = :i", i=i))["status"] == "delivered"


async def test_a_message_that_can_never_go_out_ends_as_sms(tg, monkeypatch):
    async def sleep(seconds):
        pass
    monkeypatch.setattr(telegram, "_pause", sleep)
    i = await _one_message(tg, retry_after=120)
    tg.busy = 1
    await messaging.deliver({"message_id": i, "again": 10})
    assert await db.scalar("SELECT COUNT(*) FROM messages WHERE dedupe_key = :k", k=f"sms:{i}") == 1


async def test_a_claim_update_that_fails_never_sends_the_alert_twice(tg, monkeypatch):
    await tg.link()
    tg.calls.clear()
    first = views.View(title="Storm", lines=[], timeline=[("now", "Checking")])
    moved = views.View(title="Storm", lines=[], timeline=[("done", "Checking")])
    answers = [first, moved, moved]

    async def build(m):
        return answers.pop(0) if len(answers) > 1 else answers[0]
    monkeypatch.setattr(views, "build", build)
    async with db.tx() as c:
        await messaging.queue_text(c, PHONE, "Storm", kind="note", key="storm")
    i = await db.scalar("SELECT id FROM messages WHERE dedupe_key = 'storm'")
    tg.fail["editMessageCaption"] = "Internal error"
    await messaging.deliver({"message_id": i})
    assert (await db.one("SELECT status FROM messages WHERE id = :i", i=i))["status"] == "delivered"
    assert await db.scalar("SELECT COUNT(*) FROM messages WHERE channel = 'sms'") == 0
    assert await db.scalar("SELECT COUNT(*) FROM outbox WHERE job = 'messages.refresh'") == 1


async def test_all_workers_together_stay_under_telegrams_limit(tg, monkeypatch):
    """50 messages at once are spread out before Telegram has to complain.

    Counted when the limit lets each one go, because a slow computer can hold several back and deliver them together."""
    import time
    from collections import Counter
    let_go = Counter()
    ask = telegram.cache.attempt

    async def attempt(count):
        now = time.time()
        n = await ask(count)
        if n is None or n <= telegram.PER_SLOT:
            let_go[int(now)] += 1
        return n
    monkeypatch.setattr(telegram.cache, "attempt", attempt)
    tg.calls.clear()
    await asyncio.gather(*(telegram.call("sendMessage", chat_id=1, text=str(i)) for i in range(50)))
    assert len(tg.calls) == sum(let_go.values()) == 50 and max(let_go.values()) <= 27


async def test_a_name_from_telegram_stays_on_that_persons_own_card(tg, monkeypatch):
    """The dashboard is open to demo visitors, so it never gets the real name."""
    drawn = []
    monkeypatch.setattr(cards, "draw", lambda name, language, data, _draw=cards.draw: drawn.append((name, data)) or _draw(name, language, data))
    await join(tg)
    assert [d["name"] for n, d in drawn if n == "member"] == ["Asha <3"]
    assert await db.scalar("SELECT COUNT(*) FROM workers WHERE name LIKE 'Asha%'") == 0


def test_the_symbol_is_one_drawing_on_the_cards_the_sticker_and_the_profile_photo():
    x, y = 84, 72  # where the header of every card puts it
    for name in ("member", "alert"):
        image = Image.open(io.BytesIO(cards.draw(name, "en", cards.SAMPLES[name])))
        r, g, b = image.getpixel((x, y))
        assert r > 220 and g < 160, f"{name}: the box in the middle is orange"
    assets = telegram._STICKER.parent
    sticker = assets / "welcome.tgs"
    drawing = json.loads(gzip.decompress(sticker.read_bytes()))
    assert sticker.stat().st_size < 64_000 and (drawing["w"], drawing["h"], drawing["fr"]) == (512, 512, 60) and drawing["op"] <= 180
    assert drawing == brand.sticker(), "run: python -m tools.make_brand"
    photo = Image.open(assets / "bot-photo.jpg")
    assert photo.size == (640, 640) and photo.getpixel((320, 320))[0] > 220


async def test_the_bot_puts_the_symbol_on_its_profile_only_once(tg):
    for _ in range(2):
        await telegram.introduce()
    sent = [b for m, b in tg.calls if m == "setMyProfilePhoto"]
    assert len(sent) == 1 and json.loads(sent[0]["photo"]) == {"type": "static", "photo": "attach://symbol"}
    assert Image.open(io.BytesIO(sent[0]["symbol"])).size == (640, 640)


async def test_a_refused_profile_photo_is_tried_again_next_time(tg):
    tg.fail["setMyProfilePhoto"] = "nope"
    await telegram.introduce()
    await telegram.introduce()
    assert [m for m, _ in tg.calls].count("setMyProfilePhoto") == 2
