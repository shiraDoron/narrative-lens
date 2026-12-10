"""Tests for missing annotations, correlated errors, abstention and matched controls."""

import numpy as np
import pytest

from experiments.selective_neutralization import annotation_robustness_synthetic as study
from experiments.selective_neutralization.annotation_robustness_synthetic import (
    ARMS,
    ERROR_RATES,
    GUARDS,
    SCENARIOS,
    SEEDS,
    annotations,
    candidate_roles,
    fictional_partitions,
    matched_random_roles,
    reject_semantic_change,
    select_roles,
    summarize_and_gate,
    transform_selected,
)
from experiments.selective_neutralization.combined_multidimensional_synthetic import (
    CANDIDATE,
    CARRIER,
    SIGNAL,
    TRUE_ROLES,
    UNKNOWN,
    author_noise_scores,
    protected_weights,
    transform_arm,
)


@pytest.mark.parametrize("rate", ERROR_RATES)
@pytest.mark.parametrize("mode", ["independent", "shared_targeted"])
def test_annotation_error_counts_and_missingness(rate: float, mode: str) -> None:
    ratings, confidence = annotations(7, rate, mode)
    known = ratings[0] != UNKNOWN
    assert np.all(ratings[:, ~known] == UNKNOWN)
    mismatch = ratings[:, known] != TRUE_ROLES[known]
    np.testing.assert_array_equal(mismatch.sum(axis=1), np.full(3, round(rate * known.sum())))
    if mode == "shared_targeted":
        np.testing.assert_array_equal(ratings[0], ratings[1])
        np.testing.assert_array_equal(ratings[1], ratings[2])
        assert np.all(confidence[:, known][mismatch] == 0.95)


def test_disagreement_is_protected_and_random_control_matches_candidate_count() -> None:
    ratings, confidence = annotations(7, 0.2, "independent")
    scores = np.linspace(0.0, 1.0, len(TRUE_ROLES))
    unanimous = select_roles("unanimous", ratings, confidence, scores)
    random = matched_random_roles(ratings, int(np.sum(unanimous == CANDIDATE)), 7)
    assert np.all(unanimous[np.any(ratings != CANDIDATE, axis=0)] == UNKNOWN)
    assert np.sum(random == CANDIDATE) == np.sum(unanimous == CANDIDATE)
    assert np.all(ratings[0, random == CANDIDATE] == CANDIDATE)
    with pytest.raises(ValueError, match="exceeds available"):
        matched_random_roles(ratings, len(TRUE_ROLES) + 1, 7)


def test_unanimity_cannot_detect_shared_overconfident_error() -> None:
    ratings, confidence = annotations(7, 0.2, "shared_targeted")
    roles = select_roles("unanimous", ratings, confidence, np.ones(len(TRUE_ROLES)))
    truly_protected = (TRUE_ROLES == SIGNAL) | (TRUE_ROLES == CARRIER)
    assert np.any((roles == CANDIDATE) & truly_protected)


def test_no_candidates_abstains_without_changing_any_partition() -> None:
    samples = fictional_partitions(7, "balanced")
    roles = candidate_roles(np.zeros(len(TRUE_ROLES), dtype=bool))
    arrays, budget = transform_selected(samples, author_noise_scores(samples["train"]), roles, 7)
    assert budget == 0
    for key in samples:
        np.testing.assert_array_equal(arrays[key], samples[key].x)


def test_semantic_guard_rejects_either_predictor_shift() -> None:
    assert not reject_semantic_change({
        "validation_narrative_probability_shift": 0.05,
        "validation_carrier_probability_shift": 0.01,
    })
    assert reject_semantic_change({
        "validation_narrative_probability_shift": 0.01,
        "validation_carrier_probability_shift": 0.051,
    })


def test_semantic_rejection_abstains_and_its_random_control_matches(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_evaluation(context: dict, roles: np.ndarray, seed: int) -> dict:
        shift = 0.06 if np.any(roles == CANDIDATE) else 0.0
        return {"validation_narrative_probability_shift": shift,
                "validation_carrier_probability_shift": 0.0}

    monkeypatch.setattr(study, "evaluate_transformation", fake_evaluation)
    result = study.run_case({"scores": np.ones(len(TRUE_ROLES))}, 7, "balanced", 0.0, "independent")
    assert result["arms"]["unanimous"]["candidate_count"] > 0
    assert result["arms"]["semantic"]["semantic_rejected"]
    assert result["arms"]["semantic"]["candidate_count"] == 0
    assert result["arms"]["random_semantic"]["candidate_count"] == 0


def test_weights_match_formula_and_previous_transform() -> None:
    samples = fictional_partitions(19, "confounded")
    ratings, _ = annotations(19, 0.2, "independent")
    scores = author_noise_scores(samples["train"])
    expected = np.where(ratings[0] == CANDIDATE, 1 - 0.5 * scores, 1)
    np.testing.assert_allclose(protected_weights(scores, ratings[0]), expected)
    previous, _ = transform_arm("combined", samples, scores, ratings[0], 19)
    selected, _ = transform_selected(samples, scores, ratings[0], 19)
    for key in samples:
        np.testing.assert_array_equal(previous[key], selected[key])


def test_a_noop_guard_cannot_pass_the_prespecified_utility_gate() -> None:
    metrics = dict.fromkeys((
        "narrative_auc", "narrative_macro_f1", "carrier_accuracy",
        "true_protected_changed_fraction", "true_signal_changed_fraction",
        "true_carrier_changed_fraction", "changed_fraction", "relative_l2",
        "linear_author_accuracy", "forest_author_accuracy",
        "linear_conditional_gap_bits", "forest_conditional_gap_bits",
        "held_narrative_probability_shift", "held_carrier_probability_shift",
        "held_narrative_prediction_flip_fraction", "held_carrier_prediction_flip_fraction",
        "candidate_abstention_fraction", "candidate_count", "changed_style_feature_count",
        "max_weight_formula_error", "semantic_rejected",
    ), 0.0)
    cases = [
        {"scenario": scenario, "error_mode": mode, "error_rate": rate, "seed": seed,
         "arms": {arm: metrics.copy() for arm in ARMS}}
        for scenario in SCENARIOS
        for mode in ("independent", "shared_targeted")
        for rate in ERROR_RATES
        for seed in SEEDS
    ]
    for case in cases:
        original = case["arms"]["original"]
        original["linear_conditional_gap_bits"] = 1.0
        original["forest_conditional_gap_bits"] = 1.0
        for guard in GUARDS:
            case["arms"][guard]["linear_conditional_gap_bits"] = 0.9
            case["arms"][guard]["forest_conditional_gap_bits"] = 0.9
    _, gates = summarize_and_gate(cases)
    assert not any(gates.values())
    for case in cases:
        for guard in GUARDS:
            case["arms"][guard]["relative_l2"] = 0.1
            case["arms"][guard]["changed_style_feature_count"] = 1
    _, gates = summarize_and_gate(cases)
    assert all(gates.values())
