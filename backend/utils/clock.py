"""One source of time, so tests can move the clock.

Database times are naive UTC. Business rules (shifts, days, weeks) use Indian time.
"""
from datetime import date, datetime, time, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
_fixed: datetime | None = None


def utcnow() -> datetime:
    """Whole milliseconds, because that is what MySQL stores; finer values would not compare equal."""
    now = _fixed or datetime.now(timezone.utc).replace(tzinfo=None)
    return now.replace(microsecond=now.microsecond // 1000 * 1000)


def set_fixed(value: datetime | None) -> None:
    """Tests only: freeze the clock at a naive UTC time, or None to release it."""
    global _fixed
    _fixed = value


def to_ist(utc: datetime) -> datetime:
    return utc.replace(tzinfo=timezone.utc).astimezone(IST).replace(tzinfo=None)


def to_utc(ist: datetime) -> datetime:
    return ist.replace(tzinfo=IST).astimezone(timezone.utc).replace(tzinfo=None)


def ist_today(now: datetime | None = None) -> date:
    return to_ist(now or utcnow()).date()


def ist_day_bounds(day: date) -> tuple[datetime, datetime]:
    """UTC start and end of an Indian calendar day."""
    start = to_utc(datetime.combine(day, time.min))
    return start, start + timedelta(days=1)


def iso(value: datetime | None) -> str | None:
    return None if value is None else value.isoformat(timespec="milliseconds") + "Z"
