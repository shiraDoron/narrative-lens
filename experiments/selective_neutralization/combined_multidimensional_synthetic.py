"""Controlled multidimensional prototype study; no real corpus or research Test is read."""

from __future__ import annotations

import argparse
import json
import math
import platform
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import sklearn
from numpy.typing import NDArray
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, log_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from neutralization.noise_detection.contextual_noise import COMPONENTS, contextual_noise, signal_noise_weights

EXPERIMENT_ID = "EXP-COMBINED-SYNTH-001"
SEEDS = (7, 19, 31, 43, 59)
SIZES = (24, 96)
SCENARIOS = ("balanced", "confounded")
ERROR_RATES = (0.0, 0.2)
ARMS = ("original", "weights", "random_mask", "projection", "quantization", "combined", "oracle")
CANDIDATE, SIGNAL, CARRIER, UNKNOWN = range(4)
TRUE_ROLES = np.array([SIGNAL] * 4 + [CARRIER] * 2 + [SIGNAL] * 4
                      + [CANDIDATE] * 16 + [UNKNOWN] * 4 + [SIGNAL] * 2)


@dataclass(frozen=True)
class Sample:
    """Fictional documents; author ids 0-11 are known and 12-15 are held out."""

    x: NDArray[np.float64]
    y: NDArray[np.int64]
    carrier: NDArray[np.int64]
    author: NDArray[np.int64]
    topic: NDArray[np.int64]


def author_population(rng: np.random.Generator, scenario: str) -> tuple[NDArray, NDArray]:
    """Draw author styles and set exact balanced or author-confounded narrative probabilities."""
    if scenario not in SCENARIOS:
        raise ValueError(f"Unknown scenario: {scenario}")
    styles = rng.normal(size=(16, 4))
    rates = np.full(16, 0.5)
    if scenario == "confounded":
        rates[:12] = rng.permutation(np.array([0.1] * 6 + [0.9] * 6))
        rates[12:] = rng.permutation(np.array([0.1] * 2 + [0.9] * 2))
    return styles, rates


def generate_sample(
    rng: np.random.Generator, styles: NDArray, rates: NDArray, authors: NDArray, per_author: int
) -> Sample:
    """Generate continuous correlated features with mixed and nonlinear semantic components."""
    author = np.repeat(authors, per_author).astype(np.int64)
    n = len(author)
    y = (rng.random(n) < rates[author]).astype(np.int64)
    carrier = rng.integers(0, 2, n, dtype=np.int64)
    topic = rng.integers(0, 4, n, dtype=np.int64)
    sign_y = (2 * y - 1)[:, None]
    sign_c = (2 * carrier - 1)[:, None]
    shared = rng.normal(size=(n, 1))
    author_style = styles[author]
    signal = 0.5 * sign_y + 0.3 * shared + 0.8 * rng.normal(size=(n, 4))
    carriers = 0.5 * sign_c + 0.2 * shared + 0.8 * rng.normal(size=(n, 2))
    mixed = 0.4 * sign_y + 0.7 * author_style + 0.35 * sign_y * sign_c + 0.8 * rng.normal(size=(n, 4))
    style = author_style[:, np.arange(16) % 4] + 0.3 * shared + 0.5 * rng.normal(size=(n, 16))
    topics = np.eye(4)[topic] + 0.2 * rng.normal(size=(n, 4))
    nonlinear = 0.7 * sign_y * sign_c + 0.5 * author_style[:, :2] + 0.8 * rng.normal(size=(n, 2))
    return Sample(np.concatenate((signal, carriers, mixed, style, topics, nonlinear), axis=1),
                  y, carrier, author, topic)


def annotated_roles(rng: np.random.Generator, error_rate: float) -> NDArray[np.int64]:
    """Produce partial feature-role annotations without treating missing roles as candidates."""
    if error_rate not in ERROR_RATES:
        raise ValueError(f"Unsupported annotation error rate: {error_rate}")
    roles = TRUE_ROLES.copy()
    for role in (CANDIDATE, SIGNAL, CARRIER):
        indices = np.flatnonzero(TRUE_ROLES == role)
        count = max(1, round(0.25 * len(indices)))
        roles[rng.choice(indices, count, replace=False)] = UNKNOWN
    known = np.flatnonzero(roles != UNKNOWN)
    incorrect = known[rng.random(len(known)) < error_rate]
    roles[incorrect] = np.where(roles[incorrect] == CANDIDATE, SIGNAL, CANDIDATE)
    return roles


def author_noise_scores(train: Sample) -> NDArray[np.float64]:
    """Score between-author residual variation after fit-only linear adjustment for narrative and topic."""
    design = np.column_stack((np.ones(len(train.y)), train.y, np.eye(4)[train.topic, 1:]))
    coefficients, _, _, _ = np.linalg.lstsq(design, train.x, rcond=None)
    residual = train.x - design @ coefficients
    mean = residual.mean(axis=0)
    total = np.sum((residual - mean) ** 2, axis=0)
    if np.any(total <= 1e-12):
        raise ValueError("Noise score is undefined for a constant residual feature")
    between = np.zeros(train.x.shape[1])
    for author in np.unique(train.author):
        group = residual[train.author == author]
        between += len(group) * (group.mean(axis=0) - mean) ** 2
    return np.clip(between / total, 0.0, 1.0)


def protected_weights(scores: NDArray, roles: NDArray) -> NDArray[np.float64]:
    """Reuse the existing score gate and weight implementation; beta is intentionally zero."""
    importance = (roles != CANDIDATE).astype(float)[None, :]
    components = {component: scores for component in COMPONENTS}
    gated = contextual_noise(components, np.ones(len(scores)), importance,
                             {component: 1.0 for component in COMPONENTS})
    signal = np.where(roles == UNKNOWN, np.nan, (roles == SIGNAL).astype(float))[None, :]
    carrier = np.where(roles == UNKNOWN, np.nan, (roles == CARRIER).astype(float))[None, :]
    return signal_noise_weights(gated, signal, 0.5, 0.0, carrier)[0]


def transform_arm(
    arm: str,
    samples: dict[str, Sample],
    scores: NDArray,
    roles: NDArray,
    seed: int,
) -> tuple[dict[str, NDArray[np.float64]], int]:
    """Fit one fixed-strength intervention using training rows, then transform all partitions."""
    if arm not in ARMS:
        raise ValueError(f"Unknown arm: {arm}")
    candidates = np.flatnonzero(roles == CANDIDATE)
    if len(candidates) == 0:
        raise ValueError("No explicitly annotated candidate features; intervention unavailable")
    order = candidates[np.lexsort((candidates, -scores[candidates]))]
    k = min(2, (len(order) - 1) // 2)
    budget = 2 * k + 1
    arrays = {name: sample.x.copy() for name, sample in samples.items()}
    if arm == "original":
        return arrays, budget
    if arm in ("weights", "combined", "oracle"):
        weights = protected_weights(scores, roles)
        arrays = {name: values * weights for name, values in arrays.items()}
    if arm in ("combined", "oracle"):
        mask, quant, projection = order[:k], order[k:2 * k], order[2 * k:]
    elif arm == "random_mask":
        mask = np.random.default_rng(seed + 8100).choice(candidates, budget, replace=False)
        quant = projection = np.array([], dtype=int)
    elif arm == "quantization":
        quant = order[:budget]
        mask = projection = np.array([], dtype=int)
    else:
        mask = quant = projection = np.array([], dtype=int)

    if len(mask):
        for values in arrays.values():
            values[:, mask] = 0.0
    if len(quant):
        lower, middle, upper = np.quantile(arrays["train"][:, quant], (0.25, 0.5, 0.75), axis=0)
        for values in arrays.values():
            values[:, quant] = np.where(values[:, quant] < middle, lower, upper)
    if len(projection):
        center = arrays["train"][:, projection].mean(axis=0)
        _, _, directions = np.linalg.svd(arrays["train"][:, projection] - center, full_matrices=False)
        direction = directions[0]
        for values in arrays.values():
            centered = values[:, projection] - center
            values[:, projection] -= np.outer(centered @ direction, direction)
    if arm == "projection":
        center = arrays["train"].mean(axis=0)
        _, _, directions = np.linalg.svd(arrays["train"] - center, full_matrices=False)
        retained = directions[:arrays["train"].shape[1] - budget]
        arrays = {name: center + (values - center) @ retained.T @ retained for name, values in arrays.items()}

    if arm in ("combined", "oracle"):
        protected = roles != CANDIDATE
        for name, values in arrays.items():
            if not np.array_equal(values[:, protected], samples[name].x[:, protected]):
                raise RuntimeError(f"Protected or unknown coordinates changed in {arm}: {name}")
    return arrays, budget


def condition_features(sample: Sample) -> NDArray[np.float64]:
    """Ground-truth synthetic evidence and topic, used only for conditional author probes."""
    return np.column_stack((sample.y, sample.carrier, np.eye(4)[sample.topic]))


def make_model(kind: str, seed: int):
    """Create fixed-capacity classifiers without tuning on held-out documents."""
    if kind == "linear":
        return make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=500))
    if kind == "forest":
        return RandomForestClassifier(n_estimators=40, min_samples_leaf=4, max_features="sqrt",
                                      random_state=seed, n_jobs=1)
    raise ValueError(f"Unknown model: {kind}")


def author_metrics(
    fit: Sample, evaluation: Sample, train_features: NDArray, evaluation_features: NDArray, kind: str, seed: int
) -> tuple[float, float]:
    """Predict known authors from distinct synthetic probe documents and return log-loss in bits."""
    model = make_model(kind, seed)
    model.fit(train_features, fit.author)
    probabilities = model.predict_proba(evaluation_features)
    if not np.array_equal(model.classes_, np.arange(12)):
        raise ValueError("Every known synthetic author must occur in probe fitting")
    probabilities = 0.99 * probabilities + 0.01 / 12
    loss = log_loss(evaluation.author, probabilities, labels=np.arange(12)) / math.log(2)
    return float(loss), float(accuracy_score(evaluation.author, model.predict(evaluation_features)))


def binary_metrics(train: Sample, held: Sample, x_train: NDArray, x_held: NDArray) -> dict[str, float]:
    """Evaluate synthetic narrative and carrier recovery on completely held-out authors."""
    narrative = make_model("linear", 0)
    narrative.fit(x_train, train.y)
    prediction = narrative.predict(x_held)
    probability = narrative.predict_proba(x_held)[:, 1]
    carrier = make_model("linear", 0)
    carrier.fit(x_train, train.carrier)
    return {
        "narrative_auc": float(roc_auc_score(held.y, probability)),
        "narrative_macro_f1": float(f1_score(held.y, prediction, average="macro")),
        "carrier_accuracy": float(accuracy_score(held.carrier, carrier.predict(x_held))),
    }


def intervention_metrics(original: NDArray, changed: NDArray) -> dict[str, float]:
    """Report actual changes, including damage to synthetic ground-truth protected roles."""
    difference = changed - original
    affected = np.abs(difference) > 1e-10
    protected = (TRUE_ROLES == SIGNAL) | (TRUE_ROLES == CARRIER)
    return {
        "changed_fraction": float(affected.mean()),
        "changed_rows_fraction": float(affected.any(axis=1).mean()),
        "true_protected_changed_fraction": float(affected[:, protected].mean()),
        "true_carrier_changed_fraction": float(affected[:, TRUE_ROLES == CARRIER].mean()),
        "relative_l2": float(np.linalg.norm(difference) / np.linalg.norm(original)),
    }


def run_case(scenario: str, per_author: int, error_rate: float, seed: int) -> dict:
    """Run all arms on shared samples and independent known-author probe partitions."""
    rng = np.random.default_rng(seed)
    styles, rates = author_population(rng, scenario)
    known = np.arange(12)
    held_authors = np.arange(12, 16)
    samples = {
        "train": generate_sample(rng, styles, rates, known, per_author),
        "held": generate_sample(rng, styles, rates, held_authors, 60),
        "probe_fit": generate_sample(rng, styles, rates, known, 30),
        "probe_eval": generate_sample(rng, styles, rates, known, 30),
    }
    roles = annotated_roles(np.random.default_rng(seed + 3000), error_rate)
    scores = author_noise_scores(samples["train"])
    conditions = {name: condition_features(samples[name]) for name in ("probe_fit", "probe_eval")}
    baselines = {
        kind: author_metrics(samples["probe_fit"], samples["probe_eval"],
                             conditions["probe_fit"], conditions["probe_eval"], kind, seed)
        for kind in ("linear", "forest")
    }
    arms = {}
    for arm in ARMS:
        arm_roles = TRUE_ROLES if arm == "oracle" else roles
        arm_scores = (TRUE_ROLES == CANDIDATE).astype(float) if arm == "oracle" else scores
        arrays, budget = transform_arm(arm, samples, arm_scores, arm_roles, seed)
        metrics = binary_metrics(samples["train"], samples["held"], arrays["train"], arrays["held"])
        metrics.update(intervention_metrics(samples["held"].x, arrays["held"]))
        metrics["nominal_budget"] = budget
        for kind in ("linear", "forest"):
            loss, accuracy = author_metrics(
                samples["probe_fit"], samples["probe_eval"],
                np.column_stack((arrays["probe_fit"], conditions["probe_fit"])),
                np.column_stack((arrays["probe_eval"], conditions["probe_eval"])), kind, seed,
            )
            metrics[f"{kind}_author_accuracy"] = accuracy
            metrics[f"{kind}_baseline_logloss_bits"] = baselines[kind][0]
            metrics[f"{kind}_augmented_logloss_bits"] = loss
            metrics[f"{kind}_conditional_gap_bits"] = baselines[kind][0] - loss
        arms[arm] = metrics
    true_protected = (TRUE_ROLES == SIGNAL) | (TRUE_ROLES == CARRIER)
    return {
        "scenario": scenario,
        "per_author": per_author,
        "annotation_error_rate": error_rate,
        "seed": seed,
        "candidate_count": int(np.sum(roles == CANDIDATE)),
        "incorrectly_unprotected_count": int(np.sum(true_protected & (roles == CANDIDATE))),
        "unknown_count": int(np.sum(roles == UNKNOWN)),
        "mean_noise_style": float(scores[TRUE_ROLES == CANDIDATE].mean()),
        "mean_noise_true_protected": float(scores[true_protected].mean()),
        "arms": arms,
    }


def summarize(cases: list[dict]) -> list[dict]:
    """Aggregate paired replicate metrics without treating seeds as independent authors."""
    metrics = (
        "narrative_auc", "narrative_macro_f1", "carrier_accuracy", "changed_fraction",
        "true_protected_changed_fraction", "true_carrier_changed_fraction", "relative_l2",
        "linear_author_accuracy", "forest_author_accuracy",
        "linear_conditional_gap_bits", "forest_conditional_gap_bits",
    )
    groups = []
    for scenario in SCENARIOS:
        for n in SIZES:
            for error in ERROR_RATES:
                subset = [case for case in cases if case["scenario"] == scenario
                          and case["per_author"] == n and case["annotation_error_rate"] == error]
                group: dict = {"scenario": scenario, "per_author": n, "annotation_error_rate": error, "arms": {}}
                for arm in ARMS:
                    summary = {}
                    for metric in metrics:
                        values = np.array([case["arms"][arm][metric] for case in subset])
                        paired = np.array([case["arms"][arm][metric] - case["arms"]["original"][metric]
                                           for case in subset])
                        summary[metric] = {
                            "mean": float(values.mean()),
                            "delta_original_mean": float(paired.mean()),
                            "delta_original_min": float(paired.min()),
                            "delta_original_max": float(paired.max()),
                        }
                    group["arms"][arm] = summary
                groups.append(group)
    return groups


def evaluate_gates(cases: list[dict]) -> dict[str, bool]:
    """Apply the thresholds fixed before the synthetic run."""
    gates: dict[str, bool] = {}
    for scenario in SCENARIOS:
        for n in SIZES:
            prefix = f"{scenario}_{n}"
            clean = [c for c in cases if c["scenario"] == scenario and c["per_author"] == n
                     and c["annotation_error_rate"] == 0.0]
            noisy = [c for c in cases if c["scenario"] == scenario and c["per_author"] == n
                     and c["annotation_error_rate"] == 0.2]
            gates[f"{prefix}_clean_protection"] = all(
                c["arms"]["combined"]["true_protected_changed_fraction"] == 0.0 for c in clean
            )
            for kind in ("linear", "forest"):
                key = f"{kind}_conditional_gap_bits"
                versus_original = np.array([c["arms"]["combined"][key] - c["arms"]["original"][key] for c in clean])
                versus_random = np.array([c["arms"]["combined"][key] - c["arms"]["random_mask"][key] for c in clean])
                gates[f"{prefix}_{kind}_author_proxy"] = bool(
                    versus_original.mean() <= -0.10 and versus_random.mean() <= -0.05
                    and np.sum(versus_original < 0) >= 4
                )
            for metric in ("narrative_auc", "carrier_accuracy"):
                differences = np.array([c["arms"]["combined"][metric] - c["arms"]["original"][metric] for c in clean])
                gates[f"{prefix}_{metric}_preservation"] = bool(
                    differences.mean() >= -0.02 and np.sum(differences >= -0.05) >= 4
                )
            noisy_damage = np.mean([c["arms"]["combined"]["true_protected_changed_fraction"] for c in noisy])
            noisy_carrier = np.mean([c["arms"]["combined"]["carrier_accuracy"]
                                     - c["arms"]["original"]["carrier_accuracy"] for c in noisy])
            gates[f"{prefix}_noisy_label_protection"] = bool(noisy_damage <= 0.01 and noisy_carrier >= -0.02)
    return gates


def run() -> dict:
    cases = [run_case(scenario, n, error, seed)
             for scenario in SCENARIOS for n in SIZES for error in ERROR_RATES for seed in SEEDS]
    gates = evaluate_gates(cases)
    return {
        "experiment_id": EXPERIMENT_ID,
        "versions": {"python": platform.python_version(), "numpy": np.__version__, "sklearn": sklearn.__version__},
        "exact_train_author_narrative_information_bits": {
            "balanced": 0.0,
            "confounded": 1 + 0.1 * math.log2(0.1) + 0.9 * math.log2(0.9),
        },
        "conditional_representation_information": "unknown; conditional log-loss differences are model-dependent proxies",
        "cases": cases,
        "summary": summarize(cases),
        "prespecified_gates": gates,
        "all_gates_pass": all(gates.values()),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="New aggregate JSON path; never overwritten")
    args = parser.parse_args()
    result = run()
    with args.out.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(f"Wrote {EXPERIMENT_ID} aggregate to {args.out}; all gates pass: {result['all_gates_pass']}")


if __name__ == "__main__":
    main()
