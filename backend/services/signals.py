"""Collects the five signals for an area.

Each source has a time limit and is skipped for a minute after three failures.
A failed source falls back to its last good reading for 30 minutes, marked as old.
After that it is reported as missing. Nothing is ever made up.
"""
import asyncio
import calendar
import logging
import re
import time
from datetime import datetime, timedelta
from html import unescape
from xml.etree import ElementTree

import feedparser
import httpx

import cache
from config.settings import get_settings
from utils import clock

log = logging.getLogger("gigkavach.signals")
LAST_GOOD = timedelta(minutes=30)
VERY_HEAVY_RAIN = 115.6  # mm in 24 hours, the India Meteorological Department's own line
_transport = None  # tests replace this
_breakers: dict[str, list] = {}  # source -> [failures, skip until]
_memory: dict[str, dict] = {}  # this process's own copy, for when Redis is down

FEEDS = {"Bengaluru": "bangalore", "Chennai": "chennai", "Delhi": "Delhi", "Mumbai": "mumbai"}
SOCIAL = re.compile(r"\b(bandh|curfew|section 144|shutdown|riots?|unrest|road blockades?|(?:transport|auto|taxi|bus|cab) strike)\b", re.I)
ALERT_CAUSES = (("weather", r"rain|flood|cyclone|thunder|storm"), ("heat", r"heat"), ("aqi", r"smog|air quality"), ("social", r"curfew|bandh"))
# Alerts are often written only in the state's own language.
CITY_NAMES = {"Bengaluru": r"bengaluru|bangalore|ಬೆಂಗಳೂರು", "Chennai": r"chennai|சென்னை", "Delhi": r"\bdelhi\b|दिल्ली", "Mumbai": r"mumbai|मुंबई|मुम्बई"}
ALERT_ROW = re.compile(r'identifier=(\d+)">(.*?)</a>', re.S)


def rain_score(mm_per_hour: float) -> int:
    return 100 if mm_per_hour > 50 else 70 if mm_per_hour > 20 else 40 if mm_per_hour > 5 else 0


def very_heavy(mm_per_hour: float, mm_in_24_hours: float | None) -> bool:
    """Enough rain to stop work whatever the other signals say."""
    return mm_per_hour > 50 or (mm_in_24_hours or 0) >= VERY_HEAVY_RAIN


def aqi_score(aqi: float) -> int:
    return 100 if aqi > 300 else 70 if aqi > 200 else 40 if aqi > 100 else 0


def heat_score(celsius: float) -> int:
    return 100 if celsius > 42 else 0 if celsius < 38 else int(50 + (celsius - 38) / 4 * 50)


class Skipped(Exception):
    pass


def _sane(value, low: float, high: float) -> float:
    """A broken sensor must not look like a storm, or hide one."""
    if not low <= float(value) <= high:
        raise ValueError(f"impossible reading {value}")
    return float(value)


def _weather(rain, temp, source: str, rain_24h: float | None = None) -> dict:
    return dict(rain=round(_sane(rain, 0, 500), 1), rain_24h=rain_24h, temp=_sane(temp, -40, 60), source=source)


def _day_of_rain(body: dict) -> float | None:
    """The last 24 hourly totals added up. An unreadable history is unknown; the current reading still counts."""
    try:
        known = [_sane(mm, 0, 500) for mm in body["hourly"]["precipitation"] if mm is not None]
    except (KeyError, TypeError, ValueError):
        return None
    return round(sum(known), 1) if known else None


def _current(body: dict) -> dict:
    """Open-Meteo says when a reading is from; one that stopped moving hours ago isn't current."""
    now = body["current"]
    if "time" in now and clock.utcnow() - datetime.fromisoformat(now["time"]) > timedelta(hours=3):
        raise ValueError(f"reading is from {now['time']}")
    return now


def _feed(content: bytes) -> list:
    """A login or error page is not an empty feed: without this check it would read as 'nothing happened'."""
    feed = feedparser.parse(content)
    if not feed.version:
        raise ValueError("not a news feed")
    return feed.entries


async def _get(source: str, url: str, **params) -> httpx.Response:
    failures, until = _breakers.get(source, (0, 0))
    if time.monotonic() < until:
        raise Skipped(f"{source} is being skipped after repeated failures")
    try:
        async with httpx.AsyncClient(timeout=6, transport=_transport, follow_redirects=True, headers={"User-Agent": "GigKavach-student-demo"}) as http:
            r = await http.get(url, params=params or None)
            r.raise_for_status()
    except httpx.HTTPError:
        failures += 1
        _breakers[source] = [0, time.monotonic() + 60] if failures >= 3 else [failures, 0]
        raise
    _breakers.pop(source, None)
    return r


async def _tomorrow(zone):
    r = await _get("tomorrow.io", "https://api.tomorrow.io/v4/weather/realtime", location=f"{zone['lat']},{zone['lng']}",
                   apikey=get_settings().TOMORROW_IO_API_KEY)
    v = r.json()["data"]["values"]
    return _weather(v.get("precipitationIntensity") or v.get("rainIntensity") or 0, v["temperature"], "Tomorrow.io")


async def _open_meteo(zone):
    r = await _get("open-meteo", "https://api.open-meteo.com/v1/forecast", latitude=zone["lat"], longitude=zone["lng"],
                   current="temperature_2m,precipitation", hourly="precipitation", past_hours=23, forecast_hours=1)
    now = _current(r.json())
    # Rain is the total over a short interval; turn it into millimetres an hour.
    return _weather(float(now["precipitation"]) * 3600 / now["interval"], now["temperature_2m"], "Open-Meteo", _day_of_rain(r.json()))


async def _aqicn(zone):
    r = await _get("aqicn", f"https://api.waqi.info/feed/geo:{zone['lat']};{zone['lng']}/", token=get_settings().AQICN_API_TOKEN)
    return dict(aqi=_sane(r.json()["data"]["aqi"], 0, 2000), source="AQICN")


async def _open_meteo_air(zone):
    r = await _get("open-meteo-air", "https://air-quality-api.open-meteo.com/v1/air-quality", latitude=zone["lat"], longitude=zone["lng"], current="us_aqi")
    return dict(aqi=_sane(_current(r.json())["us_aqi"], 0, 2000), source="Open-Meteo air quality")


def _recent(entry, hours: int) -> bool:
    published = entry.get("published_parsed")
    return bool(published) and time.time() - calendar.timegm(published) < hours * 3600


async def _news(zone):
    r = await _get("news", f"https://www.thehindu.com/news/cities/{FEEDS[zone['city']]}/feeder/default.rss")
    titles = [e.title for e in _feed(r.content) if _recent(e, 12) and SOCIAL.search(e.title)]
    return dict(headlines=titles[:3], score=min(100, 35 * len(titles)), source="The Hindu")


def _alert_list(r: httpx.Response) -> list[tuple[str, str]]:
    """(identifier, title) of each alert. The site sends a web page where its address promises a feed, so both are read."""
    if "CAP Disaster Alert Feeds" in r.text:
        return [(number, unescape(title)) for number, title in ALERT_ROW.findall(r.text)]
    links = [(re.search(r"identifier=(\d+)", e.get("link", "")), e.title) for e in _feed(r.content)]
    return [(found[1], title) for found, title in links if found]


async def _official(zone):
    """An official alert counts while it is in force, if the government rates it Extreme and names this city."""
    base = "https://sachet.ndma.gov.in/cap_public_website/"
    city, unread = re.compile(CITY_NAMES[zone["city"]], re.I), None
    for number, title in _alert_list(await _get("ndma", base + "rss/rss_india.xml")):
        if not city.search(title):
            continue
        try:
            cap = ElementTree.fromstring((await _get("ndma", base + "FetchXMLFile", identifier=number)).content)
        except (ElementTree.ParseError, httpx.HTTPError, Skipped) as e:
            unread = e
            continue
        facts = {}
        for x in cap.iter():
            facts.setdefault(x.tag.rsplit("}", 1)[-1], (x.text or "").strip())
        ends = datetime.fromisoformat(facts["expires"]).timestamp() if facts.get("expires") else time.time() + 6 * 3600
        cause = next((c for c, words in ALERT_CAUSES if re.search(words, f"{title} {facts.get('event', '')}", re.I)), None)
        if facts.get("severity") == "Extreme" and facts.get("msgType") != "Cancel" and cause and ends > time.time():
            return dict(alert=True, cause=cause, title=title[:200], ends=ends, source="NDMA")
    if unread:
        raise unread  # "no alert" would be a guess
    return dict(alert=False, source="NDMA")


async def _reading(name: str, place: str, minutes: int, fetchers, zone) -> dict | None:
    """Fresh reading if we have one, else fetch, else the last good one for up to 30 minutes."""
    key = f"signal:{name}:{place}"
    held = await cache.get(key) or _memory.get(key)
    now = time.time()
    if held and now - held["fetched"] < minutes * 60:
        return {**held, "old": False}
    for fetch in fetchers:
        try:
            reading = {**await fetch(zone), "fetched": now, "good_at": now}
            _memory[key] = reading
            await cache.put(key, reading, int(LAST_GOOD.total_seconds()) + minutes * 60)
            return {**reading, "old": False}
        except Skipped:
            pass
        except Exception as e:  # a source may also send something unreadable
            log.warning("%s failed for %s: %s", fetch.__name__, place, type(e).__name__)
    if held and now - held["good_at"] < LAST_GOOD.total_seconds() + minutes * 60:
        return {**held, "old": True}
    return None


async def collect(zone: dict) -> dict:
    empty = dict(weather=None, aqi=None, heat=None, social=None, platform=None)
    s = get_settings()
    if not s.LIVE_SIGNALS:
        return dict(scores=empty, official_alert=False, very_heavy_rain=False, weather_ok=True, detail={"live": False})
    pin, city = zone["pincode"], zone["city"]
    weather, air, news, official = await asyncio.gather(
        _reading("weather", pin, 10, [_tomorrow, _open_meteo] if s.TOMORROW_IO_API_KEY else [_open_meteo], zone),
        _reading("aqi", pin, 30, [_aqicn, _open_meteo_air] if s.AQICN_API_TOKEN else [_open_meteo_air], zone),
        _reading("news", city, 10, [_news], zone),
        _reading("official", city, 10, [_official], zone))
    # If nothing outside answers, our own internet is down. That isn't a weather outage, so it must not pay anyone.
    offline = not any((weather, air, news, official))
    show = lambda r, *keys: None if r is None else {k: r.get(k) for k in (*keys, "source", "old")}
    # If the site stops answering during a storm, an alert it gave us stands until its own end time.
    alert = bool(official and official["alert"] and official["ends"] > time.time())
    # Delivery platforms publish no such data, so live scores use four of the five signals.
    return dict(scores=dict(weather=weather and rain_score(weather["rain"]), heat=weather and heat_score(weather["temp"]),
                            aqi=air and aqi_score(air["aqi"]), social=news and news["score"], platform=None),
                very_heavy_rain=weather is not None and very_heavy(weather["rain"], weather.get("rain_24h")),
                official_alert=alert, alert_cause=official["cause"] if alert else None, weather_ok=weather is not None or offline,
                detail=dict(weather=show(weather, "rain", "rain_24h", "temp"), aqi=show(air, "aqi"), social=show(news, "headlines"),
                            official=official["title"] if alert else None, alerts_checked=official is not None, offline=offline))
