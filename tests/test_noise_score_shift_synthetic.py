"""Verify score corruption, author isolation, protection, and random matching."""

from dataclasses import replace

import numpy as np
import pytest
from sklearn.metrics import roc_auc_score

from experiments.selective_neutralization import noise_score_shift_synthetic as study
from experiments.selective_neutralization.annotation_robustness_synthetic import transform_selected
from experiments.selective_neutralization.combined_multidimensional_synthetic import CANDIDATE, SIGNAL, UNKNOWN
from experiments.selective_neutralization.noise_score_shift_synthetic import (
    PROTECTED,
    QUALITIES,
    ROLE_TRUTH,
    SEEDS,
    STYLE,
    ARMS,
    choose_threshold,
    inner_partitions,
    make_partitions,
    noise_scores,
    random_matched_roles,
    simulated_roles,
    summarize_and_gate,
    threshold_roles,
)


def test_inner_training_and_validation_authors_and_documents_are_disjoint() -> None:
    parts = make_partitions(7)
    inner = inner_partitions(parts["train"])
    assert set(inner["train"].author) == set(range(8))
    assert set(inner["validation"].author) == set(range(8, 12))
    assert set(parts["held"].author) == set(range(12, 16))
    assert len(inner["train"].x) == 8 * 48
    assert len(inner["probe_fit"].x) == len(inner["probe_eval"].x) == 8 * 24
    assert not np.shares_memory(inner["train"].x, inner["probe_eval"].x)


def test_empirical_inner_scores_do_not_use_validation_or_held_author_values() -> None:
    parts = make_partitions(7)
    train = parts["train"]
    modified_x = train.x.copy()
    modified_x[train.author >= 8] += 100
    modified_train = replace(train, x=modified_x)
    original_fit = inner_partitions(train)["train"]
    modified_fit = inner_partitions(modified_train)["train"]
    np.testing.assert_array_equal(
        noise_scores("empirical", 7, original_fit), noise_scores("empirical", 7, modified_fit)
    )


def test_learned_threshold_does_not_depend_on_external_author_data(monkeypatch: pytest.MonkeyPatch) -> None:
    parts = make_partitions(19)
    held = parts["held"]
    altered = {**parts, "held": replace(held, x=held.x + 123.0, y=1 - held.y, carrier=1 - held.carrier)}
    monkeypatch.setattr(study, "evaluate_arm", lambda *args: {})
    first = study.run_case("empirical", 19, parts, {})
    second = study.run_case("empirical", 19, altered, {})
    assert first["chosen_threshold"] == second["chosen_threshold"]
    assert first["inner_threshold_evaluations"] == second["inner_threshold_evaluations"]


def test_controlled_scores_create_four_distinct_quality_regimes() -> None:
    train = make_partitions(7)["train"]
    mask = STYLE | PROTECTED
    result = {}
    for mode in ("high", "medium", "random", "reverse"):
        result[mode] = np.mean([
            roc_auc_score(STYLE[mask], noise_scores(mode, seed, train)[mask]) for seed in range(100)
        ])
    assert result["high"] > 0.9
    assert 0.65 < result["medium"] < 0.8
    assert 0.45 < result["random"] < 0.55
    assert result["reverse"] < 0.2


def test_label_error_probability_tracks_score_and_unknown_stays_protected() -> None:
    low = simulated_roles(19, np.zeros(len(ROLE_TRUTH)))
    high = simulated_roles(19, np.ones(len(ROLE_TRUTH)))
    np.testing.assert_array_equal(low == UNKNOWN, high == UNKNOWN)
    assert np.all((low[PROTECTED] != CANDIDATE) | (high[PROTECTED] == CANDIDATE))
    assert np.all((high[STYLE] != SIGNAL) | (low[STYLE] == SIGNAL))
    assert np.all(low[ROLE_TRUTH == UNKNOWN] == UNKNOWN)


def test_frozen_threshold_and_random_control_preserve_known_protected_roles() -> None:
    parts = make_partitions(31)
    scores = noise_scores("medium", 31, parts["train"])
    labels = simulated_roles(31, scores)
    frozen = threshold_roles(labels, scores, 0.6)
    random = random_matched_roles(labels, int(np.sum(frozen == CANDIDATE)), 31)
    assert np.sum(random == CANDIDATE) == np.sum(frozen == CANDIDATE)
    assert np.all(labels[random == CANDIDATE] == CANDIDATE)
    arrays, _ = transform_selected(parts, scores, frozen, 31)
    for name in parts:
        np.testing.assert_array_equal(arrays[name][:, frozen != CANDIDATE], parts[name].x[:, frozen != CANDIDATE])
    assert np.all(threshold_roles(labels, scores, 1.01) == UNKNOWN)
    with pytest.raises(ValueError, match="outside"):
        random_matched_roles(labels, len(ROLE_TRUTH) + 1, 31)


def test_threshold_selection_uses_safety_and_prefers_higher_threshold_on_tie() -> None:
    records = {
        0.4: {"author_gap_bits": 0.1, "narrative_probability_shift": 0.06, "carrier_probability_shift": 0.0},
        0.6: {"author_gap_bits": 0.5, "narrative_probability_shift": 0.01, "carrier_probability_shift": 0.01},
        0.8: {"author_gap_bits": 0.5, "narrative_probability_shift": 0.01, "carrier_probability_shift": 0.01},
        1.01: {"author_gap_bits": 0.8, "narrative_probability_shift": 0.0, "carrier_probability_shift": 0.0},
    }
    assert choose_threshold(records) == 0.8
    records[0.8]["carrier_probability_shift"] = 0.06
    records[0.6]["carrier_probability_shift"] = 0.06
    assert choose_threshold(records) == 1.01


def test_decision_rejects_protected_damage_and_trivial_abstention() -> None:
    keys = (
        "narrative_auc", "narrative_macro_f1", "carrier_accuracy",
        "true_protected_changed_fraction", "true_signal_changed_fraction", "true_carrier_changed_fraction",
        "true_mixed_changed_fraction", "changed_style_feature_count", "changed_fraction", "relative_l2",
        "candidate_count", "linear_author_accuracy", "forest_author_accuracy",
        "linear_conditional_gap_bits", "forest_conditional_gap_bits",
    )
    base = dict.fromkeys(keys, 0.0)
    base.update(linear_conditional_gap_bits=1.0, forest_conditional_gap_bits=1.0)
    intervened = {**base, "linear_conditional_gap_bits": 0.9, "forest_conditional_gap_bits": 0.9,
                  "changed_style_feature_count": 1, "relative_l2": 0.2}
    cases = [
        {"quality": quality, "seed": seed, "score_auc_style_vs_protected": 0.5,
         "arms": {name: (base.copy() if name == "original" else intervened.copy()) for name in ARMS}}
        for quality in QUALITIES for seed in SEEDS
    ]
    assert all(summarize_and_gate(cases)[1].values())
    for case in cases:
        if case["quality"] == "random":
            case["arms"]["frozen"]["true_protected_changed_fraction"] = 0.2
            case["arms"]["learned"]["changed_style_feature_count"] = 0
    gates = summarize_and_gate(cases)[1]
    assert not gates["random_frozen"]
    assert not gates["random_learned"]
