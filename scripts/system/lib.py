"""Helpers for run.py: the system's own API, its databases, and people using the bot on their phones."""
import json
import os
import random
import re
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENV = dict(line.split("=", 1) for line in (ROOT / ".env").read_text().splitlines() if "=" in line and not line.startswith("#"))
SITE = f"http://localhost:{os.environ['WEB_PORT']}"
OUTSIDE = "http://127.0.0.1:8099"
assert os.environ.get("COMPOSE_PROJECT_NAME") == "gkcopy", "Start this with scripts/test-system.sh"
APPS = ("api-1", "api-2", "worker-1", "worker-2", "scheduler-1", "scheduler-2")


def docker(*args, check=True, **more):
    r = subprocess.run(["docker", "compose", *args], cwd=ROOT, capture_output=True, text=True, errors="replace", **more)
    if check and r.returncode:
        raise RuntimeError(f"docker compose {' '.join(args)}: {r.stderr[-300:]}")
    return r.stdout


def sql(query, where="mysql"):
    """Rows from the main database, or from the standby."""
    out = docker("exec", "-T", where, "sh", "-c", "MYSQL_PWD=$MYSQL_ROOT_PASSWORD mysql -N -uroot --default-character-set=utf8mb4 gigkavach", input=query)
    return [line.split("\t") for line in out.splitlines() if line]


def one(query, where="mysql"):
    rows = sql(query, where)
    return rows[0][0] if rows else None


def redis(*args):
    return docker("exec", "-T", "redis", "sh", "-c", 'REDISCLI_AUTH=$REDIS_PASSWORD exec redis-cli "$@"', "sh", *args).strip()


def http(method, url, body=None, headers=None, raw=None, timeout=25):
    data = raw if raw is not None else json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, method=method, data=data, headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as r:
            status, found, heads = r.status, r.read(), r.headers
    except urllib.error.HTTPError as e:
        status, found, heads = e.code, e.read(), e.headers
    try:
        return status, json.loads(found), heads
    except ValueError:
        return status, found, heads


tokens = {}


def api(method, path, body=None, who="admin", **headers):
    if who and who not in tokens:
        status, got, _ = http("POST", f"{SITE}/api/v1/auth/login", dict(email=f"{who}@gigkavach.local", password=ENV[f"{who.upper()}_PASSWORD"]))
        assert status == 200, f"login: {status} {got}"
        tokens[who] = got
    login = {"Authorization": f"Bearer {tokens[who]['access_token']}"} if who else {}
    status, got, heads = http(method, f"{SITE}/api/v1{path}", body, {**login, **headers})
    if status == 401 and who and got.get("detail") == "Please log in again":
        tokens.pop(who)  # access lasts 15 minutes
        return api(method, path, body, who, **headers)
    return status, got, heads


def get(path):
    status, got, _ = api("GET", path)
    assert status == 200, f"{path}: {status} {got}"
    return got


def until(check, what, seconds=60):
    end, last = time.time() + seconds, None
    while time.time() < end:
        try:
            if value := check():
                return value
        except (OSError, RuntimeError, AssertionError, KeyError, TypeError) as e:
            last = e
        time.sleep(0.4)
    raise AssertionError(f"waited {seconds} s for {what}" + (f" (last problem: {last})" if last else ""))


def outside(**changes):
    """Set the weather, break services, or play messages from phones."""
    status, got, _ = http("POST", OUTSIDE, changes)
    assert status == 200
    return got


def seen():
    return http("GET", OUTSIDE)[1]


class Person:
    """Somebody with the bot open on their phone. They can only press a button that is really on their screen."""
    made = random.randrange(1000, 9000) * 10

    def __init__(self, first_name="Asha", chat=None):
        Person.made += 1
        self.id, self.phone, self.name = chat or 5_000_000 + Person.made, f"+9198{Person.made:08d}", first_name

    def screen(self):
        return seen()["chats"].get(str(self.id), {})

    def last(self):
        box = self.screen()
        return box[max(box, key=int)] if box else dict(id=0, text="", buttons=[])

    def _send(self, **what):
        outside(updates=[what])

    def message(self, **what):
        return dict(message=dict(message_id=random.randrange(10**6, 10**7), chat=dict(id=self.id, type="private"), **{"from": dict(id=self.id)}, **what))

    def _answered(self, act, seconds):
        """Do something and wait for the bot to change this chat."""
        mine = lambda: len([x for x in seen()["log"] if x["chat"] == self.id and "sending" not in x["text"]])
        before = mine()
        act()
        return until(lambda: mine() > before and self.last(), f"an answer to {self.phone}", seconds)

    def say(self, text, seconds=20):
        return self._answered(lambda: self._send(**self.message(text=text)), seconds)

    def type_only(self, text):
        self._send(**self.message(text=text))

    def share_contact(self, seconds=20):
        return self._answered(lambda: self._send(**self.message(contact=dict(user_id=self.id, phone_number=self.phone[1:], first_name=self.name))), seconds)

    def share_location(self, lat, lng, live=True):
        """Live location, or a pin dropped on the map."""
        self._send(**self.message(location=dict(latitude=lat, longitude=lng, **(dict(live_period=3600) if live else {}))))

    def tap(self, data):
        on_screen = [m for m in self.screen().values() if data in [b.get("callback_data") for b in m["buttons"]]]
        assert on_screen, f"no button {data} on the screen: {self.last()['text'][:80]!r} {[b.get('callback_data') for b in self.last()['buttons']]}"
        m = max(on_screen, key=lambda m: m["id"])
        self._send(callback_query=dict(id="1", data=data, message=dict(message_id=m["id"], chat=dict(id=self.id, type="private")), **{"from": dict(id=self.id)}))

    def press(self, data, seconds=20):
        return self._answered(lambda: self.tap(data), seconds)

    def expect(self, act, sign, seconds=20):
        """Act, then wait until the newest message shows this text or button."""
        act()
        return until(lambda: (lambda m: m if sign in [b.get("callback_data") for b in m["buttons"]] or sign[:1] in ("", "▰", "◉") and re.search(sign, m["text"]) else None)(self.last()), f"{sign!r} on {self.phone}'s screen", seconds)

    def join(self, pin="560034", language="1", shift="2", upi=None, plan="3", upto="PAY"):
        """The whole sign-up, step by step, as a person does it."""
        city = one(f"SELECT city FROM zones WHERE pincode='{pin}'")
        self.expect(lambda: self._send(**self.message(text="/start")), "")
        self.expect(self.share_contact, "1")
        step = lambda n: rf"▰{{{n}}}▱{{{8 - n}}} "
        plan_of = [(language, "tap", 2), ("1", "tap", 3), (shift, "tap", 4), ("4812 0099 1234", "type", 5), (upi or f"w{self.phone[-6:]}@upi", "type", 6), (f"CITY {city}", "tap", None),
                   (f"+{pin}", "tap", None), ("DONE", "tap", 7), (plan, "tap", 8), ("PAY", "tap", "STATUS")]
        for data, how, after in plan_of:
            sign = f"+{pin}" if data.startswith("CITY") else "DONE" if data.startswith("+") else after if isinstance(after, str) else step(after)
            self.expect(lambda: self.tap(data) if how == "tap" else self.type_only(data), sign)
            if data == upto:
                break
        return self

    @property
    def worker(self):
        return one(f"SELECT id FROM workers WHERE phone='{self.phone}'")

    def cover_now(self):
        """The demo console's "skip the wait"."""
        status, got, _ = api("POST", "/demo/skip-wait", dict(phone=self.phone))
        assert status == 200, got
        return self


def shift_now():
    """The button for a shift that is on at this moment in India (night runs to 2 AM), or None between 2 and 6 AM."""
    hour = (time.gmtime().tm_hour * 60 + time.gmtime().tm_min + 330 + 60 * int(os.environ.get("SYSTEM_AHEAD", 0))) // 60 % 24
    return "3" if hour >= 18 or hour < 2 else "2" if hour >= 9 else "1" if hour >= 6 else None


def storm(pin, kind="storm", hours=2):
    status, got, _ = api("POST", "/demo/storm", dict(pincode=pin, kind=kind, hours=hours))
    assert status == 202, (status, got)
    return got["id"]


def progress(run):
    return get(f"/demo/storm/{run}")


def finished(run, seconds=100):
    return until(lambda: (lambda p: p if p["finished"] else None)(progress(run)), f"the storm to finish ({pin_of(run)})", seconds)


def pin_of(run):
    return one(f"SELECT pincode FROM demo_runs WHERE id='{run}'")


def paid_once(where):
    """Compare our records with the bank's own list. `where` picks the claims (c)."""
    claims, payouts, paid, transfers, wrong = map(int, sql(
        "SELECT COUNT(DISTINCT c.id), COUNT(DISTINCT p.id), COUNT(DISTINCT IF(p.status='paid',p.id,NULL)), COUNT(t.idempotency_key), COALESCE(SUM(t.amount<>p.amount),0) "
        f"FROM claims c LEFT JOIN payouts p ON p.claim_id=c.id LEFT JOIN mock_transfers t ON LEFT(t.idempotency_key,36)=p.id WHERE {where}")[0])
    assert paid == transfers and wrong == 0 and claims > 0, dict(claims=claims, payouts=payouts, paid=paid, transfers=transfers, wrong_amounts=wrong)
    return f"{claims} claims, {payouts} payouts, {transfers} transfers"


def all_paid(run):
    """Every approved or reviewed claim of a demo storm was paid once."""
    event = one(f"SELECT event_id FROM demo_runs WHERE id='{run}'")
    due = int(one(f"SELECT COUNT(*) FROM claims WHERE event_id={event} AND status IN ('approved','review')"))
    paid = int(one(f"SELECT COUNT(*) FROM payouts p JOIN claims c ON c.id=p.claim_id WHERE c.event_id={event} AND p.status='paid'"))
    assert due == paid > 0, f"{due} should be paid, {paid} were"
    return paid_once(f"c.event_id={event}")


def healthy():
    return until(lambda: http("GET", f"{SITE}/api/v1/health")[1]["status"] == "ok", "the system to be healthy", 90)


def check_weather(pins):
    """Look at the sky now, instead of at the next five-minute check: old readings are marked as out of date and a check is queued, as the scheduler does."""
    for key in redis("--scan", "--pattern", "signal:*").split():
        held = json.loads(redis("GET", key))
        redis("SET", key, json.dumps({**held, "fetched": 0}), "KEEPTTL")
    before = int(one("SELECT COALESCE(MAX(id),0) FROM dci_logs"))
    for pin in pins:
        sql("INSERT INTO outbox (topic,job,payload,available_at,created_at,updated_at) VALUES "
            f"('zones','zones.check','{{\"pincode\":\"{pin}\"}}',UTC_TIMESTAMP(3),UTC_TIMESTAMP(3),UTC_TIMESTAMP(3))")
    rows = lambda: sql(f"SELECT pincode,score,weather,official_alert,detail FROM dci_logs WHERE id>{before} AND NOT is_simulated AND pincode IN ({','.join(pins)}) ORDER BY id")
    until(lambda: len({r[0] for r in rows()}) == len(pins), "the areas to be checked", 60)
    return {r[0]: dict(score=int(r[1]), weather=None if r[2] == "NULL" else int(r[2]), alert=r[3] == "1", detail=json.loads(r[4].replace("\\\\", "\\"))) for r in rows()}
