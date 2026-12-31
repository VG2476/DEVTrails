#!/usr/bin/env python3
"""Breaks the running system on purpose and checks that nobody is paid twice or missed.

Run it while the stack is up, on demo data only: python3 scripts/failure-test.py
It stops and restarts only GigKavach's own containers.
"""
import json
import os
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV = dict(line.split("=", 1) for line in (ROOT / ".env").read_text().splitlines() if "=" in line and not line.startswith("#"))
BASE = f"http://localhost:{os.environ.get('WEB_PORT') or ENV.get('WEB_PORT') or 8080}/api/v1"
results = []


def docker(*args, check=True):
    return subprocess.run(["docker", "compose", *args], cwd=ROOT, check=check, capture_output=True, text=True).stdout


def sql(query):
    out = docker("exec", "-T", "mysql", "sh", "-c", f'MYSQL_PWD=$MYSQL_PASSWORD mysql -N -u$MYSQL_USER $MYSQL_DATABASE -e "{query}"')
    return out.split()


def call(method, path, body=None, token=None):
    request = urllib.request.Request(BASE + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                     headers={"Content-Type": "application/json", **({"Authorization": f"Bearer {token}"} if token else {})})
    try:
        with urllib.request.urlopen(request, timeout=20) as r:
            return r.status, json.loads(r.read() or b"null"), dict(r.headers)
    except urllib.error.HTTPError as e:
        raw = e.read()
        return e.code, json.loads(raw) if raw.startswith(b"{") else None, dict(e.headers)


def until(check, seconds=60):
    end = time.time() + seconds
    while time.time() < end:
        try:
            if value := check():
                return value
        except (OSError, subprocess.CalledProcessError):
            pass
        time.sleep(0.3)
    raise AssertionError("took too long")


def storm(pincode):
    status, body, _ = call("POST", "/demo/storm", dict(pincode=pincode, kind="storm", hours=2), TOKEN)
    assert status == 202, (status, body)
    return body["id"]


def finished(run):
    status, body, _ = call("GET", f"/demo/storm/{run}", token=TOKEN)
    return body if status == 200 and body["finished"] else None


def paid_exactly_once(run):
    """Compare our payouts with the gateway's own list of transfers."""
    event = sql(f"SELECT event_id FROM demo_runs WHERE id = '{run}'")[0]
    claims, payouts, transfers, wrong = sql(
        f"SELECT (SELECT COUNT(*) FROM claims WHERE event_id = {event} AND status IN ('approved','review')), COUNT(*), COUNT(t.idempotency_key), "
        f"COALESCE(SUM(t.amount <> p.amount OR p.status <> 'paid'), 0) FROM payouts p JOIN claims c ON c.id = p.claim_id "
        f"LEFT JOIN mock_transfers t ON LEFT(t.idempotency_key, 36) = p.id WHERE c.event_id = {event}")
    assert claims == payouts == transfers and int(claims) > 0 and wrong == "0", (claims, payouts, transfers, wrong)
    return f"{claims} claims, {transfers} transfers"


def test(name):
    def wrap(fn):
        began = time.time()
        try:
            detail, ok = fn(), True
        except Exception as e:
            detail, ok = f"{type(e).__name__}: {e}", False
        results.append(ok)
        print(f"{'PASS' if ok else 'FAIL'}  {name}  [{detail}]  {time.time() - began:.0f} s", flush=True)
    return wrap


TOKEN = call("POST", "/auth/login", dict(email="admin@gigkavach.local", password=ENV["ADMIN_PASSWORD"]))[1]["access_token"]


@test("A worker is killed during a storm: the other finishes the job")
def _():
    run = storm("560066")
    until(lambda: call("GET", f"/demo/storm/{run}", token=TOKEN)[1]["claims"])
    docker("kill", "worker-1")
    try:
        until(lambda: finished(run), 100)
        return paid_exactly_once(run)
    finally:
        docker("up", "-d", "worker-1")


@test("Redis is wiped during a storm: MySQL refills the queues")
def _():
    run = storm("560041")
    until(lambda: call("GET", f"/demo/storm/{run}", token=TOKEN)[1]["claims"])
    docker("exec", "-T", "redis", "sh", "-c", "REDISCLI_AUTH=$REDIS_PASSWORD redis-cli FLUSHALL")
    until(lambda: finished(run), 150)
    return paid_exactly_once(run)


@test("Redis is off: pages load, a storm still pays, health warns")
def _():
    docker("stop", "redis")
    try:
        health = until(lambda: (lambda h: h if h[1] and h[1]["redis"] is False else None)(call("GET", "/health")))
        assert health[0] == 200 and health[1]["status"] == "degraded"
        assert call("GET", "/dashboard", token=TOKEN)[0] == 200
        run = storm("560102")
        until(lambda: finished(run), 100)
        return paid_exactly_once(run)
    finally:
        docker("up", "-d", "--wait", "redis")


@test("Main database is off: pages come from the standby, changes are refused")
def _():
    settings = call("GET", "/settings", token=TOKEN)[1]
    before = call("GET", "/payouts", token=TOKEN)[1]["total"]
    docker("stop", "mysql")
    try:
        status, body, headers = until(lambda: (lambda r: r if r[0] == 200 else None)(call("GET", "/payouts", token=TOKEN)))
        assert body["total"] == before and {k.lower(): v for k, v in headers.items()}.get("x-read-only") == "true", (body["total"], before)
        status, body, _h = call("PUT", "/settings", dict(trigger_score=settings["trigger_score"]), TOKEN)
        assert status == 503, status
        assert call("POST", "/demo/storm", dict(pincode="560038"), TOKEN)[0] == 503
    finally:
        docker("up", "-d", "--wait", "mysql")
    until(lambda: call("GET", "/health")[1]["status"] == "ok")
    run = storm("560038")
    until(lambda: finished(run), 100)
    return "recovered, then " + paid_exactly_once(run)


@test("One API process is killed: the site keeps answering")
def _():
    docker("kill", "api-1")
    try:
        codes = [call("GET", "/workers", token=TOKEN)[0] for _ in range(40)]
        assert codes.count(200) == 40, codes
        return "40 of 40 requests answered"
    finally:
        docker("up", "-d", "--wait", "api-1")


@test("The scheduler in charge is killed: the other takes over")
def _():
    host = until(lambda: sql("SELECT SUBSTRING_INDEX(name, ':', -1) FROM heartbeats WHERE kind = 'scheduler' AND detail = 'in charge' AND seen_at > UTC_TIMESTAMP() - INTERVAL 20 SECOND"))[0]
    name = next(s for s in ("scheduler-1", "scheduler-2") if docker("ps", "-q", s).startswith(host))
    docker("kill", name)
    try:
        until(lambda: sql(f"SELECT name FROM heartbeats WHERE kind = 'scheduler' AND detail = 'in charge' AND name <> 'scheduler:{host}' AND seen_at > UTC_TIMESTAMP() - INTERVAL 20 SECOND"), 90)
        return f"{name} replaced"
    finally:
        docker("up", "-d", name)


print(f"{sum(results)} of {len(results)} passed")
raise SystemExit(0 if all(results) else 1)
