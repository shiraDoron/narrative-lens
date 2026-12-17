import numpy as np
import pytest

from experiments.algorithm_selection.audit_formula_independent import (
    binary_mutual_information,
    classification_summary,
    independent_components,
    midranks,
    rank_auc,
    serial_examples,
    structural_scores,
)
from neutralization.noise_detection.contextual_noise import (
    COMPONENTS,
    contextual_noise,
    signal_noise_weights,
    structural_association,
)
from neutralization.noise_detection.feature_noise_v3 import TextSet, build_state


def test_hand_rank_mi_and_auc():
    np.testing.assert_array_equal(midranks([0, 0, 2, 4]), [1.5, 1.5, 3, 4])
    presence = np.array([[0, 0], [0, 1], [1, 0], [1, 1]])
    np.testing.assert_allclose(binary_mutual_information(presence, [0, 0, 1, 1]),
                               [np.log(2), 0], atol=1e-14)
    assert rank_auc([0, 0, 1, 1], [.2, .5, .5, .9]) == pytest.approx(.875)
    np.testing.assert_allclose(structural_scores(presence, presence[:, :1]), [1, 0],
                               atol=1e-14)
    with pytest.raises(ValueError, match="vary"):
        structural_scores(presence, np.ones((4, 1)))


def test_hand_classification_metrics():
    summary = classification_summary([0, 0, 1, 1], [.2, .5, .5, .9])
    assert summary["macro_f1"] == pytest.approx((2 / 3 + .8) / 2)
    assert summary["accuracy"] == .75
    assert summary["balanced_accuracy"] == .75
    assert summary["roc_auc"] == .875
    assert summary["brier"] == pytest.approx(.1375)


def test_hand_noise_signal_protection_and_carrier_floor():
    components = {name: np.array([value, value, value]) for name, value in
                  zip(COMPONENTS, [.2, .4, .6, .8, 1.0], strict=True)}
    importance = np.array([[0, 1, np.nan]])
    noise = contextual_noise(components, np.array([.5, .5, .5]), importance,
                             dict.fromkeys(COMPONENTS, 1.0))
    np.testing.assert_allclose(noise, [[.3, 0, 0]])
    signal = np.array([[0, 1, np.nan]])
    carrier = np.array([[1, 0, 0]])
    np.testing.assert_allclose(signal_noise_weights(noise, signal, .5, .4),
                               [[.85, 1.4, 1]])
    np.testing.assert_allclose(signal_noise_weights(noise, signal, .5, .4, carrier),
                               [[1, 1.4, 1]])


def test_independent_components_agree_on_small_synthetic_fit():
    texts = [
        "common alpha first", "common beta first", "common alpha second",
        "common beta second", "common alpha third", "common beta third",
        "common alpha fourth", "common beta fourth",
    ]
    rewrites = [text.replace("common", "shared") for text in texts]
    y = np.array([0, 1] * 4)
    authors = np.repeat(["a", "b", "c", "d"], 2)
    fit = TextSet([str(i) for i in range(8)], texts, rewrites, [None] * 8,
                  [None] * 8, y, authors)
    state = build_state(fit)
    masks = np.column_stack([y, np.tile([0, 0, 1, 1], 2)])
    components, reliability = independent_components(
        state.X, state.Xfs, y, authors, masks
    )
    for name in COMPONENTS[:-1]:
        np.testing.assert_allclose(components[name], state.components[name], atol=1e-12)
    np.testing.assert_allclose(components["structure"],
                               structural_association(state.X > 0, masks), atol=1e-12)
    np.testing.assert_allclose(reliability, state.reliability, atol=1e-12)


def test_serial_product_and_dynamic_order():
    terms = np.array([.01, .02, .03, .04, .05])
    parallel = 1 - terms.sum()
    serial = np.prod(1 - terms)
    assert parallel == pytest.approx(.85)
    assert serial == pytest.approx(.858277728)
    assert serial > parallel
    examples = serial_examples()
    assert examples["fixed_serial_120_orders_min"] == pytest.approx(serial)
    assert examples["fixed_serial_120_orders_max"] == pytest.approx(serial)
    assert examples["dynamic_120_orders_distinct_outputs_12_decimals"] > 1
    assert examples["carrier_floor_before_later_attenuation"] < 1
    assert examples["carrier_floor_after_attenuation"] == 1

    def first(x):
        return np.array([x[0] * (1 - .5 * x[1]), x[1]])

    def second(x):
        return np.array([x[0], x[1] * (1 - .5 * x[0])])

    np.testing.assert_allclose(second(first(np.ones(2))), [.5, .75])
    np.testing.assert_allclose(first(second(np.ones(2))), [.75, .5])


def test_normalization_can_reduce_a_feature_with_unit_raw_factor():
    original = np.array([1., 1.]) / np.sqrt(2)
    weighted = original * np.array([1., 2.])
    normalized = weighted / np.linalg.norm(weighted)
    assert weighted[0] == original[0]
    assert normalized[0] < original[0]
