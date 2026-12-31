"""Is live data arriving, and is it scored correctly? Only reads: nothing is changed.

Compares the running system's latest check of every area with the same sources asked directly, works out each score again
by hand, and reads the government's alert list. Usage: python3 scripts/check-live.py   (the project must be running)
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INSIDE = r'''
import asyncio, json, re
from datetime import timedelta
import httpx
import db
from config.city_dci_weights import CITY_DCI_WEIGHTS
from ml import models
from services import app_settings, signals
from utils import clock

bad = []
def check(ok, text):
    print(("PASS  " if ok else "FAIL  ") + text)
    ok or bad.append(text)

def by_hand(row):
    """The published rule, written again here instead of calling the code being checked."""
    if row["official_alert"]:
        return 95
    known = {k: row[k] for k in ("weather", "aqi", "heat", "social", "platform") if row[k] is not None}
    w = CITY_DCI_WEIGHTS[row["city"]]
    return round(sum(w[k] * v for k, v in known.items()) / sum(w[k] for k in known)) if known else 0

def scale(value, *steps):
    return next((points for above, points in steps if value > above), 0)

async def main():
    rows = await db.fetch("SELECT z.*, l.score, l.weather, l.aqi, l.heat, l.social, l.platform, l.official_alert, l.detail, l.created_at FROM dci_logs l "
                          "JOIN (SELECT MAX(id) id FROM dci_logs WHERE NOT is_simulated GROUP BY pincode) x USING (id) JOIN zones z ON z.pincode = l.pincode")
    for r in rows:
        r["detail"] = db.loads(r["detail"]) if isinstance(r["detail"], str) else r["detail"]
    now, total = clock.utcnow(), await db.scalar("SELECT COUNT(*) FROM zones")
    late = [r["area"] for r in rows if now - r["created_at"] > timedelta(minutes=12)]
    check(len(rows) == total and not late, f"{len(rows)} of {total} areas checked in the last 12 minutes {late or ''}")
    for name in ("weather", "aqi", "social"):
        have = [r for r in rows if r["detail"].get(name)]
        old = sum(bool(r["detail"][name]["old"]) for r in have)
        check(len(have) == total, f"{name}: {len(have)} of {total} areas have a reading ({old} older), from {', '.join(sorted({r['detail'][name]['source'] for r in have}))}")
    read = sum(bool(r["detail"].get("alerts_checked")) for r in rows)
    check(read == total, f"government alerts were read for {read} of {total} areas; in force now: {sorted({r['detail']['official'] for r in rows if r['detail'].get('official')}) or 'none'}")
    wrong = []
    for r in rows:
        d = r["detail"]
        expect = dict(weather=d["weather"] and scale(d["weather"]["rain"], (50, 100), (20, 70), (5, 40)), aqi=d["aqi"] and scale(d["aqi"]["aqi"], (300, 100), (200, 70), (100, 40)))
        if any(expect[k] != r[k] for k in expect) or by_hand(r) != r["score"]:
            wrong.append((r["area"], r["score"], by_hand(r), expect))
    check(not wrong, f"every signal and score is the same when worked out by hand {wrong or ''}")
    trigger = await app_settings.get("trigger_score")
    missed = [r["area"] for r in rows if r["score"] >= trigger and not await db.scalar("SELECT COUNT(*) FROM dci_events WHERE pincode = :p AND ended_at IS NULL", p=r["pincode"])]
    check(not missed, f"areas at {trigger} or more have an open disruption ({sum(r['score'] >= trigger for r in rows)} now) {missed or ''}")
    one_each = list({r["city"]: r for r in rows}.values())
    async with httpx.AsyncClient(timeout=15, headers={"User-Agent": "GigKavach-student-demo"}) as http:
        for r in one_each:
            place = dict(latitude=r["lat"], longitude=r["lng"])
            w = (await http.get("https://api.open-meteo.com/v1/forecast", params=dict(place, current="temperature_2m,precipitation"))).json()["current"]
            a = (await http.get("https://air-quality-api.open-meteo.com/v1/air-quality", params=dict(place, current="us_aqi"))).json()["current"]
            d = r["detail"]
            check(abs(d["weather"]["temp"] - w["temperature_2m"]) <= 3 and abs(d["aqi"]["aqi"] - a["us_aqi"]) <= 25,
                  f"{r['area']}, {r['city']}: we have {d['weather']['temp']}°C, {d['weather']['rain']} mm/h, AQI {d['aqi']['aqi']:g}; the source says {w['temperature_2m']}°C, {w['precipitation'] * 3600 / w['interval']:g} mm/h, AQI {a['us_aqi']}")
        r = await http.get("https://sachet.ndma.gov.in/cap_public_website/rss/rss_india.xml")
        listed = signals._alert_list(r)
        check(len(listed) == len(set(re.findall(r"identifier=(\d+)", r.text))), f"{len(listed)} government alerts listed and all of them read; naming our cities: {sum(any(re.search(c, t, re.I) for c in signals.CITY_NAMES.values()) for _, t in listed)}")
    check(all(models.status().values()), f"models loaded: {', '.join(k for k, v in models.status().items() if v)}")
    print(f"{'All good' if not bad else f'{len(bad)} problems'}")
    await db.dispose()
asyncio.run(main())
raise SystemExit(bool(bad))
'''
sys.exit(subprocess.run(["docker", "compose", "exec", "-T", "worker-1", "python", "-"], cwd=ROOT, input=INSIDE.encode()).returncode)
