"""Classification metrics and paired comparison counts for the neutralisation experiments."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    brier_score_loss,
    f1_score,
    matthews_corrcoef,
    roc_auc_score,
)

THRESHOLD = 0.5


def classification_metrics(y: np.ndarray, proba: np.ndarray) -> dict[str, float]:
    """Macro-F1, ROC-AUC, accuracy, MCC, balanced accuracy, Brier score and mean predicted probability.

    ROC-AUC is NaN when only one class is present in y.
    """
    y = np.asarray(y, dtype=int)
    proba = np.asarray(proba, dtype=float)
    pred = (proba >= THRESHOLD).astype(int)
    auc = roc_auc_score(y, proba) if len(np.unique(y)) == 2 else float("nan")
    return {
        "n": int(len(y)),
        "macro_f1": float(f1_score(y, pred, average="macro", zero_division=0)),
        "roc_auc": float(auc),
        "accuracy": float(accuracy_score(y, pred)),
        "mcc": float(matthews_corrcoef(y, pred)) if len(np.unique(pred)) > 1 else 0.0,
        "balanced_accuracy": float(balanced_accuracy_score(y, pred)),
        "brier": float(brier_score_loss(y, proba)),
        "mean_p_right": float(proba.mean()),
        "label_prevalence_right": float(y.mean()),
    }


def correctness(y: np.ndarray, proba: np.ndarray) -> np.ndarray:
    """Boolean array: True where the thresholded prediction matches the label."""
    return (proba >= THRESHOLD).astype(int) == np.asarray(y, dtype=int)


def fixed_broken(y: np.ndarray, proba: np.ndarray, reference: np.ndarray) -> dict[str, int]:
    """Count rows the method fixes or breaks relative to a reference prediction."""
    method_ok = correctness(y, proba)
    reference_ok = correctness(y, reference)
    return {
        "fixed": int(np.sum(method_ok & ~reference_ok)),
        "broken": int(np.sum(~method_ok & reference_ok)),
    }


def per_author_accuracy(y: np.ndarray, proba: np.ndarray, authors: Sequence[str]) -> dict[str, dict[str, Any]]:
    """Accuracy and row count for each author."""
    ok = correctness(y, proba)
    result: dict[str, dict[str, Any]] = {}
    authors_arr = np.asarray(authors)
    for author in sorted(set(authors_arr.tolist())):
        mask = authors_arr == author
        result[author] = {"n": int(mask.sum()), "accuracy": float(ok[mask].mean())}
    return result
