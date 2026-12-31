"""Payout arithmetic, checked by hand."""
from datetime import date, datetime

import pytest

from services import rules
from services.dci_engine import calculate_dci, get_severity_tier
from config.city_dci_weights import CITY_DCI_WEIGHTS, get_city_weights
from utils import clock

DAY = date(2026, 12, 30)


def ist(h, m=0, day=30):
    return clock.to_utc(datetime(2026, 12, day, h, m))


def test_worked_example_from_the_plan():
    # Rs 1000 a day, 2 of 8 hours lost, multiplier 1.3 -> 325, under the 40% limit of 400.
    assert rules.payout(1000, 120, 480, 1.3, 40) == (325.0, 400.0, 325.0)


def test_payout_never_exceeds_the_plan_limit():
    assert rules.payout(1000, 480, 480, 2.0, 40) == (2000.0, 400.0, 400.0)


def test_outage_pays_half():
    assert rules.payout(1000, 120, 480, 1.0, 40, outage=True)[2] == 125.0


@pytest.mark.parametrize("shift,start,end,expected", [
    ("morning", ist(6), ist(14), 480),
    ("morning", ist(13), ist(17), 60),        # only the hour before the shift ended
    ("day", ist(14), ist(16), 120),
    ("day", ist(5), ist(8), 0),               # over before the shift began
    ("night", ist(20), ist(23), 180),
    ("night", ist(23), ist(1, day=31), 60),   # the part before midnight
    ("night", ist(23, day=29), ist(1), 60),   # the part after midnight belongs to the 30th
    ("flexible", ist(0), ist(23, 59), 480),   # never more than a full 8-hour day
])
def test_lost_minutes(shift, start, end, expected):
    assert rules.lost_minutes(shift, DAY, start, end) == expected


def test_only_checked_in_time_counts():
    sessions = [(ist(14), ist(14, 30)), (ist(15), None)]
    assert rules.lost_minutes("day", DAY, ist(14), ist(16), sessions) == 90


@pytest.mark.parametrize("weeks,expected", [(0, 900), (2, 900), (3, 870), (4, 840), (5, 800), (40, 800)])
def test_new_workers_blend_from_the_city_average(weeks, expected):
    assert rules.blend_baseline(800, 900, weeks) == expected


def test_no_history_uses_the_city_average():
    assert rules.blend_baseline(None, 900, 10) == 900


def test_weights_add_up_for_every_city():
    for city in CITY_DCI_WEIGHTS:
        assert sum(get_city_weights(city).values()) == pytest.approx(1)


def test_score_uses_city_weights():
    s = dict(weather=100, aqi=0, heat=0, social=0, platform=0)
    assert calculate_dci(s, "Mumbai") == 40 and calculate_dci(s, "Delhi") == 15


def test_missing_signals_are_left_out_not_counted_as_zero():
    # Mumbai without platform (0.15): (100*0.40 + 100*0.25) / 0.85 = 76
    assert calculate_dci(dict(weather=100, aqi=0, heat=0, social=100, platform=None), "Mumbai") == 76
    assert calculate_dci({}, "Mumbai") == 0


def test_very_heavy_rain_lifts_a_low_score_and_never_lowers_a_high_one():
    rain = dict(weather=100, aqi=0, heat=0, social=0, platform=None)
    assert calculate_dci(rain, "Mumbai", at_least=65) == 65
    assert calculate_dci(rain | dict(social=100), "Mumbai", at_least=65) == 76
    assert calculate_dci(rain, "Mumbai", official_alert=True, at_least=65) == 95


def test_official_alert_overrides():
    assert calculate_dci({}, "Delhi", official_alert=True) == 95


@pytest.mark.parametrize("score,tier", [(0, "none"), (30, "low"), (50, "moderate"), (65, "high"), (80, "critical"), (95, "catastrophic")])
def test_severity(score, tier):
    assert get_severity_tier(score) == tier
