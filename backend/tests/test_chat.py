import pytest

import db
from datetime import timedelta
from queueing import jobs
from db import seed
from services.chat import router
from services.texts import LANGUAGES
from tests import factories as f
from utils import clock

PHONE = "+910000099999"


@pytest.fixture(autouse=True)
async def areas():
    await seed.ensure_reference()


async def say(text, phone=PHONE):
    """Send a message and return the last reply."""
    await router.receive(phone, text, channel="simulator")
    await jobs.drain()
    return await db.one("SELECT * FROM messages WHERE phone = :p AND direction = 'out' ORDER BY id DESC LIMIT 1", p=phone)


async def join(language="1", phone=PHONE, upi="ravi@upi"):
    for text in ("JOIN", language, "1", "2", "123412341234", upi, "560034, 560038", "2"):
        last = await say(text, phone)
    assert last["kind"] == "ask_payment"
    return await say("PAY", phone)


@pytest.mark.parametrize("n,language", list(enumerate(LANGUAGES, 1)))
async def test_a_worker_can_join_and_pay_in_every_language(n, language):
    assert (await join(str(n)))["kind"] == "onboarding_complete"
    w = await db.one("SELECT * FROM workers WHERE phone = :p", p=PHONE)
    assert (w["language"], w["platform"], w["shift"], w["upi_id"]) == (language, "zomato", "day", "ravi@upi")
    pol = await db.one("SELECT * FROM policies WHERE worker_id = :w", w=w["id"])
    assert pol["plan_code"] == "plus" and pol["status"] == "active"
    assert await db.scalar("SELECT COUNT(*) FROM premium_payments WHERE policy_id = :p", p=pol["id"]) == 1
    assert [r["pincode"] for r in await db.fetch("SELECT pincode FROM worker_pincodes ORDER BY position")] == ["560034", "560038"]


async def test_id_numbers_are_never_stored():
    await join()
    stored = await db.fetch("SELECT body FROM messages") + await db.fetch("SELECT id_masked AS body FROM workers")
    assert not any("123412341234" in r["body"] for r in stored)
    assert await db.scalar("SELECT id_masked FROM workers") == "XXXXXXXX1234"


@pytest.mark.parametrize("so_far,bad,kind", [
    (["JOIN"], "9", "invalid_choice"), (["JOIN", "1", "1", "2"], "123", "invalid_id"),
    (["JOIN", "1", "1", "2", "123412341234"], "nope", "invalid_upi"),
    (["JOIN", "1", "1", "2", "123412341234", "ab@upi"], "999999", "invalid_pincode"),
])
async def test_wrong_answers_are_explained_and_asked_again(so_far, bad, kind):
    for text in so_far:
        step = await say(text)
    reply = await say(bad)
    assert reply["kind"] == kind and step["body"].splitlines()[-1] in reply["body"]


async def test_every_command_answers():
    await join()
    expect = dict(hello="help", STATUS="status_response", SHIFT="ask_shift", LANG="welcome", PROFILE="profile_link", HISTORY="history_link",
                  START="start_link", STOP="shift_stopped", APPEAL="appeal_none", HELP="help", RENEW="ask_plan")
    for text, kind in expect.items():
        assert (await say(text))["kind"] == kind, text
    assert (await say("STOP"))["kind"] == "not_working"


async def test_choices_after_shift_and_lang_work_as_plain_numbers():
    await join()
    await say("SHIFT")
    assert (await say("3"))["kind"] == "shift_updated"
    await say("LANG")
    assert (await say("3"))["body"] == "✅ भाषा हिंदी में बदल गई है।"
    assert await db.scalar("SELECT shift FROM workers") == "night"


async def test_renew_through_chat():
    await join()
    await say("RENEW"); await say("3")
    assert (await say("PAY"))["kind"] == "renewed"
    await say("RENEW")
    assert (await say("1"))["kind"] == "already_renewed"


@pytest.mark.parametrize("text", ["STATUS", "RENEW", "START", "hi"])
async def test_strangers_are_asked_to_join(text):
    assert (await say(text))["kind"] == "not_registered"


async def test_offline_phone_gets_a_text_message_instead():
    await join()
    await db.write("INSERT INTO simulator_phones VALUES (:p, TRUE)", p=PHONE)
    last = await say("STATUS")
    assert last["channel"] == "sms" and last["status"] == "delivered"
    assert await db.scalar("SELECT status FROM messages WHERE kind = 'status_response' AND channel = 'simulator'") == "failed"


async def test_sending_a_upi_id_fixes_a_held_payout():
    await join()
    w = await db.scalar("SELECT id FROM workers")
    p, e = await db.scalar("SELECT id FROM policies"), await f.event()
    c = await f.claim(w, e, p, status="approved", amount=100)
    await db.write("INSERT INTO payouts (id, claim_id, amount, upi_id, status, created_at, updated_at) "
                   "VALUES ('p', :c, 100, 'x@fail', 'on_hold', :n, :n)", c=c, n=clock.utcnow())
    await say("correct@okbank")
    assert await db.scalar("SELECT status FROM payouts") == "paid"


async def test_more_than_five_sign_ups_from_one_network_are_held():
    for i in range(7):
        phone = f"+9100000888{i:02d}"
        for text in ("JOIN", "1", "1", "2", "123412341234", "ab@upi", "560034", "1", "PAY"):
            await router.receive(phone, text, channel="simulator", network="same")
    held = await db.fetch("SELECT status FROM workers ORDER BY created_at, phone")
    assert [r["status"] for r in held] == ["active"] * 5 + ["held"] * 2


async def test_moving_to_a_new_phone_needs_the_same_upi_and_an_admin():
    await join()
    new = "+910000077777"
    assert (await say(f"MOVE {PHONE} wrong@upi", new))["kind"] == "not_registered"
    assert (await say(f"MOVE {PHONE} ravi@upi", new))["kind"] == "move_requested"
    assert await db.scalar("SELECT phone FROM workers") == PHONE  # nothing changes until approved


async def test_only_start_to_stop_is_recorded_as_work():
    await join()
    t = clock.utcnow()
    clock.set_fixed(t); await say("START")
    clock.set_fixed(t + timedelta(hours=1)); await say("STOP")
    row = await db.one("SELECT started_at, ended_at FROM work_sessions")
    assert row["ended_at"] - row["started_at"] == timedelta(hours=1)


async def test_the_same_message_delivered_twice_is_answered_once():
    for _ in range(2):
        await router.receive(PHONE, "HELP", channel="simulator", message_key="tg:1")
    assert await db.scalar("SELECT COUNT(*) FROM messages WHERE direction = 'in'") == 1
    assert await db.scalar("SELECT COUNT(*) FROM messages WHERE direction = 'out'") == 1
