"""Focused tests of role protection, train-only fitting, and synthetic counterexamples."""

from dataclasses import replace

import numpy as np
import pytest

from experiments.selective_neutralization.combined_multidimensional_synthetic import (
    CANDIDATE,
    CARRIER,
    SIGNAL,
    TRUE_ROLES,
    UNKNOWN,
    annotated_roles,
    author_noise_scores,
    author_population,
    evaluate_gates,
    generate_sample,
    intervention_metrics,
    protected_weights,
    transform_arm,
)


def fixtures() -> dict:
    rng = np.random.default_rng(42)
    styles, rates = author_population(rng, "balanced")
    return {
        "train": generate_sample(rng, styles, rates, np.arange(12), 12),
        "held": generate_sample(rng, styles, rates, np.arange(12, 16), 8),
    }


def test_combined_preserves_annotated_signal_carrier_and_unknown() -> None:
    samples = fixtures()
    roles = annotated_roles(np.random.default_rng(4), 0.0)
    scores = author_noise_scores(samples["train"])
    arrays, budget = transform_arm("combined", samples, scores, roles, 9)
    protected = roles != CANDIDATE
    assert budget == 5
    for name in samples:
        np.testing.assert_array_equal(arrays[name][:, protected], samples[name].x[:, protected])
    assert intervention_metrics(samples["held"].x, arrays["held"])["true_protected_changed_fraction"] == 0
    assert np.any(arrays["held"][:, ~protected] != samples["held"].x[:, ~protected])


def test_false_negative_annotation_can_damage_true_signal() -> None:
    samples = fixtures()
    roles = TRUE_ROLES.copy()
    roles[0] = CANDIDATE
    scores = np.full(32, 0.1)
    scores[0] = 1.0
    arrays, _ = transform_arm("combined", samples, scores, roles, 4)
    metrics = intervention_metrics(samples["held"].x, arrays["held"])
    assert np.all(arrays["held"][:, 0] == 0)
    assert metrics["true_protected_changed_fraction"] > 0
    np.testing.assert_array_equal(arrays["held"][:, roles == UNKNOWN], samples["held"].x[:, roles == UNKNOWN])


@pytest.mark.parametrize("arm", ["combined", "quantization", "projection", "random_mask"])
def test_intervention_parameters_depend_only_on_training_partition(arm: str) -> None:
    samples = fixtures()
    scores = author_noise_scores(samples["train"])
    moved = {**samples, "held": replace(samples["held"], x=samples["held"].x + 100)}
    original, _ = transform_arm(arm, samples, scores, TRUE_ROLES, 23)
    changed_held, _ = transform_arm(arm, moved, scores, TRUE_ROLES, 23)
    np.testing.assert_allclose(original["train"], changed_held["train"])


def test_random_mask_has_nominally_matched_candidate_budget() -> None:
    samples = fixtures()
    arrays, budget = transform_arm("random_mask", samples, np.full(32, 0.5), TRUE_ROLES, 8)
    zero_columns = np.flatnonzero(np.all(arrays["train"] == 0, axis=0))
    assert len(zero_columns) == budget == 5
    assert np.all(TRUE_ROLES[zero_columns] == CANDIDATE)


def test_zero_candidates_fail_closed() -> None:
    samples = fixtures()
    with pytest.raises(ValueError, match="No explicitly annotated candidate"):
        transform_arm("combined", samples, np.full(32, 0.5), np.full(32, UNKNOWN), 9)


def test_existing_weights_never_weaken_labelled_or_unknown_roles() -> None:
    roles = np.array([CANDIDATE, SIGNAL, CARRIER, UNKNOWN])
    weights = protected_weights(np.full(4, 0.8), roles)
    np.testing.assert_allclose(weights, [0.6, 1, 1, 1])


def test_synthetic_decision_gate_rejects_mislabelled_protection_damage() -> None:
    cases = []
    for scenario in ("balanced", "confounded"):
        for n in (24, 96):
            for error in (0.0, 0.2):
                for seed in range(5):
                    common = {"narrative_auc": 0.8, "carrier_accuracy": 0.8}
                    baseline = {**common, "linear_conditional_gap_bits": 1.0, "forest_conditional_gap_bits": 1.0}
                    random = {**common, "linear_conditional_gap_bits": 0.95, "forest_conditional_gap_bits": 0.95}
                    combined = {**common, "linear_conditional_gap_bits": 0.8, "forest_conditional_gap_bits": 0.8,
                                "true_protected_changed_fraction": 0.0}
                    cases.append({"scenario": scenario, "per_author": n, "annotation_error_rate": error,
                                  "seed": seed, "arms": {"original": baseline, "random_mask": random,
                                                          "combined": combined}})
    assert all(evaluate_gates(cases).values())
    target = next(case for case in cases if case["scenario"] == "balanced"
                  and case["per_author"] == 24 and case["annotation_error_rate"] == 0.2)
    target["arms"]["combined"]["true_protected_changed_fraction"] = 0.1
    assert not evaluate_gates(cases)["balanced_24_noisy_label_protection"]
