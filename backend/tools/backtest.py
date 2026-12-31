"""Replays three years of real past weather through the payout rules.  Usage: scripts/backtest.sh

Answers three questions the made-up training data can't: how often would it have paid,
would it have caught known bad days, and do the weekly prices cover the payouts?
"""
import json
import sys
import time
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

import httpx

from config.cities import CITY_BASELINE, ZONES
from ml import models
from services import claims, rules
from services.app_settings import DEFAULTS
from services.dci_engine import calculate_dci
from services.events import main_cause
from services.signals import VERY_HEAVY_RAIN, aqi_score, heat_score, rain_score, very_heavy
from utils import clock

FIRST, LAST = date(2023, 1, 1), date(2025, 12, 31)
DAYS = (LAST - FIRST).days + 1
TRIGGER = DEFAULTS["trigger_score"]
PLANS = {"Basic": (69, 40), "Plus": (89, 50), "Pro": (99, 70)}  # weekly price, % of a day covered
HOUR = timedelta(hours=1)
SOURCES = {"weather": ("https://archive-api.open-meteo.com/v1/archive", "precipitation,temperature_2m"),
           "air": ("https://air-quality-api.open-meteo.com/v1/air-quality", "us_aqi")}

# Chosen from news reports before the replay was first run, so they can't be picked to suit it.
KNOWN_DAYS = [
    ("Bengaluru", date(2024, 10, 22), "Yelahanka flooded, 190 mm",
     "https://www.deccanherald.com/amp/story/india%2Fkarnataka%2Fbengaluru%2Fintense-rainfall-cripples-bengaluru-hundreds-evacuated-3244157"),
    ("Bengaluru", date(2025, 5, 19), "Up to 132 mm overnight", "https://www.business-standard.com/india-news/bengaluru-under-water-again-as-heavy-rainfall-batters-city-125051901363_1.html"),
    ("Chennai", date(2023, 12, 4), "Cyclone Michaung, airport closed", "https://en.wikipedia.org/wiki/Cyclone_Michaung"),
    ("Chennai", date(2024, 10, 15), "Schools and offices closed", "https://thenewsminute.com/tamil-nadu/live-blog-chennai-rains-intensify-meenambakkam-records-50-mm-of-rainfall"),
    ("Chennai", date(2024, 11, 30), "Cyclone Fengal", "https://watchers.news/2024/12/01/record-rains-and-3-dead-as-cyclone-fengal-makes-landfall-over-puducherry-india/"),
    ("Delhi", date(2023, 7, 9), "153 mm in a day", "https://www.business-standard.com/india-news/delhi-records-highest-single-day-rainfall-for-july-since-1982-imd-123070900107_1.html"),
    ("Delhi", date(2024, 6, 28), "228 mm in a day", "https://scroll.in/latest/1069909/delhi-sees-highest-single-day-june-rainfall-in-88-years"),
    ("Delhi", date(2024, 11, 18), "Smog, official AQI 494", "https://www.deccanherald.com/amp/story/india/delhi/delhi-pollution-physical-classes-for-10th-12th-students-suspended-3281706"),
    ("Mumbai", date(2024, 7, 8), "300 mm in six hours", "https://www.geo.tv/latest/553192-heavy-monsoon-300mm-rain-paralyses-life-in-mumbai"),
    ("Mumbai", date(2024, 9, 25), "250 mm in six hours", "https://watchers.news/2024/09/28/mumbai-sees-its-wettest-september-day-in-3-years-after-250-mm-9-8-inches-of-rain-hit-the-city-in-6-hours-india/"),
    ("Mumbai", date(2025, 5, 26), "295 mm in Colaba", "https://www.newsbytesapp.com/news/india/mumbai-breaks-107-year-record-for-may-rainfall/story"),
    ("Mumbai", date(2025, 8, 19), "151 mm in six hours", "https://www.freepressjournal.in/amp/mumbai/mumbai-lashed-by-heavy-rains-santacruz-records-151-mm-in-6-hours"),
]


# ---- The rules being compared. Each turns one hour in one city into (score, cause). ----

def _signals(hour: dict) -> dict:
    # News and delivery platforms have no archive: no news counts as calm, as it does live.
    return dict(weather=rain_score(hour["rain"]), aqi=aqi_score(hour["aqi"]), heat=heat_score(hour["temp"]), social=0, platform=None)


def score_only(hour: dict, city: str) -> tuple[int, str]:
    scores = _signals(hour)
    return calculate_dci(scores, city), main_cause(dict(scores=scores, official_alert=False), city)


def one_extreme(hour: dict, city: str) -> tuple[int, str]:
    score, cause = score_only(hour, city)
    extreme = [s for s, v in _signals(hour).items() if v == 100]
    return (TRIGGER, extreme[0]) if extreme and score < TRIGGER else (score, cause)


def live(hour: dict, city: str) -> tuple[int, str]:
    reading = dict(scores=_signals(hour), official_alert=False, very_heavy_rain=very_heavy(hour["rain"], hour["rain_24h"]))
    return calculate_dci(reading["scores"], city, at_least=TRIGGER if reading["very_heavy_rain"] else 0), main_cause(reading, city)


RULES = {"Score alone": score_only, "Any one extreme signal": one_extreme, "Score or very heavy rain (live)": live}


# ---- The replay ----

def events(hours: list[dict], city: str, rule) -> list[dict]:
    """The live system closes an event after two low checks, ten minutes, so one low hour always ends it."""
    found, now = [], None
    for hour in hours:
        score, cause = rule(hour, city)
        if score < TRIGGER:
            now = None
        elif now:
            now.update(end=hour["at"] + HOUR, peak=max(now["peak"], score))
        else:
            now = dict(start=hour["at"], end=hour["at"] + HOUR, peak=score, cause=cause)
            found.append(now)
    return found


def _days(event: dict) -> list[date]:
    first, last = clock.ist_today(event["start"]), clock.ist_today(event["end"] - timedelta(seconds=1))
    return [first + timedelta(days=i) for i in range((last - first).days + 1)]


def payouts(found: list[dict], shift: str, coverage: int, city: str) -> dict[date, float]:
    """What one honest, always-covered worker on average earnings receives, by day."""
    base, paid, claimed = CITY_BASELINE[city], defaultdict(float), []
    lockout = timedelta(hours=claims.LOCKOUT_HOURS)
    for event in found:
        for day in _days(event):
            begin, close = clock.ist_day_bounds(day)
            start, end = max(event["start"], begin), min(event["end"], close)
            checks = [start + i * HOUR for i in range(int((end - start) / HOUR) + 1) if start + i * HOUR < end]
            made = next((t for t in checks if rules.on_shift(shift, t)
                         and all(e is event or t - at >= lockout for e, at in claimed)), None)
            if made is None:
                continue
            claimed.append((event, made))
            local = clock.to_ist(start)
            multiplier = _multiplier(event["peak"], local.hour, local.weekday(), local.month, city, event["cause"])
            lost = rules.lost_minutes(shift, day, event["start"], end)
            amount = rules.payout(base, lost, rules.shift_length(shift), multiplier, coverage)[2]
            paid[day] = min(base, paid[day] + amount)
    return dict(paid)


def _multiplier(score, hour, weekday, month, city, cause, known={}):
    key = (score, hour, weekday, month, city, cause)
    if key not in known:
        known[key] = models.payout_multiplier(score=score, hour=hour, weekday=weekday, month=month, city=city, cause=cause)[0]
    return known[key]


# ---- Past weather ----

def _download(folder: Path, pin: str, lat: float, lng: float, kind: str) -> dict:
    file = folder / f"{pin}-{kind}.json"
    if not file.exists():
        url, wanted = SOURCES[kind]
        # Starts a day early so the first morning knows the night's rain.
        r = httpx.get(url, timeout=60, params=dict(latitude=lat, longitude=lng, start_date=FIRST - timedelta(days=1), end_date=LAST,
                                                   hourly=wanted, timezone="GMT"))
        r.raise_for_status()
        file.write_text(json.dumps(r.json()["hourly"]))
        time.sleep(2)  # be gentle with a free service
    return json.loads(file.read_text())


def load(folder: Path, zone: tuple) -> list[dict]:
    pin, _, _, _, lat, lng = zone
    weather, air = (_download(folder, pin, lat, lng, kind) for kind in SOURCES)
    if weather["time"] != air["time"]:
        raise SystemExit(f"The weather and air readings of {pin} cover different hours")
    begin, close = clock.ist_day_bounds(FIRST)[0], clock.ist_day_bounds(LAST)[1]
    rain, hours = weather["precipitation"], []
    for i, stamp in enumerate(weather["time"]):
        # A reading is the rain of the hour before it, so it describes the hour that starts one hour earlier.
        at = datetime.fromisoformat(stamp) - HOUR
        if begin <= at < close:
            hours.append(dict(at=at, rain=rain[i], rain_24h=sum(rain[max(0, i - 23):i + 1]), temp=weather["temperature_2m"][i], aqi=air["us_aqi"][i]))
    return hours


# ---- The report ----

def table(head: list, rows: list[list]) -> str:
    return "\n".join("| " + " | ".join(map(str, r)) + " |" for r in (head, ["---"] * len(head), *rows))


def report(folder: Path) -> str:
    areas = [(z, load(folder, z)) for z in ZONES]
    cities = sorted(CITY_BASELINE)
    found = {name: {z[0]: events(hours, z[2], rule) for z, hours in areas} for name, rule in RULES.items()}
    weeks = DAYS / 7

    caught = []
    for city, day, what, link in KNOWN_DAYS:
        pins = [z[0] for z in ZONES if z[2] == city]
        same = [h for z, hours in areas if z[2] == city for h in hours if clock.ist_today(h["at"]) == day]
        seen = [sum(any(day in _days(e) for e in found[name][p]) for p in pins) for name in RULES]
        caught.append([city, day.strftime("%d %b %Y"), f"[{what}]({link})", f"{max(h['rain'] for h in same):.0f} mm", f"{max(h['rain_24h'] for h in same):.0f} mm",
                       f"{max(h['aqi'] for h in same):.0f}", *(f"{n} of {len(pins)}" if n else "missed" for n in seen)])

    often, money = [], []
    for city in cities:
        pins = [z[0] for z in ZONES if z[2] == city]
        often.append([city, *(f"{sum(len({d for e in found[n][p] for d in _days(e)}) for p in pins) / len(pins) / (DAYS / 365.25):.1f}" for n in RULES)])
        for plan, (price, coverage) in PLANS.items():
            cost = [sum(sum(payouts(found[n][p], s, coverage, city).values()) for p in pins for s in rules.SHIFTS)
                    / len(pins) / len(rules.SHIFTS) / weeks for n in RULES]
            money.append([city, f"{plan}, ₹{price}", *(f"₹{c:.0f} ({c / price:.0%})" for c in cost)])
    names = list(RULES)
    hits = [sum(r[i] != "missed" for r in caught) for i in range(6, 9)]
    return "\n\n".join([
        "# Three years of real weather, replayed",
        f"Made by `scripts/backtest.sh`. It puts the hourly rain, temperature and air quality of 20 areas from {FIRST:%d %b %Y} to {LAST:%d %b %Y} "
        "through the same scoring and payout code that runs live.",
        "- **Score alone:** the weighted score must reach 65. This was the rule until this replay was made.\n"
        "- **Any one extreme signal:** also pays when rain passes 50 mm an hour, heat passes 42 °C or the US air quality index passes 300.\n"
        f"- **Score or very heavy rain:** the rule the app uses now. It also pays when rain passes 50 mm an hour, or {VERY_HEAVY_RAIN} mm in 24 hours, the weather department's own line for \"very heavy\".",
        "## Would it have paid on known bad days?\n\nThe days were chosen from news reports before the first run. "
        f"Caught in at least one area: {', '.join(f'{n} {h} of {len(caught)}' for n, h in zip(names, hits))}.\n\n"
        + table(["City", "Day", "What happened", "Most rain in an hour*", "Most rain in 24 hours*", "Worst air*", *names], caught)
        + "\n\n\\* In the past-weather data, not at a weather station.",
        "## Days a year with a payout, in an average area\n\n" + table(["City", *names], often),
        "## Average weekly payout to one worker, and its share of the price\n\nOver 100% means the price doesn't cover the payouts.\n\n" + table(["City", "Plan", *names], money),
        "## What this can't show\n\n"
        "- The past weather is a computer estimate averaged over several kilometres and a whole hour, not a rain gauge. It misses most city cloudbursts: "
        "300 mm in Mumbai on 8 July 2024 appears as 26 mm. On the 11 rain days above, the live source's own saved forecasts gave the same rain as this data, "
        "so the live system has the same blind spot. No scoring rule can fix that; readings from rain gauges could.\n"
        "- News, strikes and official alerts have no archive here, so they count as calm. Live, an official alert rated Extreme pays by itself.\n"
        "- It assumes honest workers on average earnings who are always covered, full price paid, an equal mix of the four shifts, and that all work stops during an event.\n"
        "- Costs of running the business are not included.",
    ]) + "\n"


if __name__ == "__main__":
    print(report(Path(sys.argv[1])), end="")
