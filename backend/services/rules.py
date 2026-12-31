"""The insurance rules as plain functions: no database, no clock."""
from datetime import date, datetime, time, timedelta
from decimal import ROUND_HALF_UP, Decimal

from utils import clock

# Start hour (Indian time) and length. These are the hours the chat shows at sign-up.
SHIFTS = {"morning": (6, 8), "day": (9, 12), "night": (18, 8), "flexible": (6, 17)}
FLEXIBLE_FULL_DAY = 8 * 60  # flexible workers may work any 8 hours between 6 AM and 11 PM


def money(value) -> float:
    return float(Decimal(str(value)).quantize(Decimal("0.01"), ROUND_HALF_UP))


def shift_length(shift: str) -> int:
    """Minutes in a full working day."""
    return FLEXIBLE_FULL_DAY if shift == "flexible" else SHIFTS[shift][1] * 60


def _window(shift: str, day: date) -> tuple[datetime, datetime]:
    begin, hours = SHIFTS[shift]
    start = clock.to_utc(datetime.combine(day, time(begin)))
    return start, start + timedelta(hours=hours)


def on_shift(shift: str, now: datetime) -> bool:
    today = clock.ist_today(now)
    return any(a <= now < b for a, b in (_window(shift, today), _window(shift, today - timedelta(days=1))))


def lost_minutes(shift: str, day: date, start: datetime, end: datetime, sessions=None) -> int:
    """Working minutes lost to an event on one Indian calendar day.

    A night shift crosses midnight, so the day before's shift can count too.
    If the worker checked in that day, only checked-in time counts.
    """
    day_start, day_end = clock.ist_day_bounds(day)
    pieces = []
    for a, b in (_window(shift, day - timedelta(days=1)), _window(shift, day)):
        a, b = max(a, start, day_start), min(b, end, day_end)
        if a < b:
            pieces.append((a, b))
    if sessions:
        pieces = [(max(a, s), min(b, e or end)) for a, b in pieces for s, e in sessions]
    minutes = sum(max(0.0, (b - a).total_seconds()) for a, b in pieces) / 60
    return min(round(minutes), shift_length(shift))


def payout(baseline: float, lost: int, shift_minutes: int, multiplier: float, coverage_pct: int,
           outage: bool = False) -> tuple[float, float, float]:
    """Returns (loss, plan limit, amount before the daily cap)."""
    loss = money(baseline * lost / shift_minutes * multiplier)
    limit = money(baseline * coverage_pct / 100)
    amount = min(loss, limit)
    return loss, limit, money(amount / 2 if outage else amount)


def blend_baseline(own: float | None, city: float, weeks: int) -> float:
    """New workers start on the city average; their own earnings count 30/60/100% from weeks 3/4/5."""
    share = 0 if own is None or weeks < 3 else {3: 0.3, 4: 0.6}.get(weeks, 1.0)
    return money((own or 0) * share + city * (1 - share))
