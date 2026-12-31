"""Scores an area, and opens and closes disruption events."""
from datetime import datetime, timedelta

import cache
import db
from queueing import jobs
from services import app_settings, claims
from services.dci_engine import SIGNALS, calculate_dci, get_severity_tier
from config.city_dci_weights import get_city_weights
from utils import clock

LOW_CHECKS_TO_CLOSE = 2
OUTAGE_AFTER = timedelta(minutes=30)
# No check for this long means the server was off, not that the storm went on.
MAX_GAP = timedelta(minutes=30)


def main_cause(reading: dict, city: str) -> str:
    if reading.get("very_heavy_rain"):
        return "weather"
    if reading["official_alert"]:
        if reading.get("alert_cause"):
            return reading["alert_cause"]
    weights = get_city_weights(city)
    hazards = {s: (reading["scores"].get(s) or 0) * weights[s] for s in SIGNALS}
    return max(hazards, key=hazards.get)


async def process_zone(pincode: str, reading: dict, now: datetime, simulated: bool = False) -> dict | None:
    """Record one check of an area. Repeating a check has no effect."""
    trigger = await app_settings.get("trigger_score")
    result = await db.retrying(lambda: _process(pincode, reading, now, simulated, trigger))
    if result:
        await cache.put(f"dci:score:{pincode}", result, 1800)
        await cache.attempt(lambda r: r.zadd("zones:by_dci", {pincode: result["score"]}))
        await cache.drop("dashboard", "zones")
        await cache.publish("dci", pincode=pincode, score=result["score"])
        if result["new_claims"]:
            await cache.publish("claims", pincode=pincode, count=result["new_claims"])
    return result


async def _process(pincode, reading, now, simulated, trigger):
    async with db.tx() as c:
        # Locking the area's row makes checks of the same area take turns.
        zone = await db.row(c, "SELECT * FROM zones WHERE pincode = :p FOR UPDATE", p=pincode)
        event = await db.row(c, "SELECT * FROM dci_events WHERE pincode = :p AND ended_at IS NULL FOR UPDATE", p=pincode)
        if event and bool(event["is_simulated"]) != simulated:
            return None  # a demo and live checks never touch each other's events
        last = event["last_checked_at"] if event else None if simulated else zone["last_checked_at"]
        if last and last >= now:
            return None
        gap = last is not None and now - last > MAX_GAP

        score = calculate_dci(reading["scores"], zone["city"], reading["official_alert"],
                              at_least=trigger if reading.get("very_heavy_rain") else 0)
        down_since = None
        if not reading["weather_ok"]:
            down_since = now if gap or zone["weather_down_since"] is None else zone["weather_down_since"]
        if not simulated:
            await db.run(c, "UPDATE zones SET last_checked_at = :n, weather_down_since = :d WHERE pincode = :p",
                         n=now, d=down_since, p=pincode)
        s = reading["scores"]
        await db.run(c, "INSERT INTO dci_logs (pincode, score, severity, weather, aqi, heat, social, platform, official_alert, "
                        "signals_used, is_simulated, detail, created_at) VALUES (:p, :s, :sev, :weather, :aqi, :heat, :social, "
                        ":platform, :o, :used, :sim, :detail, :n)", p=pincode, s=score, sev=get_severity_tier(score),
                     o=reading["official_alert"], used=sum(s.get(k) is not None for k in SIGNALS), sim=simulated,
                     detail=reading["detail"], n=now, **{k: s.get(k) for k in SIGNALS})

        if event and gap:
            await _close(c, event, event["last_checked_at"])
            event = None
        severe = score >= trigger
        outage = down_since is not None and now - down_since > OUTAGE_AFTER
        if event and event["kind"] == "outage" and severe:
            await _close(c, event, now)
            event = None
        if event is None and (severe or outage):
            event = await _open(c, zone, reading, score, now, simulated, None if severe else down_since)
        elif event and (outage if event["kind"] == "outage" else severe):
            await db.run(c, "UPDATE dci_events SET peak_score = GREATEST(peak_score, :s), low_checks = 0, first_low_at = NULL, "
                            "last_checked_at = :n WHERE id = :i", s=score, n=now, i=event["id"])
        elif event:
            low, first_low = event["low_checks"] + 1, event["first_low_at"] or now
            await db.run(c, "UPDATE dci_events SET low_checks = :l, first_low_at = :f, last_checked_at = :n WHERE id = :i",
                         l=low, f=first_low, n=now, i=event["id"])
            if low >= LOW_CHECKS_TO_CLOSE:
                await _close(c, event, first_low)
            event = None  # no new claims while the score is low
        created = 0
        if event and not event["excluded_reason"]:
            created = await claims.create_for_event(c, event, now)
        return dict(pincode=pincode, area=zone["area"], city=zone["city"], score=score, severity=get_severity_tier(score),
                    signals=s, signals_used=sum(s.get(k) is not None for k in SIGNALS), official_alert=reading["official_alert"],
                    detail=reading["detail"], simulated=simulated, checked_at=clock.iso(now), new_claims=created)


async def _open(c, zone, reading, score, now, simulated, down_since):
    kind, cause, started, excluded = "disruption", main_cause(reading, zone["city"]), now, None
    if down_since:
        kind, cause, started = "outage", "data_outage", down_since
    elif cause == "social":
        planned = await db.row(c, "SELECT name FROM calendar_events WHERE kind = 'scheduled' AND city IN ('*', :c) "
                                  "AND :d BETWEEN start_date AND end_date LIMIT 1", c=zone["city"], d=clock.ist_today(now))
        if planned:
            excluded = f"Scheduled in advance: {planned['name']}"[:160]
    r = await db.run(c, "INSERT INTO dci_events (pincode, kind, cause, peak_score, started_at, last_checked_at, excluded_reason, "
                        "is_simulated) VALUES (:p, :k, :c, :s, :a, :n, :e, :sim)", p=zone["pincode"], k=kind, c=cause, s=score,
                     a=started, n=now, e=excluded, sim=simulated)
    return dict(id=r.lastrowid, pincode=zone["pincode"], kind=kind, started_at=started, excluded_reason=excluded)


async def _close(c, event, ended_at) -> None:
    await db.run(c, "UPDATE dci_events SET ended_at = GREATEST(:e, started_at) WHERE id = :i", e=ended_at, i=event["id"])
    await claims.queue_assessment(c, "event_id = :x", x=event["id"])


@jobs.handler("zones.check")
async def check_zone(payload: dict) -> None:
    from services import signals
    zone = await db.one("SELECT * FROM zones WHERE pincode = :p", p=payload["pincode"])
    await process_zone(zone["pincode"], await signals.collect(zone), clock.utcnow())
