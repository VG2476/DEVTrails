from datetime import datetime, timedelta, timezone
from email.utils import format_datetime

import httpx
import pytest

import cache
from config.settings import get_settings
from services import signals
from tests import factories as f

def reset():
    signals._breakers.clear()
    signals._memory.clear()


async def make_stale():
    """Pretend every reading was fetched long enough ago to need fetching again."""
    await cache.client().flushdb()
    for reading in signals._memory.values():
        reading["fetched"] = 0


ZONE = dict(pincode=f.PIN, city="Bengaluru", state="Karnataka", lat=12.93, lng=77.62)


@pytest.fixture
def web(monkeypatch):
    """Answers for each outside site; a missing one behaves as if it is down."""
    answers = {}

    def handle(request):
        for part, reply in answers.items():
            if part in str(request.url):
                return reply(request) if callable(reply) else reply
        raise httpx.ConnectError("down")
    monkeypatch.setattr(get_settings(), "LIVE_SIGNALS", True)
    monkeypatch.setattr(signals, "_transport", httpx.MockTransport(handle))
    reset()
    yield answers
    reset()


def weather(rain=0, temp=28, interval=900):
    return httpx.Response(200, json={"current": {"interval": interval, "precipitation": rain, "temperature_2m": temp}})


AIR = httpx.Response(200, json={"current": {"us_aqi": 154}})


def news(*titles, hours_ago=1):
    when = format_datetime(datetime.now(timezone.utc) - timedelta(hours=hours_ago))
    items = "".join(f"<item><title>{t}</title><pubDate>{when}</pubDate></item>" for t in titles)
    return httpx.Response(200, text=f"<rss version='2.0'><channel>{items}</channel></rss>")


async def test_readings_come_from_the_sources(web):
    web.update({"//api.open-meteo.com": weather(rain=6, temp=40), "air-quality": AIR, "thehindu": news("Karnataka bandh called for tomorrow")})
    r = await signals.collect(ZONE)
    # 6 mm in 15 minutes is 24 mm an hour; 40 degrees is halfway up the heat scale.
    assert r["scores"] == dict(weather=70, aqi=40, heat=75, social=35, platform=None)
    assert r["weather_ok"] and not r["official_alert"]


def rainy(now, day):
    return httpx.Response(200, json={"current": {"interval": 900, "precipitation": now / 4, "temperature_2m": 28}, "hourly": {"precipitation": day}})


@pytest.mark.parametrize("now, day, total, very_heavy", [
    (0, [5] * 23 + [0.6], 115.6, True), (0, [5] * 23, 115.0, False), (51, [0] * 24, 0, True), (50, [0] * 24, 0, False),
    # A broken history is unknown, not a storm, and doesn't cost us the current reading.
    (0, [9000] + [0] * 23, None, False), (0, [-5] * 24, None, False), (0, ["x"], None, False), (0, None, None, False), (0, [], None, False),
    (0, [120, None], 120, True)])
async def test_very_heavy_rain_is_noticed_over_an_hour_or_a_day(web, now, day, total, very_heavy):
    web.update({"//api.open-meteo.com": rainy(now, day), "air-quality": AIR, "thehindu": news()})
    r = await signals.collect(ZONE)
    assert r["very_heavy_rain"] is very_heavy and r["detail"]["weather"]["rain_24h"] == total and r["weather_ok"]


async def test_no_weather_reading_is_not_very_heavy_rain(web):
    web["thehindu"] = news()
    assert (await signals.collect(ZONE))["very_heavy_rain"] is False


async def test_old_or_unrelated_news_is_ignored(web):
    web.update({"//api.open-meteo.com": weather(), "air-quality": AIR, "thehindu": news("Bandh cripples city", hours_ago=30)})
    assert (await signals.collect(ZONE))["scores"]["social"] == 0
    reset()
    await cache.client().flushdb()
    web["thehindu"] = news("Metro line to open next month")
    assert (await signals.collect(ZONE))["scores"]["social"] == 0


async def test_a_failed_source_uses_the_last_good_reading_and_says_so(web):
    web.update({"//api.open-meteo.com": weather(rain=20), "air-quality": AIR, "thehindu": news()})
    await signals.collect(ZONE)
    del web["//api.open-meteo.com"]
    await make_stale()
    r = await signals.collect(ZONE)
    assert r["scores"]["weather"] == 100 and r["detail"]["weather"]["old"] is True and r["weather_ok"]


async def test_a_source_with_no_reading_is_missing_not_invented(web):
    web.update({"//api.open-meteo.com": weather(), "thehindu": news()})
    r = await signals.collect(ZONE)
    assert r["scores"]["aqi"] is None


async def test_weather_down_counts_as_an_outage_only_if_our_internet_works(web):
    web["thehindu"] = news()
    assert (await signals.collect(ZONE))["weather_ok"] is False
    reset()
    await cache.client().flushdb()
    web.clear()
    r = await signals.collect(ZONE)
    assert r["weather_ok"] is True and r["detail"]["offline"] is True


async def test_a_dead_source_is_skipped_for_a_minute(web):
    calls = []

    def dead(request):
        calls.append(1)
        return httpx.Response(500)
    web.update({"//api.open-meteo.com": dead, "air-quality": AIR, "thehindu": news()})
    for _ in range(6):
        await signals.collect(ZONE)
    assert len(calls) == 3


CAP = ("<alert xmlns='urn:oasis:names:tc:emergency:cap:1.2'><info><event>Heavy Rain</event><severity>{s}</severity>"
       "<area><areaDesc>Bengaluru Urban</areaDesc></area></info></alert>")


@pytest.mark.parametrize("severity,expected", [("Extreme", True), ("Moderate", False)])
async def test_only_an_extreme_official_alert_overrides(web, severity, expected):
    feed = news("Extremely heavy rain very likely over Bengaluru Urban").text.replace(
        "<pubDate>", "<link>https://sachet.ndma.gov.in/cap_public_website/FetchXMLFile?identifier=123</link><pubDate>")
    web.update({"//api.open-meteo.com": weather(), "air-quality": AIR, "thehindu": news(), "rss_india": httpx.Response(200, text=feed),
                "FetchXMLFile": httpx.Response(200, text=CAP.format(s=severity))})
    r = await signals.collect(ZONE)
    assert r["official_alert"] is expected
    if expected:
        assert r["alert_cause"] == "weather"


RAIN = "Extremely heavy rain very likely over Bengaluru Urban"


def ndma_page(*alerts, hours_ago=1):
    """The government site sends this web page, not the feed that its address promises (seen on 30 December 2026)."""
    when = (datetime.now(timezone.utc) - timedelta(hours=hours_ago)).strftime("%a, %d %b %Y %H:%M:%S GMT")
    rows = "".join(f'<dd>\n<a href="https://sachet.ndma.gov.in/cap_public_website/FetchXMLFile?identifier={n}">{t}</a>\n</dd>\n<dt>\n<br>\n'
                   f'<span class="comments">{when}</span>\n</dt>' for n, t in enumerate(alerts, 1))
    return httpx.Response(200, headers={"Content-Type": "text/html;charset=UTF-8"}, text=(
        '<html>\n<head>\n<META http-equiv="Content-Type" content="text/html; charset=UTF-8">\n</head>\n<body>\n<div id="logo">\n'
        '<a href="https://sachet.ndma.gov.in/cap_public_website/rss/rss_india.xml">All India: CAP Disaster Alert Feeds</a>\n</div>\n'
        f'<dl>{rows}</dl></body></html>'))


def cap(severity="Extreme", event="Very Heavy Rain", kind="Alert", hours_left=5):
    ends = (datetime.now(timezone(timedelta(hours=5, minutes=30))) + timedelta(hours=hours_left)).isoformat(timespec="seconds")
    return httpx.Response(200, text=(
        f'<cap:alert xmlns:cap="urn:oasis:names:tc:emergency:cap:1.2"><cap:status>Actual</cap:status><cap:msgType>{kind}</cap:msgType><cap:info>'
        f'<cap:event>{event}</cap:event><cap:severity>{severity}</cap:severity><cap:expires>{ends}</cap:expires></cap:info></cap:alert>'))


def calm(web, page, details=None):
    web.update({"//api.open-meteo.com": weather(), "air-quality": AIR, "thehindu": news(), "rss_india": page, "FetchXMLFile": details or cap()})


@pytest.mark.parametrize("why,page,details,expected", [
    ("a red alert", ndma_page(RAIN), cap(), True),
    ("one in force for longer than six hours", ndma_page(RAIN, hours_ago=10), cap(), True),
    ("not the highest level", ndma_page(RAIN), cap("Severe"), False),
    ("already over", ndma_page(RAIN), cap(hours_left=-1), False),
    ("cancelled", ndma_page(RAIN), cap(kind="Cancel"), False),
    ("another place", ndma_page("Extremely heavy rain over Leh"), cap(), False),
    ("a danger that isn't covered", ndma_page("Avalanche above Bengaluru"), cap(event="Avalanche"), False),
    ("no alerts anywhere", ndma_page(), cap(), False),
])
async def test_official_alerts_are_read_from_the_page_the_government_really_sends(web, why, page, details, expected):
    calm(web, page, details)
    r = await signals.collect(ZONE)
    assert r["official_alert"] is expected and r["detail"]["alerts_checked"] is True, why


async def test_an_alert_written_in_the_citys_own_language_counts(web):
    calm(web, ndma_page("अगले 3 घंटों में दिल्ली में अत्यंत भारी बारिश हो सकती है।"))
    r = await signals.collect({**ZONE, "city": "Delhi", "pincode": "110001"})
    assert r["official_alert"] is True and r["alert_cause"] == "weather"


async def test_one_unreadable_alert_does_not_hide_the_next(web):
    calm(web, ndma_page(RAIN, RAIN), lambda q: httpx.Response(200, text="<oops") if q.url.params["identifier"] == "1" else cap())
    assert (await signals.collect(ZONE))["official_alert"] is True


async def test_a_red_alert_stands_while_the_government_site_is_down_but_not_past_its_end(web, monkeypatch):
    calm(web, ndma_page(RAIN), cap(hours_left=0.5))
    assert (await signals.collect(ZONE))["official_alert"] is True
    del web["rss_india"]
    await make_stale()
    assert (await signals.collect(ZONE))["official_alert"] is True
    now = signals.time.time()
    monkeypatch.setattr(signals.time, "time", lambda: now + 1860)
    assert (await signals.collect(ZONE))["official_alert"] is False


async def test_an_alert_page_we_cannot_read_is_reported_not_taken_as_no_alert(web):
    calm(web, httpx.Response(200, text="<html>Site under maintenance</html>"))
    assert (await signals.collect(ZONE))["detail"]["alerts_checked"] is False


async def test_a_login_page_instead_of_every_site_is_our_own_outage_and_pays_nobody(web):
    web[""] = httpx.Response(200, text="<html>Please log in to this Wi-Fi</html>")
    r = await signals.collect(ZONE)
    assert r["detail"]["offline"] is True and r["weather_ok"] is True


@pytest.mark.parametrize("current", [
    {"interval": 900, "precipitation": 0, "temperature_2m": 900}, {"interval": 900, "precipitation": -5, "temperature_2m": 28},
    {"interval": 900, "precipitation": 900, "temperature_2m": 28}, {"interval": 0, "precipitation": 1, "temperature_2m": 28},
    {"interval": 900, "precipitation": None, "temperature_2m": 28}, {"interval": 900, "precipitation": float("nan"), "temperature_2m": 28},
    {"interval": 900, "precipitation": 20, "temperature_2m": 28, "time": "2020-01-01T00:00"}])
async def test_an_impossible_or_stuck_reading_is_missing_not_scored(web, current):
    import json
    web.update({"//api.open-meteo.com": httpx.Response(200, text=json.dumps({"current": current})), "air-quality": AIR, "thehindu": news()})
    r = await signals.collect(ZONE)
    assert r["scores"]["weather"] is None and r["scores"]["heat"] is None


@pytest.mark.parametrize("score,edges", [
    (signals.rain_score, [(0, 0), (5, 0), (5.1, 40), (20, 40), (20.1, 70), (50, 70), (50.1, 100)]),
    (signals.aqi_score, [(100, 0), (101, 40), (200, 40), (201, 70), (300, 70), (301, 100)]),
    (signals.heat_score, [(37.9, 0), (38, 50), (40, 75), (42, 100), (45, 100)])])
def test_the_edges_of_every_scale(score, edges):
    assert [(x, score(x)) for x, _ in edges] == edges


async def test_live_signals_can_be_switched_off():
    reset()
    await cache.client().flushdb()
    r = await signals.collect(ZONE)
    assert r["weather_ok"] and all(v is None for v in r["scores"].values())
