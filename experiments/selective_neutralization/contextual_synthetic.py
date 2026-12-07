"""Synthetic, grouped ablation of contextual noise scoring; no research corpus is loaded."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from numpy.typing import NDArray
from scipy.optimize import minimize
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.model_selection import GroupKFold

from neutralization.noise_detection.contextual_noise import COMPONENTS, contextual_noise

EXPERIMENT_ID = "EXP-CTX-SYNTH-001"
SEED = 20261208
ABLATIONS = {
    "full": None,
    "no_author": "author_cond",
    "no_rewrite": "pair",
    "no_instability": "unstable",
    "no_error": "error",
    "no_structure": "structure",
    "no_narrative_protection": None,
}


def fixtures() -> tuple[NDArray, NDArray, NDArray, NDArray]:
    """Create fictional feature-context examples with known, deliberately simplified labels."""
    rng = np.random.default_rng(SEED)
    prototypes = (
        ([0.90, 0.90, 0.80, 0.80, 0.80], 0.0, 1),
        ([0.95, 0.15, 0.10, 0.10, 0.85], 0.0, 0),
        ([0.95, 0.90, 0.90, 0.90, 0.90], 1.0, 0),
        ([0.15, 0.20, 0.15, 0.15, 0.20], 0.0, 0),
    )
    components, importance, labels, groups = [], [], [], []
    for author in range(8):
        for prototype, protected, label in prototypes:
            for _ in range(3):
                components.append(np.clip(np.asarray(prototype) + rng.normal(0, 0.10, 5), 0, 1))
                importance.append(protected)
                labels.append(label)
                groups.append(author)
    return np.asarray(components), np.asarray(importance), np.asarray(labels), np.asarray(groups)


def fit_coefficients(x: NDArray, y: NDArray) -> NDArray:
    """Fit a nonnegative linear score with total strength at most one."""
    def objective(beta: NDArray) -> float:
        return float(np.mean((x @ beta - y) ** 2))

    def gradient(beta: NDArray) -> NDArray:
        return 2 * x.T @ (x @ beta - y) / len(y)

    result = minimize(
        objective,
        np.zeros(x.shape[1]),
        jac=gradient,
        method="SLSQP",
        bounds=[(0.0, 1.0)] * x.shape[1],
        constraints={"type": "ineq", "fun": lambda b: 1.0 - b.sum(), "jac": lambda b: -np.ones_like(b)},
        options={"ftol": 1e-10, "maxiter": 500},
    )
    if not result.success or not np.isfinite(result.x).all() or result.x.min() < -1e-8 or result.x.sum() > 1 + 1e-8:
        raise RuntimeError(f"Synthetic coefficient fitting failed: {result.message}")
    coefficients = np.maximum(result.x, 0.0)
    return coefficients / max(1.0, float(coefficients.sum()))


def fitted_scores(
    x: NDArray, importance: NDArray, y: NDArray, groups: NDArray,
    fit: NDArray, held: NDArray, excluded: str | None, protect: bool,
) -> NDArray:
    """Fit inside the outer authors, calibrating strength only with inner held-author scores."""
    columns = [i for i, name in enumerate(COMPONENTS) if name != excluded]
    gate = 1.0 - importance if protect else np.ones_like(importance)
    design = x[:, columns] * gate[:, None]
    inner_scores = np.zeros(len(fit))
    inner = GroupKFold(n_splits=len(np.unique(groups[fit])))
    for train_pos, held_pos in inner.split(design[fit], y[fit], groups[fit]):
        coefficients = fit_coefficients(design[fit[train_pos]], y[fit[train_pos]])
        inner_scores[held_pos] = design[fit[held_pos]] @ coefficients
    denominator = float(inner_scores @ inner_scores)
    calibration = min(1.0, float(inner_scores @ y[fit]) / denominator) if denominator else 0.0
    beta = fit_coefficients(design[fit], y[fit]) * calibration
    total = float(beta.sum())
    if total == 0:
        return np.zeros(len(held))
    weights = {name: 0.0 for name in COMPONENTS}
    for column, value in zip(columns, beta, strict=True):
        weights[COMPONENTS[column]] = float(value)
    components = {name: x[held, i] for i, name in enumerate(COMPONENTS)}
    held_importance = importance[held] if protect else np.zeros(len(held))
    score = contextual_noise(components, np.ones(len(held)), held_importance[None, :], weights)[0]
    return total * score


def evaluate() -> dict:
    """Evaluate held-author noise scores and matched random controls on synthetic fixtures."""
    x, importance, labels, groups = fixtures()
    predictions = {name: np.zeros(len(labels)) for name in ABLATIONS}
    predictions["random_matched"] = np.zeros(len(labels))
    predictions["unchanged"] = np.zeros(len(labels))
    predictions["posthoc_unknown_importance"] = np.zeros(len(labels))
    predictions["posthoc_false_absence"] = np.zeros(len(labels))
    rng = np.random.default_rng(SEED)
    for fit, held in GroupKFold(n_splits=4).split(x, labels, groups):
        for name, excluded in ABLATIONS.items():
            predictions[name][held] = fitted_scores(
                x, importance, labels, groups, fit, held, excluded, name != "no_narrative_protection"
            )
        for author in np.unique(groups[held]):
            eligible = held[(groups[held] == author) & (importance[held] == 0)]
            predictions["random_matched"][eligible] = rng.permutation(predictions["full"][eligible])
        for name, value in (("posthoc_unknown_importance", np.nan), ("posthoc_false_absence", 0.0)):
            altered = importance.copy()
            altered[held[importance[held] == 1]] = value
            predictions[name][held] = fitted_scores(x, altered, labels, groups, fit, held, None, True)

    metrics = {}
    for name, score in predictions.items():
        metrics[name] = {
            "noise_label_auc": float(roc_auc_score(labels, score)),
            "noise_label_brier": float(brier_score_loss(labels, score)),
            "mean_attenuation": float(score.mean()),
            "protected_mean_attenuation": float(score[importance == 1].mean()),
        }
    return {
        "experiment_id": EXPERIMENT_ID,
        "data": "96 synthetic feature-context observations, 8 fictional author groups; no real text",
        "seed": SEED,
        "protocol": "4 held-author outer folds; leave-one-author-out inner strength calibration",
        "target": "injected synthetic noise labels, not narrative classification",
        "control": "within-author permutation of full scores among unprotected examples",
        "posthoc_stress": (
            "The same fit and calibration are retained while protected held examples are "
            "marked unknown or incorrectly unprotected; no parameters are retuned."
        ),
        "limitations": [
            "Components and evidence labels are simulated, not estimated from actual authors or texts.",
            "Injected protected spans are an oracle, not verified evidence extraction.",
            "These results do not measure text preservation, real author identification or downstream classification.",
        ],
        "metrics": metrics,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="New aggregate JSON path; never overwritten")
    args = parser.parse_args()
    result = evaluate()
    with args.out.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    print(f"Wrote synthetic aggregate: {args.out}")


if __name__ == "__main__":
    main()
