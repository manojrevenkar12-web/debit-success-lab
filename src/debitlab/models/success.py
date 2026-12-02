"""The two payment-success models: failure before the collection, success of a retry on a given day."""

from __future__ import annotations

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score


def fit(x: np.ndarray, y: np.ndarray, seed: int) -> HistGradientBoostingClassifier:
    m = HistGradientBoostingClassifier(
        max_iter=250, learning_rate=0.06, max_leaf_nodes=31, l2_regularization=1.0, random_state=seed, categorical_features=None
    )
    m.fit(x, y)
    return m


def auc(y: np.ndarray, p: np.ndarray) -> float:
    return float(roc_auc_score(y, p)) if 0 < y.sum() < len(y) else float("nan")


def calibration_error(y: np.ndarray, p: np.ndarray, bins: int = 10) -> float:
    """Expected calibration error over equal-count bins."""
    order = np.argsort(p)
    err = 0.0
    for chunk in np.array_split(order, bins):
        if len(chunk):
            err += len(chunk) / len(p) * abs(p[chunk].mean() - y[chunk].mean())
    return float(err)


def psi(a: np.ndarray, b: np.ndarray, bins: int = 10) -> float:
    """Population stability index of b against a."""
    qs = np.unique(np.quantile(a, np.linspace(0, 1, bins + 1)))
    if len(qs) < 3:
        return 0.0
    pa = np.histogram(np.clip(a, qs[0], qs[-1]), qs)[0] / len(a) + 1e-4
    pb = np.histogram(np.clip(b, qs[0], qs[-1]), qs)[0] / len(b) + 1e-4
    return float(np.sum((pb - pa) * np.log(pb / pa)))
