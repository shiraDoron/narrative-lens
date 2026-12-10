"""Study score reliability under a distinct synthetic generator; no real corpus or Test."""

from __future__ import annotations

import argparse
import json
import math
import platform
from pathlib import Path

import numpy as np
import sklearn
from numpy.typing import NDArray
from sklearn.metrics import log_loss, roc_auc_score

from experiments.selective_neutralization.annotation_robustness_synthetic import (
    candidate_roles,
    fit_semantic_probes,
    semantic_changes,
    transform_selected,
)
from experiments.selective_neutralization.combined_multidimensional_synthetic import (
    CANDIDATE,
    CARRIER,
    SIGNAL,
    UNKNOWN,
    Sample,
    author_metrics,
    author_noise_scores,
    binary_metrics,
    condition_features,
    make_model,
)

EXPERIMENT_ID = "EXP-SCORE-SHIFT-SYNTH-001"
SEEDS = (7, 19, 31, 43, 59)
QUALITIES = ("high", "medium", "random", "reverse", "empirical")
STRENGTHS = {"high": 1.1, "medium": 0.4, "random": 0.0, "reverse": -0.8}
THRESHOLDS = (0.4, 0.6, 0.8, 1.01)
ARMS = ("original", "combined", "frozen", "learned", "random_frozen", "random_learned", "oracle")
ROLE_TRUTH = np.array([SIGNAL] * 8 + [CARRIER] * 4 + [SIGNAL] * 8 + [CANDIDATE] * 16 + [UNKNOWN] * 4)
PURE_SIGNAL = np.arange(40) < 8
CARRIER_MASK = ROLE_TRUTH == CARRIER
MIXED = (np.arange(40) >= 12) & (np.arange(40) < 20)
STYLE = ROLE_TRUTH == CANDIDATE
PROTECTED = (ROLE_TRUTH == SIGNAL) | CARRIER_MASK


def fictional_population(seed: int) -> tuple[NDArray, NDArray]:
    """Create train and shifted held-author style distributions and label propensities."""
    rng = np.random.default_rng(seed)
    styles = rng.normal(size=(16, 4))
    styles[12:] = 1.5 * styles[12:] + np.array([0.8, -0.6, 0.5, 0.0])
    rates = np.concatenate((rng.permutation([0.2] * 6 + [0.8] * 6),
                            rng.permutation([0.2] * 2 + [0.8] * 2)))
    return styles, rates


def fictional_sample(
    rng: np.random.Generator, styles: NDArray, rates: NDArray, authors: NDArray, per_author: int
) -> Sample:
    """Generate shifted, overlapping, correlated and nonlinear synthetic feature families."""
    author = np.repeat(authors, per_author).astype(np.int64)
    size = len(author)
    y = (rng.random(size) < rates[author]).astype(np.int64)
    carrier = rng.integers(0, 2, size, dtype=np.int64)
    random_topic = rng.integers(0, 4, size)
    topic = np.where(rng.random(size) < 0.6, author % 4, random_topic).astype(np.int64)
    sy, sc = (2 * y - 1)[:, None], (2 * carrier - 1)[:, None]
    a = styles[author]
    drift = (author >= 12)[:, None]
    label_effect = np.where(drift, -0.5, 0.65)
    repeated = a[:, np.arange(8) % 4]
    signal_effect = np.concatenate((np.broadcast_to(label_effect, (size, 4)),
                                    np.full((size, 4), 0.65)), axis=1)
    signal = signal_effect * sy + repeated * np.array([1.1] * 4 + [0.15] * 4) + rng.normal(size=(size, 8))
    carriers = 0.8 * sc + 0.85 * a + rng.normal(size=(size, 4))
    mixed = (0.45 * sy + 0.75 * repeated + 0.5 * sy * sc
             + 0.25 * sy * repeated ** 2 + rng.normal(size=(size, 8)))
    style = a[:, np.arange(16) % 4] * np.array([1.0] * 8 + [0.18] * 8) + rng.normal(size=(size, 16))
    topics = np.eye(4)[topic] + 0.25 * rng.normal(size=(size, 4))
    return Sample(np.concatenate((signal, carriers, mixed, style, topics), axis=1), y, carrier, author, topic)


def make_partitions(seed: int) -> dict[str, Sample]:
    """Outer training and distinct known/unknown-author evaluation documents."""
    styles, rates = fictional_population(seed)
    rng = np.random.default_rng(seed + 500)
    return {
        "train": fictional_sample(rng, styles, rates, np.arange(12), 96),
        "probe_fit": fictional_sample(rng, styles, rates, np.arange(12), 30),
        "probe_eval": fictional_sample(rng, styles, rates, np.arange(12), 30),
        "held": fictional_sample(rng, styles, rates, np.arange(12, 16), 60),
    }


def sample_subset(sample: Sample, mask: NDArray[np.bool_]) -> Sample:
    """Keep the same rows in every synthetic sample field."""
    return Sample(sample.x[mask], sample.y[mask], sample.carrier[mask], sample.author[mask], sample.topic[mask])


def inner_partitions(train: Sample) -> dict[str, Sample]:
    """Divide outer training authors and documents into separate fit and evaluation sets."""
    if len(train.author) != 12 * 96 or not np.array_equal(train.author, np.repeat(np.arange(12), 96)):
        raise ValueError("Expected 96 ordered training documents from each of 12 authors")
    within_author = np.tile(np.arange(96), 12)
    inner_known = train.author < 8
    return {
        "train": sample_subset(train, inner_known & (within_author < 48)),
        "probe_fit": sample_subset(train, inner_known & (within_author >= 48) & (within_author < 72)),
        "probe_eval": sample_subset(train, inner_known & (within_author >= 72)),
        "validation": sample_subset(train, ~inner_known),
    }


def noise_scores(quality: str, seed: int, train: Sample) -> NDArray[np.float64]:
    """Return a controlled synthetic score, or the previous empirical train-only score."""
    if quality == "empirical":
        return author_noise_scores(train)
    if quality not in STRENGTHS:
        raise ValueError(f"Unknown noise score condition: {quality}")
    generator = np.random.default_rng(seed + 30000)
    latent = STRENGTHS[quality] * (2 * STYLE.astype(float) - 1) + 0.9 * generator.normal(size=len(ROLE_TRUTH))
    return 1.0 / (1.0 + np.exp(-latent))


def simulated_roles(seed: int, scores: NDArray) -> NDArray[np.int64]:
    """Produce partial noisy labels whose error rates depend on the score."""
    if scores.shape != ROLE_TRUTH.shape or np.any((scores < 0) | (scores > 1)):
        raise ValueError("Noise scores must be a probability-range value for every feature")
    roles = ROLE_TRUTH.copy()
    rng = np.random.default_rng(seed + 41000)
    for mask in (PURE_SIGNAL, CARRIER_MASK, MIXED, STYLE):
        indices = np.flatnonzero(mask)
        roles[rng.choice(indices, max(1, round(0.2 * len(indices))), replace=False)] = UNKNOWN
    draws = rng.random(len(roles))
    false_candidates = PROTECTED & (roles != UNKNOWN) & (draws < 0.08 + 0.6 * scores)
    false_protected = STYLE & (roles != UNKNOWN) & (draws < 0.08 + 0.3 * (1 - scores))
    roles[false_candidates] = CANDIDATE
    roles[false_protected] = SIGNAL
    return roles


def threshold_roles(roles: NDArray, scores: NDArray, threshold: float) -> NDArray[np.int64]:
    """Only explicitly annotated candidates above the score threshold can change."""
    return candidate_roles((roles == CANDIDATE) & (scores >= threshold))


def random_matched_roles(roles: NDArray, count: int, seed: int) -> NDArray[np.int64]:
    """Select the same number of candidates at random without exposing protected labels."""
    candidates = np.flatnonzero(roles == CANDIDATE)
    if not 0 <= count <= len(candidates):
        raise ValueError("Matched control count is outside the candidate population")
    selected = np.random.default_rng(seed + 8100).choice(candidates, count, replace=False)
    mask = np.zeros(len(roles), dtype=bool)
    mask[selected] = True
    return candidate_roles(mask)


def generic_author_loss(
    fit: Sample, evaluation: Sample, fit_features: NDArray, evaluation_features: NDArray, seed: int
) -> float:
    """Inner known-author loss in bits with the same probability smoothing as the prior study."""
    model = make_model("linear", seed)
    model.fit(fit_features, fit.author)
    labels = np.unique(fit.author)
    if not np.array_equal(labels, model.classes_) or not np.all(np.isin(evaluation.author, labels)):
        raise ValueError("Inner author probe requires matching author classes")
    probabilities = 0.99 * model.predict_proba(evaluation_features) + 0.01 / len(labels)
    return float(log_loss(evaluation.author, probabilities, labels=labels) / math.log(2))


def choose_threshold(evaluations: dict[float, dict]) -> float:
    """Choose the lowest inner author gap subject to both frozen-probe shift limits."""
    if set(evaluations) != set(THRESHOLDS):
        raise ValueError("Every prespecified threshold must be evaluated")
    eligible = [
        threshold for threshold, result in evaluations.items()
        if result["narrative_probability_shift"] <= 0.05 and result["carrier_probability_shift"] <= 0.05
    ]
    if 1.01 not in eligible:
        raise RuntimeError("The no-intervention threshold must be eligible")
    return min(eligible, key=lambda threshold: (evaluations[threshold]["author_gap_bits"], -threshold))


def select_inner_threshold(inner: dict[str, Sample], scores: NDArray, roles: NDArray, seed: int) -> tuple[float, dict]:
    """Select a threshold using only outer-training authors and training documents."""
    conditions = {name: condition_features(inner[name]) for name in ("probe_fit", "probe_eval")}
    baseline = generic_author_loss(inner["probe_fit"], inner["probe_eval"],
                                   conditions["probe_fit"], conditions["probe_eval"], seed)
    semantic_probes = fit_semantic_probes(inner["train"])
    evaluations = {}
    for threshold in THRESHOLDS:
        candidate = threshold_roles(roles, scores, threshold)
        arrays, _ = transform_selected(inner, scores, candidate, seed)
        augmented_loss = generic_author_loss(
            inner["probe_fit"], inner["probe_eval"],
            np.column_stack((arrays["probe_fit"], conditions["probe_fit"])),
            np.column_stack((arrays["probe_eval"], conditions["probe_eval"])), seed,
        )
        shifts = semantic_changes(semantic_probes, inner["validation"].x, arrays["validation"])
        evaluations[threshold] = {
            "author_gap_bits": baseline - augmented_loss,
            "narrative_probability_shift": shifts["narrative_probability_shift"],
            "carrier_probability_shift": shifts["carrier_probability_shift"],
            "candidate_count": int(np.sum(candidate == CANDIDATE)),
        }
    return choose_threshold(evaluations), evaluations


def author_baselines(samples: dict[str, Sample], seed: int) -> dict[str, float]:
    conditions = {name: condition_features(samples[name]) for name in ("probe_fit", "probe_eval")}
    return {
        kind: author_metrics(samples["probe_fit"], samples["probe_eval"],
                             conditions["probe_fit"], conditions["probe_eval"], kind, seed)[0]
        for kind in ("linear", "forest")
    }


def evaluate_arm(
    samples: dict[str, Sample], scores: NDArray, roles: NDArray, baselines: dict[str, float], seed: int
) -> dict:
    arrays, budget = transform_selected(samples, scores, roles, seed)
    affected = np.abs(arrays["held"] - samples["held"].x) > 1e-10
    if any(not np.array_equal(arrays[name][:, roles != CANDIDATE], sample.x[:, roles != CANDIDATE])
           for name, sample in samples.items()):
        raise RuntimeError("Annotated protected or unknown features changed")
    metrics = binary_metrics(samples["train"], samples["held"], arrays["train"], arrays["held"])
    for name, mask in (("protected", PROTECTED), ("signal", PURE_SIGNAL),
                       ("carrier", CARRIER_MASK), ("mixed", MIXED)):
        metrics[f"true_{name}_changed_fraction"] = float(affected[:, mask].mean())
    metrics["changed_fraction"] = float(affected.mean())
    metrics["changed_style_feature_count"] = int(affected[:, STYLE].any(axis=0).sum())
    metrics["relative_l2"] = float(np.linalg.norm(arrays["held"] - samples["held"].x)
                                   / np.linalg.norm(samples["held"].x))
    metrics["candidate_count"] = int(np.sum(roles == CANDIDATE))
    metrics["nominal_budget"] = budget
    for kind in ("linear", "forest"):
        fit_condition = condition_features(samples["probe_fit"])
        eval_condition = condition_features(samples["probe_eval"])
        loss, accuracy = author_metrics(
            samples["probe_fit"], samples["probe_eval"],
            np.column_stack((arrays["probe_fit"], fit_condition)),
            np.column_stack((arrays["probe_eval"], eval_condition)), kind, seed,
        )
        metrics[f"{kind}_author_accuracy"] = accuracy
        metrics[f"{kind}_conditional_gap_bits"] = baselines[kind] - loss
    return metrics


def run_case(quality: str, seed: int, samples: dict[str, Sample], baselines: dict[str, float]) -> dict:
    inner = inner_partitions(samples["train"])
    inner_scores = noise_scores(quality, seed, inner["train"])
    inner_roles = simulated_roles(seed, inner_scores)
    threshold, inner_evaluations = select_inner_threshold(inner, inner_scores, inner_roles, seed)
    scores = noise_scores(quality, seed, samples["train"])
    roles = simulated_roles(seed, scores)
    frozen = threshold_roles(roles, scores, 0.6)
    learned = threshold_roles(roles, scores, threshold)
    arm_roles = {
        "original": candidate_roles(np.zeros(len(ROLE_TRUTH), dtype=bool)),
        "combined": roles,
        "frozen": frozen,
        "learned": learned,
        "random_frozen": random_matched_roles(roles, int(np.sum(frozen == CANDIDATE)), seed),
        "random_learned": random_matched_roles(roles, int(np.sum(learned == CANDIDATE)), seed),
        "oracle": candidate_roles(STYLE),
    }
    arms = {}
    cache = {}
    for name in ARMS:
        arm_score = STYLE.astype(float) if name == "oracle" else scores
        key = (name == "oracle", tuple(np.flatnonzero(arm_roles[name] == CANDIDATE)))
        if key not in cache:
            cache[key] = evaluate_arm(samples, arm_score, arm_roles[name], baselines, seed)
        arms[name] = cache[key]
    narrative = make_model("linear", 0)
    narrative.fit(samples["train"].x, samples["train"].y)
    coefficients = np.abs(narrative.named_steps["logisticregression"].coef_[0])
    score_mask = STYLE | PROTECTED
    return {
        "quality": quality,
        "seed": seed,
        "score_auc_style_vs_protected": float(roc_auc_score(STYLE[score_mask], scores[score_mask])),
        "mean_noise_style": float(scores[STYLE].mean()),
        "mean_noise_protected": float(scores[PROTECTED].mean()),
        "protected_false_candidate_count": int(np.sum(PROTECTED & (roles == CANDIDATE))),
        "style_false_protected_count": int(np.sum(STYLE & (roles == SIGNAL))),
        "unknown_count": int(np.sum(roles == UNKNOWN)),
        "mean_abs_narrative_coef_style": float(coefficients[STYLE].mean()),
        "mean_abs_narrative_coef_protected": float(coefficients[PROTECTED].mean()),
        "chosen_threshold": threshold,
        "inner_threshold_evaluations": inner_evaluations,
        "arms": arms,
    }


def summarize_and_gate(cases: list[dict]) -> tuple[list[dict], dict]:
    metrics = (
        "narrative_auc", "narrative_macro_f1", "carrier_accuracy",
        "true_protected_changed_fraction", "true_signal_changed_fraction", "true_carrier_changed_fraction",
        "true_mixed_changed_fraction", "changed_style_feature_count", "changed_fraction", "relative_l2",
        "candidate_count", "linear_author_accuracy", "forest_author_accuracy",
        "linear_conditional_gap_bits", "forest_conditional_gap_bits",
    )
    summary, gates = [], {}
    for quality in QUALITIES:
        subset = [case for case in cases if case["quality"] == quality]
        if len(subset) != len(SEEDS) or {case["seed"] for case in subset} != set(SEEDS):
            raise ValueError("Missing or duplicated seeds in a score-quality condition")
        group = {"quality": quality, "score_auc": float(np.mean([c["score_auc_style_vs_protected"] for c in subset])),
                 "arms": {}}
        for name in ARMS:
            result = {}
            for metric in metrics:
                values = np.array([case["arms"][name][metric] for case in subset], dtype=float)
                paired = values - np.array([case["arms"]["original"][metric] for case in subset], dtype=float)
                result[metric] = {"mean": float(values.mean()), "delta_original_mean": float(paired.mean()),
                                  "delta_original_min": float(paired.min()), "delta_original_max": float(paired.max())}
            group["arms"][name] = result
            if name in ("frozen", "learned"):
                passed = (
                    result["true_protected_changed_fraction"]["mean"] <= 0.01
                    and result["true_carrier_changed_fraction"]["mean"] <= 0.01
                    and result["linear_conditional_gap_bits"]["delta_original_mean"] <= -0.05
                    and result["forest_conditional_gap_bits"]["delta_original_mean"] <= -0.05
                    and result["narrative_auc"]["delta_original_mean"] >= -0.02
                    and result["carrier_accuracy"]["delta_original_mean"] >= -0.02
                    and sum(case["arms"][name]["changed_style_feature_count"] >= 1 for case in subset) >= 4
                    and result["relative_l2"]["mean"] >= 0.1
                )
                gates[f"{quality}_{name}"] = bool(passed)
        summary.append(group)
    return summary, gates


def run() -> dict:
    cases = []
    for seed in SEEDS:
        samples = make_partitions(seed)
        baselines = author_baselines(samples, seed)
        cases.extend(run_case(quality, seed, samples, baselines) for quality in QUALITIES)
    summary, gates = summarize_and_gate(cases)
    return {
        "experiment_id": EXPERIMENT_ID,
        "versions": {"python": platform.python_version(), "numpy": np.__version__, "sklearn": sklearn.__version__},
        "conditional_representation_information": "unknown; conditional log-loss gaps are model-dependent proxies",
        "cases": cases,
        "summary": summary,
        "prespecified_gates": gates,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="New aggregate JSON path; never overwritten")
    args = parser.parse_args()
    result = run()
    with args.out.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(f"Wrote {EXPERIMENT_ID} to {args.out}; gates: {result['prespecified_gates']}")


if __name__ == "__main__":
    main()
