from fractions import Fraction
import math

import numpy as np

from experiments.algorithm_selection.audit_formula_independent import (
    binary_mutual_information,
    conditional_author_mi,
)
from experiments.algorithm_selection.audit_author_rank_precision import (
    exact_conditional_keys,
    exact_midranks,
    top_set,
)


def test_exact_contingency_keys_preserve_symmetry_and_order():
    presence = np.array([[0, 1, 0, 0], [0, 1, 1, 0], [1, 0, 0, 0], [1, 0, 1, 0]])
    keys = exact_conditional_keys(presence, [0, 0, 0, 0], ["a", "a", "b", "b"])
    assert keys[0] == keys[1]
    assert keys[2] == keys[3] == Fraction(1)
    assert keys[0] > keys[2]
    np.testing.assert_array_equal(exact_midranks(keys), [.875, .875, .375, .375])


def test_exact_conditional_keys_use_class_counts():
    presence = np.array([[0], [1], [1], [1]])
    keys = exact_conditional_keys(presence, [0, 0, 1, 1], ["a", "b", "a", "b"])
    assert keys == [Fraction(4)]


def test_exact_keys_match_independent_mi_across_multiple_classes():
    rng = np.random.default_rng(42)
    presence = rng.integers(0, 2, size=(31, 12))
    labels = rng.integers(0, 2, size=31)
    authors = rng.integers(0, 4, size=31)
    keys = exact_conditional_keys(presence, labels, authors)
    exact_mi = np.array([
        (math.log(value.numerator) - math.log(value.denominator)) / len(labels)
        for value in keys
    ])
    computed_mi = conditional_author_mi(presence, labels, authors, binary_mutual_information)
    np.testing.assert_allclose(exact_mi, computed_mi, rtol=0, atol=1e-14)


def test_top_set_is_deterministic_at_ties():
    assert top_set(np.ones(20)) == {0, 1}
