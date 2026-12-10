"""Checks for the exact synthetic distributions and cross-fitted information probe."""

import math

import numpy as np
import pytest

from experiments.selective_neutralization.conditional_information_synthetic import (
    annotated,
    bayes_narrative_accuracy,
    distribution,
    information,
    interventions,
    probe_losses,
)


def binary_entropy(p: float) -> float:
    return -p * math.log2(p) - (1 - p) * math.log2(1 - p)


@pytest.mark.parametrize(
    ("scenario", "expected"),
    [
        ("style", 1.0),
        ("legitimate", 0.0),
        ("mixed", 1.0),
        ("topic", 0.0),
        ("carrier", 1 - binary_entropy(0.2)),
        ("confounded", binary_entropy(0.02)),
    ],
)
def test_exact_distributions_match_independent_closed_forms(scenario: str, expected: float) -> None:
    dist = distribution(scenario)
    assert sum(dist.values()) == pytest.approx(1.0)
    assert information(dist, ("a",), ("z0", "z1"), ("e", "t")) == pytest.approx(expected, abs=1e-12)


def test_evidence_corruption_changes_the_conditional_target() -> None:
    dist = distribution("legitimate")
    target = lambda label: information(annotated(dist, label), ("a",), ("z0", "z1"), ("u", "t"))
    assert target("correct") == pytest.approx(0.0, abs=1e-12)
    assert target("missing") == pytest.approx((1 - binary_entropy(0.2)) / 2)
    assert target("incorrect") == pytest.approx(binary_entropy(0.32) - binary_entropy(0.2))


def test_positive_scaling_is_invertible_but_removal_can_lose_narrative() -> None:
    cases = interventions("mixed")
    assert cases["original"]["conditional_author_bits"] == pytest.approx(1.0)
    assert cases["positive_attenuation"]["conditional_author_bits"] == pytest.approx(1.0)
    assert cases["mislabelled"]["conditional_author_bits"] == pytest.approx(0.0, abs=1e-12)
    assert cases["mislabelled"]["narrative_bayes_accuracy"] == pytest.approx(0.5)
    assert cases["original"]["narrative_bayes_accuracy"] == pytest.approx(0.75)
    assert cases["unknown"]["weights"][0] == 1.0
    assert bayes_narrative_accuracy(distribution("mixed")) == pytest.approx(0.75)


def test_carrier_floor_prevents_meaning_loss() -> None:
    cases = interventions("carrier")
    assert cases["protected"]["weights"][1] == 1.0
    assert cases["protected"]["narrative_bayes_accuracy"] == pytest.approx(1.0)
    assert cases["mislabelled"]["narrative_bayes_accuracy"] == pytest.approx(0.5)


def test_probe_uses_held_fold_and_smoothed_probabilities() -> None:
    data = {
        "a": np.array([0, 0, 1, 1]),
        "correct": np.zeros(4, dtype=int),
        "t": np.zeros(4, dtype=int),
        "z0": np.array([0, 0, 1, 1]),
        "z1": np.zeros(4, dtype=int),
        "fold": np.array([0, 1, 0, 1]),
    }
    baseline, augmented = probe_losses(data, "correct", "full")
    assert baseline == pytest.approx(1.0)
    assert augmented == pytest.approx(-math.log2(0.75))


def test_unknown_scenario_fails_explicitly() -> None:
    with pytest.raises(ValueError, match="Unknown scenario"):
        distribution("not-a-scenario")
