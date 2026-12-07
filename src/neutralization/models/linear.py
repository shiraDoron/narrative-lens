"""Shared logistic-regression helpers.

The configuration mirrors the frozen Uniform Style model and V2 feature noise:
balanced class weights, liblinear solver, C=1 by default.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from sklearn.linear_model import LogisticRegression

RIGHT = "Right-wing"


def labels_to_binary(labels: Sequence[str]) -> np.ndarray:
    """Map labels to 1 for Right-wing and 0 otherwise."""
    return np.array([1 if label == RIGHT else 0 for label in labels], dtype=int)


def fit_lr(X: np.ndarray, y: np.ndarray, C: float = 1.0, seed: int = 7) -> LogisticRegression | None:
    """Fit a logistic regression, or return None when only one class is present."""
    if len(np.unique(y)) < 2:
        return None
    return LogisticRegression(
        C=C, max_iter=2000, class_weight="balanced", solver="liblinear", random_state=seed
    ).fit(X, y)


def p_right(model: LogisticRegression | None, X: np.ndarray, prior: float) -> np.ndarray:
    """Probability of Right-wing; falls back to the training prior when no model was fitted."""
    if model is None:
        return np.full(X.shape[0], prior)
    return model.predict_proba(X)[:, 1]
