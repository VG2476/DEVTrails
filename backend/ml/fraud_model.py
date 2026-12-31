"""Stage two scores how unusual a claim is; stage three uses that plus the facts."""
import numpy as np


class FraudModel:
    def __init__(self, anomaly, classifier):
        self.anomaly, self.classifier = anomaly, classifier

    def widen(self, x: np.ndarray) -> np.ndarray:
        return np.column_stack([x, -self.anomaly.score_samples(x)])

    def score(self, x: np.ndarray) -> np.ndarray:
        return self.classifier.predict_proba(self.widen(x))[:, 1]
