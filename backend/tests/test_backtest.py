"""The replay of past weather must use the same rules the live system does."""
from datetime import date, datetime, timedelta

from tools import backtest as b

START = datetime(2024, 6, 1, 3, 30)  # 9 AM in India


def hours(n, **values):
    return [dict(at=START + timedelta(hours=i), rain=0, rain_24h=0, temp=30, aqi=50) | {k: v[i] for k, v in values.items()} for i in range(n)]


def test_the_score_alone_leaves_extreme_rain_below_the_trigger():
    assert b.score_only(hours(1, rain=[60])[0], "Mumbai") == (47, "weather")


def test_one_extreme_signal_is_enough_under_the_alternative():
    assert b.one_extreme(hours(1, rain=[60])[0], "Mumbai") == (65, "weather")
    assert b.one_extreme(hours(1, temp=[43])[0], "Delhi") == (65, "heat")
    assert b.one_extreme(hours(1, rain=[30])[0], "Mumbai")[0] < 65


def test_the_live_rule_counts_very_heavy_rain_over_a_day():
    hour = hours(1, rain_24h=[116])[0]
    assert b.one_extreme(hour, "Chennai")[0] < 65
    assert b.live(hour, "Chennai") == (65, "weather")
    assert b.live(hours(1, temp=[43])[0], "Delhi")[0] < 65


def test_neighbouring_hours_join_into_one_event_that_ends_at_the_first_low_hour():
    found = b.events(hours(6, rain=[0, 60, 60, 0, 60, 0]), "Mumbai", b.one_extreme)
    assert [(e["start"] - START, e["end"] - START) for e in found] == [
        (timedelta(hours=1), timedelta(hours=3)), (timedelta(hours=4), timedelta(hours=5))]


def test_an_event_still_running_when_the_data_ends_is_closed_there():
    assert b.events(hours(2, rain=[60, 60]), "Mumbai", b.one_extreme)[0]["end"] == START + timedelta(hours=2)


def event(start, length, peak=65):
    return dict(start=START + timedelta(hours=start), end=START + timedelta(hours=start + length), peak=peak, cause="weather")


def test_a_payout_never_passes_the_plan_limit():
    assert b.payouts([event(0, 12)], "day", 40, "Mumbai") == {date(2024, 6, 1): 400}


def test_no_payout_outside_the_shift():
    assert b.payouts([event(0, 2)], "night", 40, "Mumbai") == {}


def test_a_second_event_within_four_hours_pays_nothing():
    one = b.payouts([event(0, 1)], "day", 70, "Mumbai")
    assert b.payouts([event(0, 1), event(3, 1)], "day", 70, "Mumbai") == one
    assert sum(b.payouts([event(0, 1), event(5, 1)], "day", 70, "Mumbai").values()) > sum(one.values())


def test_a_day_never_pays_more_than_a_days_earnings():
    assert b.payouts([event(0, 5), event(5, 7)], "day", 70, "Mumbai") == {date(2024, 6, 1): 1000}


def test_an_event_over_midnight_pays_each_day_it_touches():
    assert set(b.payouts([event(0, 30)], "day", 40, "Mumbai")) == {date(2024, 6, 1), date(2024, 6, 2)}
