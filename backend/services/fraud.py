"""Three stages: fixed rules, an anomaly model, then a classifier.

Missing location data can only ever lead to a review, never to a block.
"""
from datetime import datetime, timedelta
from math import asin, cos, radians, sin, sqrt

import db
from ml import features, models

MIN_PINGS = 3
APPROVE_BELOW, BLOCK_FROM = 0.30, 0.70
IMPOSSIBLE_KMH = 200


def distance_km(a_lat, a_lng, b_lat, b_lng) -> float:
    p = radians(b_lat - a_lat), radians(b_lng - a_lng)
    h = sin(p[0] / 2) ** 2 + cos(radians(a_lat)) * cos(radians(b_lat)) * sin(p[1] / 2) ** 2
    return 12742 * asin(sqrt(h))


def _speed(a: dict, b: dict) -> float:
    hours = max((b["created_at"] - a["created_at"]).total_seconds(), 60) / 3600
    return distance_km(a["lat"], a["lng"], b["lat"], b["lng"]) / hours


def travel(pings: list[dict]) -> tuple[float, int]:
    """The fastest believable speed, and how many readings jumped.

    Phones sometimes report one wrong place. That is one jump, not a jump there and another back.
    """
    fastest, jumps, last = 0.0, 0, None
    for i, p in enumerate(pings):
        if last is None:
            last = p
            continue
        speed = _speed(last, p)
        if speed <= IMPOSSIBLE_KMH:
            fastest, last = max(fastest, speed), p
            continue
        jumps += 1
        if i + 1 == len(pings) or _speed(last, pings[i + 1]) > IMPOSSIBLE_KMH:
            last = p  # the next reading doesn't fit the old place either, so the phone is now here
    return fastest, jumps


async def gather(claim: dict, end: datetime, payout_ratio: float) -> tuple[dict, dict]:
    pings = await db.fetch("SELECT lat, lng, pincode, network, is_mocked, created_at FROM telemetry_pings WHERE worker_id = :w "
                           "AND created_at BETWEEN :a AND :b ORDER BY created_at",
                           w=claim["worker_id"], a=claim["started_at"] - timedelta(hours=1), b=end)
    w = await db.one("SELECT w.gig_score, w.created_at, w.device_id, (SELECT COUNT(*) FROM workers d WHERE d.device_id = w.device_id) AS same_phone, "
                     "(SELECT COUNT(*) FROM workers u WHERE u.upi_id = w.upi_id) AS same_upi, "
                     "(SELECT COUNT(*) FROM claims c WHERE c.worker_id = w.id AND c.created_at > :now - INTERVAL 7 DAY AND c.id <> :id) AS c7, "
                     "(SELECT COUNT(*) FROM claims c WHERE c.worker_id = w.id AND c.created_at > :now - INTERVAL 30 DAY AND c.id <> :id) AS c30 "
                     "FROM workers w WHERE w.id = :w", w=claim["worker_id"], now=claim["created_at"], id=claim["id"])
    fastest, jumps = travel(pings)
    values = dict(pings=len(pings), zone_pct=sum(p["pincode"] == claim["pincode"] for p in pings) / len(pings) if pings else 1.0,
                  speed_kmh=fastest, device_workers=max(1, w["same_phone"], w["same_upi"]),
                  account_days=(claim["created_at"] - w["created_at"]).days, claims_7d=w["c7"], claims_30d=w["c30"],
                  gig_score=w["gig_score"], payout_ratio=payout_ratio, networks=len({p["network"] for p in pings if p["network"]}) or 1)
    facts = dict(mocked=sum(bool(p["is_mocked"]) for p in pings), jumps=jumps,
                 same_phone=w["same_phone"], same_upi=w["same_upi"])
    return values, facts


def check_rules(v: dict, facts: dict) -> list[dict]:
    flags = []

    def flag(rule, severity, detail):
        flags.append(dict(rule=rule, severity=severity, detail=detail))
    if facts["mocked"] >= MIN_PINGS:
        flag("mock_location", "block", "The phone reported a fake-location app")
    elif facts["mocked"]:
        flag("mock_location", "review", "One or two location readings looked fake")
    for rule, count, what in (("shared_device", facts["same_phone"], "use the same phone"), ("shared_upi", facts["same_upi"], "are paid into the same UPI ID")):
        if count >= 3:
            flag(rule, "block", f"{count} accounts {what}")
        elif count == 2:
            flag(rule, "review", f"Two accounts {what}")
    if facts["jumps"] >= 2:
        flag("impossible_travel", "block", "Location jumped faster than anyone can travel, more than once")
    elif facts["jumps"]:
        flag("impossible_travel", "review", "One location reading jumped too far")
    if v["pings"] < MIN_PINGS:
        flag("little_location_data", "info", "Too few location readings to confirm the area")
    elif v["zone_pct"] < 0.5:
        flag("zone_mismatch", "review", "Most location readings were outside the affected area")
    return flags


async def judge(claim: dict, end: datetime, payout_ratio: float) -> dict:
    values, facts = await gather(claim, end, payout_ratio)
    flags = check_rules(values, facts)
    score = models.fraud_score(features.fraud_row(**values))
    severities = {f["severity"] for f in flags}
    enough = values["pings"] >= MIN_PINGS
    if "block" in severities:
        decision = "blocked"
    elif score is not None and score >= BLOCK_FROM and enough and "review" in severities:
        # The model learned from made-up data, so on its own it can only ask a person to look.
        decision = "blocked"
        flags.append(dict(rule="model", severity="block", detail="The pattern closely matches known fraud"))
    elif severities or (score is not None and score >= APPROVE_BELOW):
        decision = "review"
        if not flags:
            flags.append(dict(rule="model", severity="review", detail="The pattern is unusual"))
    else:
        decision = "approved"
    return dict(decision=decision, flags=flags, reasons=[f["detail"] for f in sorted(flags, key=lambda f: f["severity"] != "block")],
                score=score, source="rules" if score is None else "model", suspicious="review" in severities)
