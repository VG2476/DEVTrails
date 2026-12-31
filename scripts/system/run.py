"""The whole-system test. Start it with scripts/test-system.sh."""
import hashlib
import hmac
import json
import os
import re
import subprocess
import sys
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

from lib import APPS, ENV, OUTSIDE, ROOT, SITE, Person, all_paid, api, check_weather, docker, finished, get, healthy, http, one, outside, paid_once, progress, redis, seen, shift_now, sql, storm, until

results, PARTS = [], sys.argv[1:] or ["all"]
only = os.environ.get("ONLY")
BENGALURU = [r[0] for r in sql("SELECT pincode FROM zones WHERE city='Bengaluru'")]
RED = {"Bengaluru": "Extreme rainfall and flood warning for Bengaluru"}


def test(part, name):
    def wrap(fn):
        if not ({"all", part} & set(PARTS)) or only and only.lower() not in name.lower():
            return
        began = time.time()
        try:
            detail, ok = fn() or "", True
        except Exception as e:
            detail, ok = f"{type(e).__name__}: {e}", False
        finally:
            outside(broken={}, rain={}, alert={}, news={})
        results.append((ok, name))
        print(f"{'PASS' if ok else 'FAIL'}  {name}  [{detail}]  {time.time() - began:.0f} s", flush=True)
    return wrap


def start_again(*names):
    docker("up", "-d", "--wait", "--no-deps", *names)


# ---------------------------------------------------------------- the team at work

@test("bot", "Sign-up on Telegram: bot, Redis, MySQL and website agree, and the ID number is kept nowhere")
def _():
    people = [Person("Asha").join("560034", "1"), Person("Ravi <b>&").join("600020", "2"), Person("கவி").join("400001", "3")]
    for p in people:
        name, status, plans = sql(f"SELECT w.id_masked, w.status, (SELECT COUNT(*) FROM policies x WHERE x.worker_id=w.id AND x.status='active') FROM workers w WHERE phone='{p.phone}'")[0]
        assert (name, status, plans) == ("XXXXXXXX1234", "active", "1"), (name, status, plans)
        assert get(f"/workers/{p.worker}")["phone"].endswith(p.phone[-4:])
        assert "4812" not in " ".join(m["text"] for m in p.screen().values())
    dump = docker("exec", "-T", "mysql", "sh", "-c", 'MYSQL_PWD=$MYSQL_ROOT_PASSWORD mysqldump -uroot --single-transaction --set-gtid-purged=OFF gigkavach 2>/dev/null | grep -cE "4812 ?0099 ?1234" || true')
    kept = [k for k in redis("--scan").split() if "4812" in redis("--raw", "DUMP", k)]
    assert dump.strip() == "0" and not kept, (dump, kept)
    return "3 people in 3 languages"


@test("bot", "Every button and command of the bot does its work, in all the bot's languages")
def _():
    done = 0
    codes = [str(n + 1) for n in range(len(json.loads(docker("exec", "-T", "api-1", "python", "-c", "import json; from services.texts import LANGUAGES; print(json.dumps(list(LANGUAGES)))"))))]
    for language in codes:
        p = Person("Meena").join("560038", language)
        p.cover_now()
        for command, sign in (("/menu", "STATUS"), ("/cover", "RISK"), ("/area", "REPORT"), ("/week", "HISTORY"), ("/payouts", "REPORT"), ("/begin", "STOP")):
            p.expect(lambda: p.type_only(command), sign)
            done += 1
        until(lambda: one(f"SELECT COUNT(*) FROM work_sessions WHERE worker_id='{p.worker}' AND ended_at IS NULL") == "1", "the shift to start")
        p.share_location(12.9719, 77.6412)
        until(lambda: one(f"SELECT pincode FROM telemetry_pings WHERE worker_id='{p.worker}'") == "560038", "the location")
        p.press("STOP")
        until(lambda: one(f"SELECT COUNT(*) FROM work_sessions WHERE worker_id='{p.worker}' AND ended_at IS NULL") == "0", "the shift to stop")
        p.expect(lambda: p.type_only("/hours"), "4")
        p.press("4")
        until(lambda: one(f"SELECT shift FROM workers WHERE id='{p.worker}'") == "flexible", "the new hours")
        p.expect(lambda: p.type_only("/language"), "1")
        p.press("1")
        until(lambda: one(f"SELECT language FROM workers WHERE id='{p.worker}'") == "en", "the new language")
        p.expect(lambda: p.type_only("/renew"), "2")
        p.press("2")
        p.press("PAY")
        until(lambda: one(f"SELECT COUNT(*) FROM policies WHERE worker_id='{p.worker}' AND status='active'") == "2", "the second week")
        gap = one(f"SELECT TIMESTAMPDIFF(SECOND, MIN(covers_until), MAX(covers_from)) FROM policies WHERE worker_id='{p.worker}'")
        done += 6
        for command, page in (("PROFILE", "profile"), ("HISTORY", "history")):
            p.expect(lambda: p.type_only(command), "HELP")
            link = until(lambda: next((b["url"] for b in p.last()["buttons"] if b.get("url", "").endswith(page)), None), "a private link")
            token = re.search(rf"/link/([^/]+)/{page}$", link)[1]
            mine = {"X-Share-Token": token}
            assert http("GET", f"{SITE}/api/v1/me/{'profile' if page == 'profile' else 'history'}", headers=mine)[0] == 200
            assert http("GET", f"{SITE}/api/v1/me/{'history' if page == 'profile' else 'profile'}", headers=mine)[0] == 403
            done += 1
    return f"{done} actions in {len(codes)} languages"


@test("bot", "A real storm: weather and government alert, claims, fraud checks, bank, Telegram and website all tell the same story")
def _():
    shift = shift_now()
    if not shift:
        return "NOT RUN: nobody works between 2 and 6 AM, so a live storm has nobody to pay"
    p = Person("Asha").join("560034", "1", shift).cover_now()
    lat, lng = map(float, sql("SELECT lat, lng FROM zones WHERE pincode='560034'")[0])
    outside(rain={f"{lat},{lng}": 62}, alert=RED)
    read = check_weather(["560034"])["560034"]
    assert read["alert"] and read["score"] == 95 and read["weather"] == 100 and read["detail"]["weather"]["source"] == "Tomorrow.io", read
    p.expect(lambda: None, "◉")  # the claim appeared on the phone by itself
    event = one("SELECT id FROM dci_events WHERE pincode='560034' AND NOT is_simulated AND ended_at IS NULL")
    sql(f"UPDATE dci_events SET started_at = started_at - INTERVAL 30 MINUTE WHERE id={event}")  # so there is working time to pay for
    outside()
    outside(rain={}, alert={})
    check_weather(["560034"])
    check_weather(["560034"])
    assert one(f"SELECT ended_at IS NOT NULL FROM dci_events WHERE id={event}") == "1", "the storm didn't end after two calm checks"
    claim = until(lambda: sql(f"SELECT c.id,c.status,c.amount,c.baseline,c.lost_minutes,c.shift_minutes,c.multiplier,c.limit_amount FROM claims c WHERE c.event_id={event} AND c.worker_id='{p.worker}' AND c.status<>'open'"), "the claim to be checked")[0]
    base, lost, length, mult, limit = map(float, claim[3:])
    expected = min(round(base * lost / length * mult, 2), limit)
    assert claim[1] in ("approved", "review") and abs(float(claim[2]) - expected) < 0.02, (claim, expected)
    payout = until(lambda: sql(f"SELECT id,amount,gateway_ref FROM payouts WHERE claim_id='{claim[0]}' AND status='paid'"), "the payout")[0]
    receipt = until(lambda: next((m for m in p.screen().values() if payout[2] in m["text"]), None), "the receipt on the phone")
    assert f"₹{payout[1]}" in receipt["text"] and receipt["picture"], receipt["text"]
    until(lambda: any("✕" not in m["text"] and "●" in m["text"] and f"{float(payout[1]):,.2f}" in m["text"] for m in p.screen().values()), "the timeline to end with the amount")
    shown = get(f"/payouts/{payout[0]}")
    assert f"{payout[1]}" == f"{shown['amount']:.2f}" and one(f"SELECT amount FROM mock_transfers WHERE reference='{payout[2]}'") == payout[1]
    until(lambda: one(f"SELECT COUNT(*) FROM claims WHERE event_id={event} AND status='open'") == "0", "every other claim")
    until(lambda: one(f"SELECT COUNT(*) FROM payouts p JOIN claims c ON c.id=p.claim_id WHERE c.event_id={event} AND p.status IN ('queued','sending')") == "0", "every other payout")
    return f"₹{payout[1]} on the phone, website, bank and database; " + paid_once(f"c.event_id={event}")


@test("bot", "Fraud: honest riders are paid, doubtful ones get half and a person looks, cheats get nothing and are told why")
def _():
    shift = shift_now()
    if not shift:
        return "NOT RUN: nobody works between 2 and 6 AM, so a live storm has nobody to pay"
    pin = "560041"
    here = tuple(map(float, sql(f"SELECT lat, lng FROM zones WHERE pincode='{pin}'")[0]))
    far, n, run = (19.0596, 72.8295), 6, uuid.uuid4().hex[:6]  # Mumbai
    cases = [  # who, UPI ID, where the phone says it is, how, expected
        ("honest", None, [here] * n, "bot", "approved"), ("honest on the website", None, [here] * n, "website", "approved"),
        ("one wrong reading", None, [here] * 2 + [far] + [here] * 3, "bot", "review"), ("jumping between cities", None, [here, far] * 2 + [here] * 2, "bot", "blocked"),
        ("pins dropped by hand", None, [here] * n, "pin", "review"), ("in Mumbai all day", None, [far] * n, "bot", None),
        *[("family sharing a UPI ID", f"family{run}@upi", [here] * n, "bot", "review")] * 2, *[("one UPI ID, three accounts", f"farm{run}@upi", [here] * n, "bot", "blocked")] * 3,
        *[("one phone, three accounts", None, [here] * n, "one phone", "blocked")] * 3]
    links = {}

    def arrive(case):
        p = Person("Asha").join(pin, "1", shift, upi=case[1]).cover_now()
        p.expect(lambda: p.type_only("/begin"), "STOP")
        if case[3] in ("website", "one phone"):
            token = docker("exec", "-T", "api-1", "python", "-c", f"import asyncio; from services import share; print(asyncio.run(share.create('{p.worker}', 'start')))")
            links[p.id] = token.strip().rsplit("/", 2)[1]
        return p
    with ThreadPoolExecutor(4) as pool:
        people = list(pool.map(arrive, cases))
    ids = {p.id: p.worker for p in people}
    everybody = ",".join(f"'{w}'" for w in ids.values())
    sql(f"UPDATE work_sessions SET started_at = started_at - INTERVAL 1 HOUR WHERE worker_id IN ({everybody})")
    for step in range(n):  # ten minutes pass between readings
        sql(f"UPDATE telemetry_pings SET created_at = created_at - INTERVAL 10 MINUTE WHERE worker_id IN ({everybody})")
        for p, (_, _, places, how, _) in zip(people, cases):
            lat, lng = places[step]
            if p.id in links:
                device = f"one-shared-phone-{run}" if how == "one phone" else f"own-phone-{p.id:010d}"
                status, got, _ = http("POST", f"{SITE}/api/v1/me/location", dict(lat=lat, lng=lng, device=device), {"X-Share-Token": links[p.id]})
                assert status == 201, (status, got)
            else:
                p.share_location(lat, lng, live=how != "pin")
        sent = (step + 1) * sum(c[3] != "pin" for c in cases)
        until(lambda: int(one(f"SELECT COUNT(*) FROM telemetry_pings WHERE worker_id IN ({everybody})")) == sent, f"{sent} location readings", 30)
    outside(rain={f"{here[0]},{here[1]}": 62}, alert=RED)
    read = check_weather([pin])[pin]
    assert read["score"] == 95, read
    event = one(f"SELECT id FROM dci_events WHERE pincode='{pin}' AND NOT is_simulated AND ended_at IS NULL")
    sql(f"UPDATE dci_events SET started_at = started_at - INTERVAL 30 MINUTE WHERE id={event}")
    outside(rain={}, alert={})
    check_weather([pin])
    check_weather([pin])
    until(lambda: one(f"SELECT COUNT(*) FROM claims WHERE event_id={event} AND status='open'") == "0", "every claim to be judged")
    until(lambda: one(f"SELECT COUNT(*) FROM payouts p JOIN claims c ON c.id=p.claim_id WHERE c.event_id={event} AND p.status<>'paid'") == "0", "the payouts")
    website = {c["id"]: c for c in get("/claims?size=100")["items"]}
    wrong = []
    for p, (who, _, _, _, expected) in zip(people, cases):
        rows = sql(f"SELECT c.id, c.status, c.amount, COALESCE((SELECT SUM(amount) FROM payouts WHERE claim_id=c.id AND status='paid'),0) FROM claims c WHERE c.event_id={event} AND c.worker_id='{ids[p.id]}'")
        found = rows[0][1] if rows else None
        shown = website[rows[0][0]] if rows else None
        share = float(rows[0][3]) / float(rows[0][2]) if rows and float(rows[0][2]) else 0
        fine = found == expected and (not rows or shown["status"] == found and abs(share - dict(approved=1, review=0.5, blocked=0)[found]) < 0.01)
        if not fine:
            wrong.append((who, "expected", expected, "found", found, share, shown and shown.get("reasons")))
        elif found == "blocked":
            reason = shown["reasons"][0]
            until(lambda: any(reason in m["text"] for m in p.screen().values()), f"{who}: being told why ({reason})")
    assert not wrong, wrong
    return f"{len(cases)} people in {len({c[0] for c in cases})} situations; " + paid_once(f"c.event_id={event}")


@test("bot", "Everyone at once: 12 sign-ups, 4 storms and 200 page loads at the same moment")
def _():
    def loads(_):
        return [api("GET", path)[0] for path in ("/dashboard", "/claims", "/payouts", "/workers", "/zones", "/analytics", "/fraud", "/notifications")]
    api("GET", "/dashboard")
    with ThreadPoolExecutor(24) as pool:
        joining = [pool.submit(lambda i=i: Person(f"P{i}").join(["560102", "110001", "400050", "600017"][i % 4], str(i % 3 + 1))) for i in range(12)]
        runs = [storm(pin, kind) for pin, kind in (("560102", "storm"), ("110001", "smog"), ("400050", "storm"), ("600017", "heatwave"))]
        codes = [c for f in [pool.submit(loads, i) for i in range(25)] for c in f.result()]
        people = [f.result() for f in joining]
    assert codes.count(200) == 200, {c: codes.count(c) for c in set(codes)}
    assert all(one(f"SELECT COUNT(*) FROM policies WHERE worker_id='{p.worker}'") == "1" for p in people)
    for run in runs:
        finished(run)
    return "; ".join(all_paid(run) for run in runs)


@test("bot", "Ten people send four commands without waiting: every answer comes, in the order asked")
def _():
    with ThreadPoolExecutor(5) as pool:
        people = list(pool.map(lambda i: Person(f"Q{i}").join("560041"), range(10)))
    start = int(one("SELECT MAX(id) FROM messages"))
    outside(updates=[p.message(text=t) for t in ("/cover", "/area", "/payouts", "/week") for p in people])
    phones = ",".join(f"'{p.phone}'" for p in people)
    until(lambda: one(f"SELECT COUNT(*) FROM messages WHERE id>{start} AND direction='out' AND status IN ('delivered','read') AND phone IN ({phones})") == "40", "40 answers")
    wrong = [p.phone for p in people if "HISTORY" not in [b.get("callback_data") for b in p.last()["buttons"]] or "RISK" in [b.get("callback_data") for b in p.last()["buttons"]]]
    late = one("SELECT COUNT(*) FROM messages a JOIN messages b ON a.phone=b.phone AND a.id<b.id AND CAST(a.provider_id AS UNSIGNED)>CAST(b.provider_id AS UNSIGNED) "
               f"WHERE a.id>{start} AND a.direction='out' AND b.direction='out' AND a.phone IN ({phones})")
    assert not wrong and late == "0", f"wrong last answer for {len(wrong)} people, {late} answers above an older one"
    return "40 answers"


@test("bot", "Strange and hostile messages never stop the bot for anybody else")
def _():
    p, other = Person("Asha").join("560034"), Person("Mallory")
    chat = dict(id=other.id, type="private")
    odd = [dict(), dict(message={}), dict(message=dict(chat=chat)), dict(callback_query=dict(id="1", data="PAY", **{"from": dict(id=1)})), dict(poll=dict(id=1)),
           dict(callback_query=dict(id="1", data="x", message=None, **{"from": dict(id=1)})), other.message(sticker={}), other.message(text=""), other.message(text=None), other.message(text="/"),
           dict(message=dict(message_id=1, chat=dict(id=-100, type="group"), text="JOIN", **{"from": dict(id=1)})), other.message(contact=dict(user_id=1, phone_number="+919999999999")),
           other.message(contact=dict(user_id=other.id)), other.message(contact=dict(user_id=other.id, phone_number="9" * 40)), other.message(contact=dict(user_id=other.id, phone_number="")),
           other.message(contact=dict(user_id=other.id, phone_number=other.phone, first_name="😀" * 300)), other.message(text="JOIN"), other.message(text="'; DROP TABLE workers; --"),
           other.message(text="😀" * 4000), other.message(text="1\x00\ud7ff\u202e"), other.message(location=dict(latitude=999, longitude=-999)), other.message(location={}), other.message(location=dict(latitude="x", longitude=None))]
    begun = other.message(text="hello")
    for i, u in enumerate(odd):
        outside(updates=[u])
        try:
            p.expect(lambda: p.type_only("/area" if i % 2 else "/week"), "HISTORY" if i % 2 == 0 else "REPORT", 25)
        except AssertionError:
            raise AssertionError(f"after odd message {i} ({json.dumps(u)[:110]}) nobody was answered")
    assert int(one("SELECT COUNT(*) FROM workers")) > 100
    q = Person("Ravi").join("560034")
    upi = "a" * 64 + "@" + "b" * 31
    q.type_only(upi)
    until(lambda: one(f"SELECT upi_id FROM workers WHERE id='{q.worker}'") == upi, "the longest allowed UPI ID")
    return f"{len(odd)} odd messages, one after another"


@test("bot", "Forged, repeated and unauthorised requests are refused")
def _():
    body = json.dumps(dict(payload=dict(payout=dict(entity=dict(reference_id="x"))))).encode()
    sign = hmac.new(ENV["WEBHOOK_SECRET"].strip('"').encode(), body, hashlib.sha256).hexdigest()
    hook = lambda s, i="": http("POST", f"{SITE}/api/v1/webhooks/payments", raw=body, headers={"X-Razorpay-Signature": s, "X-Razorpay-Event-Id": i})
    event = uuid.uuid4().hex
    got = [hook("0" * 64, event)[0], hook("", event)[0], hook(sign)[0], hook(sign, event)[1], hook(sign, event)[1]]
    assert got == [401, 401, 400, {"status": "accepted"}, {"status": "repeat"}], got
    claim = one("SELECT id FROM claims LIMIT 1")
    for method, path, data in (("PUT", "/settings", dict(trigger_score=60)), ("POST", "/demo/reset", {}), ("POST", f"/claims/{claim}/review", dict(approve=True)), ("GET", "/activity", None)):
        assert (a := api(method, path, data, None)[0]) == 401 and (b := api(method, path, data, "demo")[0]) == 403, (path, a, b)
    return "webhook 5 ways, 4 admin actions without the right to"


# ---------------------------------------------------------------- fallbacks

@test("fallbacks", "Weather service down: the second one is used; both down: the last reading, marked old; nothing: nobody is paid by mistake")
def _():
    pin = "560041"
    broken = lambda *hosts, how="500": {h: how for h in hosts}
    main, second = ("api.tomorrow.io", "api.waqi.info"), ("api.open-meteo.com", "air-quality-api.open-meteo.com")
    first = check_weather([pin])[pin]["detail"]
    outside(broken=broken(*main))
    spare = check_weather([pin])[pin]["detail"]
    outside(broken=broken(*main, how="garbage"))
    garbage = check_weather([pin])[pin]["detail"]
    outside(broken=broken(*main, *second, how="refuse"))
    old = check_weather([pin])[pin]["detail"]
    names = lambda d: (d["weather"]["source"], d["aqi"]["source"], d["weather"]["old"])
    assert names(first) == ("Tomorrow.io", "AQICN", False) and names(spare) == names(garbage) == ("Open-Meteo", "Open-Meteo air quality", False) and old["weather"]["old"] and old["aqi"]["old"], (first, spare, garbage, old)
    before = one("SELECT COUNT(*) FROM claims c JOIN dci_events e ON e.id=c.event_id WHERE NOT e.is_simulated")
    docker("restart", "worker-1", "worker-2")  # they forget what they knew
    for key in redis("--scan", "--pattern", "signal:*").split():
        redis("DEL", key)
    outside(broken=broken(*main, *second, "www.thehindu.com", "sachet.ndma.gov.in", how="refuse"))
    nothing = check_weather([pin])[pin]
    assert nothing["detail"]["offline"] is True and nothing["weather"] is None and one(f"SELECT weather_down_since IS NULL FROM zones WHERE pincode='{pin}'") == "1", nothing
    outside(broken=broken(*main, *second, how="refuse"))
    check_weather([pin])
    assert one(f"SELECT weather_down_since IS NOT NULL FROM zones WHERE pincode='{pin}'") == "1", "a weather outage wasn't noticed"
    outside(broken={})
    until(lambda: (check_weather([pin])[pin]["detail"]["weather"] or {}).get("source") == "Tomorrow.io", "the first service to be used again", 100)
    assert one(f"SELECT weather_down_since IS NULL FROM zones WHERE pincode='{pin}'") == "1"
    assert before == one("SELECT COUNT(*) FROM claims c JOIN dci_events e ON e.id=c.event_id WHERE NOT e.is_simulated")
    return "Tomorrow.io, Open-Meteo, last reading, none, and back"


@test("fallbacks", "Weather silent for over 30 minutes: everyone covered gets half")
def _():
    shift, pin = shift_now(), "560038"
    if not shift:
        return "NOT RUN: nobody works between 2 and 6 AM"
    p = Person("Asha").join(pin, "1", shift).cover_now()
    weather = {h: "refuse" for h in ("api.tomorrow.io", "api.open-meteo.com")}
    docker("restart", "worker-1", "worker-2")
    for key in redis("--scan", "--pattern", "signal:weather:*").split():
        redis("DEL", key)
    outside(broken=weather)
    check_weather([pin])
    sql(f"UPDATE zones SET weather_down_since = weather_down_since - INTERVAL 45 MINUTE WHERE pincode='{pin}'")  # 45 minutes pass
    check_weather([pin])
    event = one(f"SELECT id FROM dci_events WHERE pincode='{pin}' AND kind='outage' AND ended_at IS NULL")
    assert event, "no outage was opened"
    outside(broken={})
    until(lambda: check_weather([pin]) and one(f"SELECT ended_at IS NOT NULL FROM dci_events WHERE id={event}") == "1", "the outage to end", 120)
    c = until(lambda: sql(f"SELECT status,amount,baseline,lost_minutes,shift_minutes,limit_amount FROM claims WHERE event_id={event} AND worker_id='{p.worker}' AND status<>'open'"), "the claim")[0]
    amount, base, lost, length, limit = map(float, c[1:])
    assert c[0] in ("approved", "review") and abs(amount - min(base * lost / length, limit) / 2) < 0.02, c
    until(lambda: one(f"SELECT COUNT(*) FROM payouts p JOIN claims c ON c.id=p.claim_id WHERE c.event_id={event} AND p.status<>'paid'") == "0", "the payouts")
    return f"₹{amount:.2f}, half of the loss; " + paid_once(f"c.event_id={event}")


@test("fallbacks", "Telegram down, slow or busy: text message instead, payment unaffected, and messages sent meanwhile are answered later")
def _():
    p = Person("Asha").join("560102").cover_now()
    outside(broken={"api.telegram.org": "refuse"})
    run = storm("560102")
    finished(run)
    paid = until(lambda: sql(f"SELECT p.id FROM payouts p JOIN claims c ON c.id=p.claim_id WHERE c.worker_id='{p.worker}' AND p.status='paid'"), "the payout")[0][0]
    kinds = until(lambda: (lambda r: r if ["sms", "delivered"] in r else None)(sql(f"SELECT channel,status FROM messages WHERE phone='{p.phone}' AND kind='payout_sent' ORDER BY id")), "the text message")
    assert kinds == [["telegram", "failed"], ["sms", "delivered"]], kinds
    outside(updates=[p.message(text="/week")])
    time.sleep(3)
    p.expect(lambda: outside(broken={}), "HISTORY", 40)
    q = Person("Ravi").join("560102")
    n = len(seen()["log"])
    outside(broken={"api.telegram.org": "busy"})
    q.type_only("/area")
    time.sleep(5)
    q.expect(lambda: outside(broken={}), "REPORT", 60)
    sent = [x for x in seen()["log"][n:] if x["chat"] == q.id and x["method"].startswith("send")]
    assert len(sent) == 1, f"the answer came {len(sent)} times"
    for how in ("500", "garbage"):
        outside(broken={"api.telegram.org": how})
        time.sleep(3)
        q.expect(lambda: outside(broken={}, updates=[q.message(text="/cover")]), "RISK", 40)
    return "refused, busy, error page and Wi-Fi login page; " + all_paid(run)


@test("fallbacks", "The bank fails or never answers: nobody is paid twice, and a corrected UPI ID in chat releases the money")
def _():
    lost, bad = Person("Asha").join("560041", upi="asha@timeout").cover_now(), Person("Ravi").join("560041", upi="ravi@fail").cover_now()
    run = storm("560041")
    state = lambda p: one(f"SELECT p.status FROM payouts p JOIN claims c ON c.id=p.claim_id WHERE c.worker_id='{p.worker}'")
    until(lambda: state(bad) == "retrying" and state(lost) in ("sending", "paid"), "both problems", 90)
    pid = one(f"SELECT p.id FROM payouts p JOIN claims c ON c.id=p.claim_id WHERE c.worker_id='{bad.worker}'")
    for n in (2, 3):  # 40 minutes pass, twice
        sql(f"UPDATE payouts SET next_attempt_at=UTC_TIMESTAMP(3)-INTERVAL 1 SECOND WHERE id='{pid}'; UPDATE outbox SET available_at=UTC_TIMESTAMP(3) WHERE job='payouts.send' AND status='pending' AND dedupe_key LIKE 'retry:{pid}%'")
        until(lambda: one(f"SELECT COUNT(*) FROM payout_attempts WHERE payout_id='{pid}'") == str(n), f"try {n}")
        time.sleep(1.1)
    until(lambda: state(bad) == "on_hold", "the hold")
    until(lambda: one(f"SELECT COUNT(*) FROM messages WHERE phone='{bad.phone}' AND kind='upi_failed' AND status='delivered'") == "1", "being asked for a new UPI ID")
    bad.type_only("ravi.new@upi")
    until(lambda: state(bad) == "paid", "the money after the correction")
    assert one(f"SELECT upi_id FROM mock_transfers WHERE LEFT(idempotency_key,36)='{pid}'") == "ravi.new@upi"
    until(lambda: state(lost) == "paid", "the lost answer to be looked up", 100)
    assert one(f"SELECT COUNT(*) FROM mock_transfers t JOIN payouts p ON p.id=LEFT(t.idempotency_key,36) JOIN claims c ON c.id=p.claim_id WHERE c.worker_id='{lost.worker}'") == "1"
    finished(run)
    return all_paid(run)


@test("fallbacks", "Redis off in the middle of a sign-up, a storm and a logout; when it returns nothing goes back in time")
def _():
    p = Person("Asha").join("560034", upto="4812 0099 1234")  # waiting for the UPI ID
    renewing = Person("Ravi").join("560034")
    renewing.expect(lambda: renewing.type_only("/renew"), "2")
    renewing.press("2")
    login = http("POST", f"{SITE}/api/v1/auth/login", dict(email="demo@gigkavach.local", password=ENV["DEMO_PASSWORD"]))[1]
    mine = {"Authorization": f"Bearer {login['access_token']}"}
    assert http("GET", f"{SITE}/api/v1/auth/me", headers=mine)[0] == 200
    docker("stop", "redis")
    try:
        until(lambda: http("GET", f"{SITE}/api/v1/health")[1]["status"] == "degraded", "the warning")
        run = storm("560034")
        p.expect(lambda: p.type_only("asha@upi"), "CITY Bengaluru", 40)
        p.expect(lambda: p.tap("CITY Bengaluru"), "+560034", 40)
        renewing.press("PAY", 40)
        until(lambda: one(f"SELECT COUNT(*) FROM policies WHERE worker_id='{renewing.worker}'") == "2", "the renewal")
        assert http("POST", f"{SITE}/api/v1/auth/logout", dict(refresh_token=login["refresh_token"]), mine)[0] == 204
        assert http("GET", f"{SITE}/api/v1/auth/me", headers=mine)[0] == 401
        finished(run, 150)
    finally:
        docker("up", "-d", "--wait", "--no-deps", "redis")
    healthy()
    time.sleep(4)
    problems = []
    if (code := http("GET", f"{SITE}/api/v1/auth/me", headers=mine)[0]) != 401:
        problems.append(f"a login ended during the outage works again ({code})")
    try:
        p.expect(lambda: p.tap("+560034"), "DONE")
        p.expect(lambda: p.tap("DONE"), "3")
        p.expect(lambda: p.tap("3"), "PAY")
        p.expect(lambda: p.tap("PAY"), "STATUS")
    except AssertionError as e:
        problems.append(f"the sign-up went back to an earlier step ({p.last()['text'][:60]!r})")
    renewing.say("PAY")
    text = renewing.last()["text"]
    if one(f"SELECT kind FROM messages WHERE phone='{renewing.phone}' AND direction='out' ORDER BY id DESC LIMIT 1") != "help":
        problems.append(f"a finished renewal came back to life ({text[:60]!r})")
    assert not problems, "; ".join(problems)
    return all_paid(run)


@test("fallbacks", "Redis is full: it refuses new data instead of dropping jobs, and MySQL carries the work")
def _():
    p = Person("Asha").join("560102")
    redis("CONFIG", "SET", "maxmemory", "1")
    try:
        p.expect(lambda: p.type_only("/area"), "REPORT", 40)
        run = storm("560102", "heatwave")
        finished(run, 150)
        assert api("GET", "/dashboard")[0] == 200
    finally:
        redis("CONFIG", "SET", "maxmemory", "256mb")
    return all_paid(run)


@test("fallbacks", "Main MySQL off: pages come from the standby, nothing can be changed, and a bot message sent meanwhile is answered afterwards")
def _():
    p = Person("Asha").join("560034")
    until(lambda: one("SELECT COUNT(*) FROM policies", "mysql-standby") == one("SELECT COUNT(*) FROM policies"), "the standby to catch up")
    total = get("/payouts")["total"]
    docker("stop", "mysql")
    try:
        until(lambda: api("GET", "/payouts")[0] == 200, "pages from the standby")
        for path in ("/dashboard", "/workers", "/claims", "/analytics", "/zones", "/fraud", "/payouts"):
            status, body, heads = api("GET", path)
            assert status == 200 and (heads.get("X-Read-Only") == "true" or path in ("/dashboard", "/zones", "/analytics", "/fraud")), (path, status, heads.get("X-Read-Only"))
        assert body["total"] == total
        refused = [api("PUT", "/settings", dict(trigger_score=60))[0], api("POST", "/demo/storm", dict(pincode="560034"))[0], api("POST", "/chat/inbound", dict(phone="+910000099911", text="JOIN"))[0]]
        assert refused == [503] * 3, refused
        p.type_only("/hours")
        time.sleep(4)
    finally:
        docker("up", "-d", "--wait", "--no-deps", "mysql")
    healthy()
    p.expect(lambda: None, "4", 60)
    p.press("4", 40)
    until(lambda: one(f"SELECT shift FROM workers WHERE id='{p.worker}'") == "flexible", "the change after the outage")
    until(lambda: one(f"SELECT shift FROM workers WHERE id='{p.worker}'", "mysql-standby") == "flexible", "the standby to follow again", 60)
    return "7 pages from the standby, 3 changes refused, 1 message waited"


@test("fallbacks", "Both databases off: the website still opens and says why, and everything returns by itself")
def _():
    docker("stop", "mysql", "mysql-standby")
    try:
        status, body, _h = until(lambda: (lambda r: r if r[0] == 503 else None)(api("GET", "/workers")), "a clear refusal")
        assert "unavailable" in body["detail"], body
        assert b"<div id=\"root\"" in http("GET", f"{SITE}/")[1] and http("GET", f"{SITE}/api/v1/alive")[0] == 200
        assert http("GET", f"{SITE}/api/v1/health")[1]["status"] == "down"
    finally:
        docker("up", "-d", "--wait", "--no-deps", "mysql", "mysql-standby")
    healthy()
    until(lambda: (lambda s: s and s["up"] and s["seconds_behind"] < 40)(get("/health/detail")["standby"]), "the standby to follow again", 90)
    run = storm("560066")
    finished(run)
    return "recovered, then " + all_paid(run)


@test("fallbacks", "Both workers killed in a storm: the work waits, and is done once when they return")
def _():
    p = Person("Asha").join("560041").cover_now()
    run = storm("560041", "smog")
    until(lambda: progress(run)["claims"], "the claims")
    docker("kill", "worker-1", "worker-2")
    p.type_only("/week")
    time.sleep(8)
    waiting = int(one("SELECT COUNT(*) FROM outbox WHERE status IN ('pending','queued')"))
    assert waiting > 0 and not progress(run)["finished"]
    start_again("worker-1", "worker-2")
    finished(run, 200)
    p.expect(lambda: None, "HISTORY", 60)
    return f"{waiting} jobs waited; " + all_paid(run)


@test("fallbacks", "The scheduler running the bot is killed: the other one takes over and the bot answers")
def _():
    p = Person("Asha").join("560034")
    query = "SELECT SUBSTRING_INDEX(name,':',-1) FROM heartbeats WHERE kind='scheduler' AND detail='in charge' AND seen_at > UTC_TIMESTAMP() - INTERVAL 20 SECOND"
    host = until(lambda: one(query), "a scheduler in charge")
    name = next(s for s in ("scheduler-1", "scheduler-2") if docker("ps", "-q", s).startswith(host))
    docker("kill", name)
    began = time.time()
    try:
        p.expect(lambda: p.type_only("/week"), "HISTORY", 90)
        return f"answered {time.time() - began:.0f} s after {name} was killed"
    finally:
        start_again(name)


@test("fallbacks", "Power cut: every part is killed in the middle of a storm and started again")
def _():
    p = Person("Asha").join("560102").cover_now()
    run = storm("560102", "curfew")
    until(lambda: progress(run)["claims"], "the claims")
    time.sleep(6)
    everything = (*APPS, "web", "mysql", "mysql-standby", "redis")
    docker("kill", *everything)
    docker("up", "-d", "--wait", "--no-deps", "mysql", "mysql-standby", "redis")
    docker("up", "-d", "--wait", "--no-deps", *APPS, "web")
    healthy()
    finished(run, 240)
    p.expect(lambda: p.type_only("/week"), "HISTORY", 60)
    return all_paid(run)


@test("fallbacks", "The machine-learning models are missing: fixed rules decide, and everyone is still paid")
def _():
    for w in ("worker-1", "worker-2"):
        docker("exec", "-T", "-u", "root", w, "mv", "/app/ml/saved", "/app/ml/away")
    docker("restart", "worker-1", "worker-2")
    try:
        run = storm("400050", "curfew")
        finished(run)
        sources = sql(f"SELECT DISTINCT multiplier_source, fraud_source FROM claims c JOIN demo_runs r ON r.event_id=c.event_id WHERE r.id='{run}'")
        assert all(a == "fallback" and b != "model" for a, b in sources), sources
        return f"decided by {sources}; " + all_paid(run)
    finally:
        for w in ("worker-1", "worker-2"):
            docker("exec", "-T", "-u", "root", w, "mv", "/app/ml/away", "/app/ml/saved")
        docker("restart", "worker-1", "worker-2")


@test("fallbacks", "A saved copy brings everything back after the data is destroyed")
def _():
    p = Person("Asha").join("560034")
    docker("restart", "backup")  # it saves a copy when it starts, then every hour
    folder = os.path.join(os.environ["SYSTEM_DIR"], "backups")
    known = set()
    path = until(lambda: next((os.path.join(folder, f) for f in sorted(os.listdir(folder), reverse=True) if f.endswith(".sql.gz") and os.path.getmtime(os.path.join(folder, f)) > time.time() - 60), None), "a saved copy", 90)
    tables = ("workers", "policies", "claims", "payouts", "mock_transfers", "premium_payments")
    count = lambda: [one(f"SELECT CONCAT(COUNT(*)) FROM {t}") for t in tables]
    before = count()
    sql("SET FOREIGN_KEY_CHECKS=0; DELETE FROM mock_transfers; DELETE FROM payouts; DELETE FROM premium_payments;")
    assert count() != before
    r = subprocess.run(["sh", "scripts/restore.sh", path], cwd=ROOT, input="yes\n", capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-300:]
    healthy()
    assert count() == before, (before, count())
    until(lambda: one("SELECT COUNT(*) FROM payouts", "mysql-standby") == one("SELECT COUNT(*) FROM payouts"), "the standby", 60)
    p.expect(lambda: p.type_only("/week"), "HISTORY", 60)
    run = storm("560066", "smog")
    finished(run)
    return "counts equal; the bot answers; " + all_paid(run)


@test("fallbacks", "The older break-it test: worker, Redis, database, API and scheduler")
def _():
    r = subprocess.run([sys.executable, "scripts/failure-test.py"], cwd=ROOT, capture_output=True, text=True)
    bad = [line for line in r.stdout.splitlines() if line.startswith("FAIL")]
    assert r.returncode == 0, "; ".join(bad) or r.stderr[-300:]
    return r.stdout.splitlines()[-1]


@test("fallbacks", "The Razorpay connection: money leaves but the answer is lost; it is looked up, not sent again")
def _():
    docker("up", "-d", "--wait", "--no-deps", "worker-1", "worker-2", env={**os.environ, "SYSTEM_BANK": "razorpay"})
    outside(broken={"api.razorpay.com": "lost"})
    try:
        run = storm("110001", "curfew")
        until(lambda: progress(run)["payouts"], "payouts")
        event = one(f"SELECT event_id FROM demo_runs WHERE id='{run}'")
        until(lambda: seen()["bank"], "the bank to be asked")
        time.sleep(3)
        outside(broken={})
        done = until(lambda: (lambda p: p if p["finished"] else None)(progress(run)), "every payment to be found", 200)
        due = sql(f"SELECT p.id, ROUND(p.amount*100), p.gateway_ref, p.gateway FROM payouts p JOIN claims c ON c.id=p.claim_id WHERE c.event_id={event}")
        bank = seen()["bank"]
        assert len(bank) == len(due) and all(bank[f"{i}-0"]["amount"] == int(a) and bank[f"{i}-0"]["id"] == ref and g == "razorpay" for i, a, ref, g in due), (len(bank), len(due))
        return f"{len(due)} payouts, {len(bank)} transfers at the stand-in bank, amounts equal"
    finally:
        docker("up", "-d", "--wait", "--no-deps", "worker-1", "worker-2")


# ---------------------------------------------------------------- the website

def playwright(*args):
    r = subprocess.run(["npx", "playwright", "test", "-c", "playwright.copy.config.js", *args], cwd=ROOT / "frontend", capture_output=True, text=True)
    lines = r.stdout.splitlines()
    assert r.returncode == 0, "; ".join(line.strip()[:200] for line in lines if re.search(r"✘|Error:", line)) or r.stderr[-300:]
    return next((line.strip() for line in reversed(lines) if "passed" in line), "")


@test("site", "The website in every outage: what people see when Redis, MySQL or the API is off, and that it recovers without a reload")
def _():
    return playwright("outages.spec.js")


def books():
    until(lambda: one("SELECT COUNT(*) FROM outbox WHERE status IN ('pending','queued') AND available_at < UTC_TIMESTAMP() - INTERVAL 5 SECOND") == "0", "the queues to empty", 150)
    zero = {
        "paid without a transfer": "SELECT COUNT(*) FROM payouts p LEFT JOIN mock_transfers t ON LEFT(t.idempotency_key,36)=p.id WHERE p.status='paid' AND p.gateway='mock' AND t.reference IS NULL AND EXISTS (SELECT 1 FROM payout_attempts a WHERE a.payout_id=p.id)",
        "paid twice": "SELECT COUNT(*) FROM (SELECT LEFT(idempotency_key,36) k FROM mock_transfers GROUP BY k HAVING COUNT(*)>1) x",
        "transfer with a different amount": "SELECT COUNT(*) FROM payouts p JOIN mock_transfers t ON LEFT(t.idempotency_key,36)=p.id WHERE t.amount<>p.amount",
        "transfer for a payout that isn't paid": "SELECT COUNT(*) FROM payouts p JOIN mock_transfers t ON LEFT(t.idempotency_key,36)=p.id WHERE p.status NOT IN ('paid','sending')",
        "two claims for one storm and day": "SELECT COUNT(*) FROM (SELECT 1 FROM claims GROUP BY worker_id,event_id,claim_date HAVING COUNT(*)>1) x",
        "more than a day's earnings in a day": "SELECT COUNT(*) FROM (SELECT 1 FROM claims WHERE baseline IS NOT NULL GROUP BY worker_id,claim_date HAVING SUM(amount) > MAX(baseline)+0.01) x",
        "paid more than the claim": "SELECT COUNT(*) FROM (SELECT c.id FROM claims c JOIN payouts p ON p.claim_id=c.id GROUP BY c.id HAVING SUM(p.amount) > MAX(c.amount)+0.01) x",
        "claims left open after a storm": "SELECT COUNT(*) FROM claims c JOIN dci_events e ON e.id=c.event_id WHERE c.status='open' AND e.ended_at IS NOT NULL",
        "payouts left in between": "SELECT COUNT(*) FROM payouts WHERE status IN ('queued','sending')",
        "messages never sent": "SELECT COUNT(*) FROM messages WHERE status='queued'",
        "failed jobs": "SELECT COUNT(*) FROM outbox WHERE status='dead'",
    }
    found = {k: n for k, q in zero.items() if (n := one(q)) != "0"}
    tables = [r[0] for r in sql("SELECT table_name FROM information_schema.tables WHERE table_schema='gigkavach' AND table_type='BASE TABLE' AND table_name NOT IN ('heartbeats')")]
    until(lambda: sql("CHECKSUM TABLE payouts", "mysql-standby") == sql("CHECKSUM TABLE payouts"), "the standby")
    lists = lambda where: sql("CHECKSUM TABLE " + ",".join(sorted(tables)), where)
    try:
        until(lambda: lists("mysql") == lists("mysql-standby"), "the two databases to be identical", 40)
    except AssertionError:
        a, b = lists("mysql"), lists("mysql-standby")
        found["tables that differ on the standby"] = [x[0] for x, y in zip(a, b) if x != y]
    stuck = {t: redis("XPENDING", f"gk:{t}", "workers").split()[0] for t in ("zones", "claims", "payouts", "messages")}
    if set(stuck.values()) != {"0"}:
        found["taken from Redis and never finished"] = stuck
    assert not found, found
    return f"{len(zero)} rules hold, {len(tables)} tables identical on the standby, nothing left in Redis"


test("site", "The books after all of this: every rupee, claim, job and message accounted for, and the standby identical")(books)


@test("site", "Every button of the website, checked in the database")
def _():
    return playwright("actions.spec.js")


test("site", "The books again, after the button test has reset the demo data")(books)


print(f"{sum(ok for ok, _ in results)} of {len(results)} passed", flush=True)
raise SystemExit(0 if all(ok for ok, _ in results) else 1)
