"""One place that turns facts into model inputs. Training and live use both call these."""
import numpy as np

CITIES = ("Bengaluru", "Chennai", "Delhi", "Mumbai")
CAUSES = ("weather", "aqi", "heat", "social")
SHIFTS = ("morning", "day", "night", "flexible")
FRAUD = ("pings", "zone_pct", "speed_kmh", "device_workers", "account_days", "claims_7d", "claims_30d", "gig_score",
         "payout_ratio", "networks")


def _one_hot(value, options):
    return [float(value == o) for o in options]


def payout_row(score, hour, weekday, month, city, cause) -> np.ndarray:
    return np.array([score, hour, weekday, month, *_one_hot(city, CITIES), *_one_hot(cause, CAUSES)], dtype=float)


def premium_row(gig_score, avg_dci, max_dci, shift) -> np.ndarray:
    return np.array([gig_score, avg_dci, max_dci, *_one_hot(shift, SHIFTS)], dtype=float)


def fraud_row(**v) -> np.ndarray:
    # Large values are capped so one odd reading can't take the model outside what it was trained on.
    caps = dict(pings=50, speed_kmh=1000, device_workers=10, account_days=365, claims_7d=10, claims_30d=30, networks=10)
    return np.array([min(float(v[k]), caps.get(k, np.inf)) for k in FRAUD], dtype=float)
