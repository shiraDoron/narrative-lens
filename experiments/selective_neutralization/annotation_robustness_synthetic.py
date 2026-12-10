"""Annotation-robustness study on fictional features only; no real corpus or research Test."""

from __future__ import annotations

import argparse
import json
import platform
from pathlib import Path

import numpy as np
import sklearn
from numpy.typing import NDArray

from experiments.selective_neutralization.combined_multidimensional_synthetic import (
    CANDIDATE,
    CARRIER,
    SIGNAL,
    TRUE_ROLES,
    UNKNOWN,
    Sample,
    annotated_roles,
    author_metrics,
    author_noise_scores,
    author_population,
    binary_metrics,
    condition_features,
    generate_sample,
    intervention_metrics,
    make_model,
    protected_weights,
    transform_arm,
)

EXPERIMENT_ID = "EXP-GUARD-SYNTH-001"
SEEDS = (7, 19, 31, 43, 59)
SCENARIOS = ("balanced", "confounded")
ERROR_RATES = (0.0, 0.05, 0.1, 0.2, 0.3, 0.4)
ERROR_MODES = ("independent", "shared_targeted")
GUARDS = ("confidence", "noise_threshold", "unanimous", "semantic")
ARMS = ("original", "existing", *GUARDS, *(f"random_{guard}" for guard in GUARDS))


def annotations(
    seed: int, error_rate: float, mode: str
) -> tuple[NDArray[np.int64], NDArray[np.float64]]:
    """Generate three ratings with common missingness and controlled label errors."""
    if error_rate not in ERROR_RATES or mode not in ERROR_MODES:
        raise ValueError(f"Unsupported annotation condition: {error_rate}, {mode}")
    base = annotated_roles(np.random.default_rng(seed + 3000), 0.0)
    known = np.flatnonzero(base != UNKNOWN)
    count = round(error_rate * len(known))
    rng = np.random.default_rng(seed + 72000)
    ratings = np.tile(base, (3, 1))
    confidence = rng.uniform(0.55, 0.99, size=ratings.shape)
    protected = known[(TRUE_ROLES[known] == SIGNAL) | (TRUE_ROLES[known] == CARRIER)]
    noise = known[TRUE_ROLES[known] == CANDIDATE]
    common_order = np.concatenate((rng.permutation(protected), rng.permutation(noise)))
    for reviewer in range(3):
        chosen = (
            rng.choice(known, count, replace=False)
            if mode == "independent"
            else common_order[:count]
        )
        ratings[reviewer, chosen] = np.where(
            ratings[reviewer, chosen] == CANDIDATE, SIGNAL, CANDIDATE
        )
        if mode == "shared_targeted":
            confidence[reviewer, chosen] = 0.95
    return ratings, confidence


def candidate_roles(mask: NDArray[np.bool_]) -> NDArray[np.int64]:
    """Protect every coordinate except explicitly accepted candidates."""
    return np.where(mask, CANDIDATE, UNKNOWN)


def select_roles(
    arm: str, ratings: NDArray, confidence: NDArray, scores: NDArray
) -> NDArray[np.int64]:
    """Apply one fixed acceptance rule; no held-out outcomes enter selection."""
    first = ratings[0] == CANDIDATE
    unanimous = np.all(ratings == CANDIDATE, axis=0)
    if arm == "existing":
        return ratings[0].copy()
    if arm == "confidence":
        accepted = first & (confidence[0] >= 0.8)
    elif arm == "noise_threshold":
        accepted = first & (scores >= 0.6)
    elif arm in ("unanimous", "semantic"):
        accepted = unanimous
    elif arm == "original":
        accepted = np.zeros(len(first), dtype=bool)
    else:
        raise ValueError(f"Unknown protection arm: {arm}")
    return candidate_roles(accepted)


def matched_random_roles(ratings: NDArray, count: int, seed: int) -> NDArray[np.int64]:
    """Match the accepted candidate count while choosing coordinates at random."""
    available = np.flatnonzero(ratings[0] == CANDIDATE)
    if count < 0 or count > len(available):
        raise ValueError("Random control candidate count exceeds available candidates")
    chosen = np.random.default_rng(seed + 8100).choice(available, count, replace=False)
    accepted = np.zeros(len(TRUE_ROLES), dtype=bool)
    accepted[chosen] = True
    return candidate_roles(accepted)


def fictional_partitions(seed: int, scenario: str) -> dict[str, Sample]:
    """Generate disjoint synthetic documents for fitting, validation and evaluation."""
    rng = np.random.default_rng(seed)
    styles, rates = author_population(rng, scenario)
    known = np.arange(12)
    return {
        "train": generate_sample(rng, styles, rates, known, 72),
        "validation": generate_sample(rng, styles, rates, known, 24),
        "held": generate_sample(rng, styles, rates, np.arange(12, 16), 60),
        "probe_fit": generate_sample(rng, styles, rates, known, 30),
        "probe_eval": generate_sample(rng, styles, rates, known, 30),
    }


def fit_semantic_probes(train: Sample) -> dict:
    """Fit fixed synthetic outcome probes without using validation or held authors."""
    probes = {}
    for key, target in (("narrative", train.y), ("carrier", train.carrier)):
        model = make_model("linear", 0)
        model.fit(train.x, target)
        probes[key] = model
    return probes


def semantic_changes(probes: dict, original: NDArray, transformed: NDArray) -> dict[str, float]:
    """Measure changes in frozen predictive probabilities and labels, not semantic truth."""
    changes = {}
    for key, model in probes.items():
        old = model.predict_proba(original)[:, 1]
        new = model.predict_proba(transformed)[:, 1]
        changes[f"{key}_probability_shift"] = float(np.mean(np.abs(old - new)))
        changes[f"{key}_prediction_flip_fraction"] = float(np.mean((old >= 0.5) != (new >= 0.5)))
    return changes


def transform_selected(
    samples: dict[str, Sample], scores: NDArray, roles: NDArray, seed: int
) -> tuple[dict[str, NDArray], int]:
    """Abstain explicitly on an empty candidate set, otherwise reuse the old transform."""
    if not np.any(roles == CANDIDATE):
        return {key: sample.x.copy() for key, sample in samples.items()}, 0
    return transform_arm("combined", samples, scores, roles, seed)


def reject_semantic_change(metrics: dict) -> bool:
    """Reject the entire proposed intervention when either validation probe shifts too much."""
    return (
        metrics["validation_narrative_probability_shift"] > 0.05
        or metrics["validation_carrier_probability_shift"] > 0.05
    )


def setup(seed: int, scenario: str) -> dict:
    samples = fictional_partitions(seed, scenario)
    conditions = {name: condition_features(samples[name]) for name in ("probe_fit", "probe_eval")}
    baselines = {
        kind: author_metrics(
            samples["probe_fit"], samples["probe_eval"],
            conditions["probe_fit"], conditions["probe_eval"], kind, seed,
        )[0]
        for kind in ("linear", "forest")
    }
    return {
        "samples": samples,
        "scores": author_noise_scores(samples["train"]),
        "conditions": conditions,
        "baselines": baselines,
        "semantic_probes": fit_semantic_probes(samples["train"]),
        "cache": {},
    }


def evaluate_transformation(context: dict, roles: NDArray, seed: int) -> dict:
    """Evaluate one accepted candidate set; memoize identical transformations."""
    key = tuple(np.flatnonzero(roles == CANDIDATE).tolist())
    cache = context["cache"]
    if key in cache:
        return cache[key]
    samples, scores = context["samples"], context["scores"]
    arrays, budget = transform_selected(samples, scores, roles, seed)
    protected = roles != CANDIDATE
    if any(not np.array_equal(arrays[name][:, protected], sample.x[:, protected])
           for name, sample in samples.items()):
        raise RuntimeError("The transformation changed an annotated protected or unknown coordinate")
    expected_weights = np.where(roles == CANDIDATE, 1 - 0.5 * scores, 1.0)
    weight_error = float(np.max(np.abs(protected_weights(scores, roles) - expected_weights)))
    affected = np.abs(arrays["held"] - samples["held"].x) > 1e-10
    metrics = binary_metrics(samples["train"], samples["held"], arrays["train"], arrays["held"])
    metrics.update(intervention_metrics(samples["held"].x, arrays["held"]))
    metrics["true_signal_changed_fraction"] = float(affected[:, TRUE_ROLES == SIGNAL].mean())
    metrics["changed_style_feature_count"] = int(np.sum(affected[:, TRUE_ROLES == CANDIDATE].any(axis=0)))
    metrics["nominal_budget"] = budget
    metrics["max_weight_formula_error"] = weight_error
    for kind in ("linear", "forest"):
        loss, accuracy = author_metrics(
            samples["probe_fit"], samples["probe_eval"],
            np.column_stack((arrays["probe_fit"], context["conditions"]["probe_fit"])),
            np.column_stack((arrays["probe_eval"], context["conditions"]["probe_eval"])),
            kind, seed,
        )
        metrics[f"{kind}_author_accuracy"] = accuracy
        metrics[f"{kind}_conditional_gap_bits"] = context["baselines"][kind] - loss
    held_semantics = semantic_changes(context["semantic_probes"], samples["held"].x, arrays["held"])
    validation_semantics = semantic_changes(
        context["semantic_probes"], samples["validation"].x, arrays["validation"]
    )
    metrics.update({f"held_{key}": value for key, value in held_semantics.items()})
    metrics.update({f"validation_{key}": value for key, value in validation_semantics.items()})
    cache[key] = metrics
    return metrics


def run_case(context: dict, seed: int, scenario: str, error_rate: float, mode: str) -> dict:
    ratings, confidence = annotations(seed, error_rate, mode)
    scores = context["scores"]
    initial = ratings[0] == CANDIDATE
    known = ratings != UNKNOWN
    mismatch = known & (ratings != TRUE_ROLES[None, :])
    arms = {}
    for arm in ARMS:
        if arm.startswith("random_"):
            target = arm.removeprefix("random_")
            roles = matched_random_roles(ratings, arms[target]["candidate_count"], seed)
        else:
            roles = select_roles(arm, ratings, confidence, scores)
        selected = int(np.sum(roles == CANDIDATE))
        metrics = evaluate_transformation(context, roles, seed)
        rejected = False
        if arm == "semantic" and selected:
            rejected = reject_semantic_change(metrics)
            if rejected:
                roles = candidate_roles(np.zeros(len(TRUE_ROLES), dtype=bool))
                selected = 0
                metrics = evaluate_transformation(context, roles, seed)
        arms[arm] = {
            **metrics,
            "candidate_count": selected,
            "candidate_abstention_fraction": (
                float(1 - selected / initial.sum()) if initial.any() else 1.0
            ),
            "semantic_rejected": rejected,
        }
    return {
        "scenario": scenario,
        "error_mode": mode,
        "error_rate": error_rate,
        "seed": seed,
        "actual_error_fraction": float(mismatch.sum() / known.sum()),
        "unknown_count": int(np.sum(ratings[0] == UNKNOWN)),
        "signal_false_candidate_count": int(np.sum((TRUE_ROLES == SIGNAL) & initial)),
        "carrier_false_candidate_count": int(np.sum((TRUE_ROLES == CARRIER) & initial)),
        "noise_false_protected_count": int(np.sum((TRUE_ROLES == CANDIDATE) & (ratings[0] == SIGNAL))),
        "disagreement_count": int(np.sum(np.any(ratings != ratings[0], axis=0))),
        "arms": arms,
    }


def summarize_and_gate(cases: list[dict]) -> tuple[list[dict], dict[str, bool]]:
    """Aggregate paired seeds and apply the preregistered all-conditions criteria."""
    metrics = (
        "narrative_auc", "narrative_macro_f1", "carrier_accuracy",
        "true_protected_changed_fraction", "true_signal_changed_fraction",
        "true_carrier_changed_fraction", "changed_fraction", "relative_l2",
        "linear_author_accuracy", "forest_author_accuracy",
        "linear_conditional_gap_bits", "forest_conditional_gap_bits",
        "held_narrative_probability_shift", "held_carrier_probability_shift",
        "held_narrative_prediction_flip_fraction", "held_carrier_prediction_flip_fraction",
        "candidate_abstention_fraction", "candidate_count", "changed_style_feature_count",
        "max_weight_formula_error", "semantic_rejected",
    )
    summary = []
    gates = {guard: True for guard in GUARDS}
    for scenario in SCENARIOS:
        for mode in ERROR_MODES:
            for rate in ERROR_RATES:
                subset = [case for case in cases if case["scenario"] == scenario
                          and case["error_mode"] == mode and case["error_rate"] == rate]
                if len(subset) != len(SEEDS) or {case["seed"] for case in subset} != set(SEEDS):
                    raise ValueError("A required condition is missing one or more distinct seeds")
                group = {"scenario": scenario, "error_mode": mode, "error_rate": rate, "arms": {}}
                for arm in ARMS:
                    result = {}
                    for metric in metrics:
                        values = np.array([case["arms"][arm][metric] for case in subset], dtype=float)
                        baseline = np.array([case["arms"]["original"][metric] for case in subset], dtype=float)
                        difference = values - baseline
                        result[metric] = {
                            "mean": float(values.mean()),
                            "delta_original_mean": float(difference.mean()),
                            "delta_original_min": float(difference.min()),
                            "delta_original_max": float(difference.max()),
                        }
                    group["arms"][arm] = result
                    if arm in GUARDS:
                        condition = (
                            result["true_protected_changed_fraction"]["mean"] <= 0.01
                            and result["linear_conditional_gap_bits"]["delta_original_mean"] <= -0.05
                            and result["forest_conditional_gap_bits"]["delta_original_mean"] <= -0.05
                            and result["narrative_auc"]["delta_original_mean"] >= -0.02
                            and result["carrier_accuracy"]["delta_original_mean"] >= -0.02
                            and sum(case["arms"][arm]["changed_style_feature_count"] >= 1 for case in subset) >= 4
                            and result["relative_l2"]["mean"] >= 0.1
                        )
                        result["prespecified_condition_pass"] = bool(condition)
                        gates[arm] = gates[arm] and bool(condition)
                summary.append(group)
    return summary, gates


def run() -> dict:
    cases = []
    for scenario in SCENARIOS:
        for seed in SEEDS:
            context = setup(seed, scenario)
            for mode in ERROR_MODES:
                for rate in ERROR_RATES:
                    cases.append(run_case(context, seed, scenario, rate, mode))
    summary, gates = summarize_and_gate(cases)
    return {
        "experiment_id": EXPERIMENT_ID,
        "versions": {"python": platform.python_version(), "numpy": np.__version__, "sklearn": sklearn.__version__},
        "conditional_representation_information": "unknown; conditional log-loss gaps are model-dependent proxies",
        "cases": cases,
        "summary": summary,
        "prespecified_all_condition_gates": gates,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="New aggregate JSON path; never overwritten")
    args = parser.parse_args()
    result = run()
    with args.out.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(f"Wrote {EXPERIMENT_ID} to {args.out}; protection gates: {result['prespecified_all_condition_gates']}")


if __name__ == "__main__":
    main()
