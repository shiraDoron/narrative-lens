"""Regression checks for the evaluation estimands and author contrasts."""
import sys
from pathlib import Path

import numpy as np
from scipy.sparse import csr_matrix

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experiments/evaluation_repro"))
from run import OuterRecord, conditional_author_contrasts, summarize


def test_fold_auc_is_not_pooled_source_auc():
    records = [OuterRecord(i, "nested|original", key, key, y, p)
               for i, observations in enumerate((("a", 0, .1, "b", 1, .2),
                                                  ("b", 1, .8, "c", 0, .7)))
               for key, y, p in (observations[:3], observations[3:])]
    result = summarize(records)["nested|original"]
    assert result["mean_fold_auc"] == 1
    assert result["pooled"]["auc"] == .5
    assert result["fold_rows_pool"]["auc"] == .75


def test_conditional_penalty_ignores_between_label_offsets():
    x = csr_matrix([[0, 1], [0, 3], [100, 2], [100, 6]])
    d = conditional_author_contrasts(x, np.array([0, 0, 1, 1]), ["a", "b", "a", "c"]).toarray()
    assert np.allclose(d[:, 0], 0)
    assert np.allclose(d[:, 1], [-1, 1, -2, 2])

def test_mismatched_methods_do_not_enter_comparison():
    import pytest
    reference = [OuterRecord(0, "nested|original", "a", "a", 0, .1),
                 OuterRecord(0, "nested|original", "b", "b", 1, .9)]
    with pytest.raises(ValueError, match="Incompatible prediction coverage"):
        summarize(reference + [OuterRecord(0, "incomplete", "a", "a", 0, .2)])


def test_cached_binary_mi_matches_historical_sklearn_scores():
    from legacy import cached_discrete_mi
    from sklearn.feature_selection import mutual_info_classif

    rng = np.random.default_rng(7)
    x = rng.integers(0, 2, size=(31, 25))
    x[:, 0] = 0
    x[:, 1] = 1
    x[:, 2] = x[:, 3]
    y = rng.integers(0, 5, size=len(x))
    expected = mutual_info_classif(x, y, discrete_features=True, random_state=7)
    actual = cached_discrete_mi(x, y, discrete_features=True, random_state=7)
    assert np.array_equal(expected, actual)
