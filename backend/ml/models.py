"""Loads the saved models. Each has a safe answer for when it can't be used."""
import json
import logging
from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np

from ml import features

log = logging.getLogger("gigkavach.models")
SAVED = Path(__file__).parent / "saved"


@lru_cache
def _load(name: str):
    try:
        return joblib.load(SAVED / f"{name}.joblib")
    except Exception:
        log.exception("model %s can't be loaded, using its fallback", name)
        return None


def status() -> dict[str, bool]:
    return {n: _load(n) is not None for n in ("payout", "fraud", "premium")}


@lru_cache
def card() -> dict:
    return json.loads((SAVED / "model_card.json").read_text())


def _predict(name, row, method="predict"):
    model = _load(name)
    if model is None:
        return None
    try:
        return getattr(model, method)(row.reshape(1, -1))
    except Exception:
        log.exception("model %s failed, using its fallback", name)
        return None


def payout_multiplier(**facts) -> tuple[float, str]:
    out = _predict("payout", features.payout_row(**facts))
    return (1.0, "fallback") if out is None else (round(float(np.clip(out[0], 1, 5)), 3), "model")


def premium_discount(**facts) -> float:
    if facts["gig_score"] < 70:  # no discount without a good record
        return 0.0
    out = _predict("premium", features.premium_row(**facts))
    return 0.0 if out is None else float(np.clip(out[0], 0, 0.30))


def fraud_score(row: np.ndarray) -> float | None:
    out = _predict("fraud", row, "score")
    return None if out is None else round(float(out[0]), 4)
