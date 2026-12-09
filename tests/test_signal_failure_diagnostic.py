"""Synthetic checks for the Train-only Signal/Noise failure diagnosis."""

import numpy as np

from experiments.algorithm_selection.diagnose_signal_failure import (
    _safe_spearman,
    _weight_factors,
)


def test_existing_weighting_arms_respect_unknown_and_protected_values() -> None:
    noise_fit = np.array([[0.2, 0.0]])
    noise_held = np.array([[0.2, 0.0]])
    signal = np.array([[1.0, np.nan]])
    carrier = np.array([[1.0, 0.0]])
    importance = np.array([[1.0, 1.0]])
    features = np.ones((1, 2))

    fit, held = _weight_factors(
        noise_fit, noise_held, signal, signal, carrier, carrier,
        importance, importance, features, features, "signal",
    )
    np.testing.assert_allclose(fit, [[2.0, 1.0]])
    np.testing.assert_allclose(held, fit)

    fit, _ = _weight_factors(
        np.array([[0.8, 0.0]]), np.array([[0.8, 0.0]]),
        np.array([[0.0, np.nan]]), np.array([[0.0, np.nan]]), carrier, carrier,
        importance, importance, features, features, "carrier",
    )
    np.testing.assert_allclose(fit, [[1.0, 1.0]])


def test_safe_spearman_handles_constant_inputs() -> None:
    assert _safe_spearman(np.ones(4), np.arange(4)) is None
    assert _safe_spearman(np.arange(4), np.arange(4)) == 1.0
