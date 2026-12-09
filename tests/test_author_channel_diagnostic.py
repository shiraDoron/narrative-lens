"""Synthetic checks for the aggregate author-channel diagnostic."""

import spacy

from experiments.algorithm_selection.run_author_channel_diagnostic import (
    _char_matrix,
    _linguistic_profile,
)


def test_char_ngram_matrices_are_fit_only_and_finite() -> None:
    fit, held = _char_matrix(
        ["policy debate", "policy changes", "public debate"],
        ["public policy"],
    )
    assert fit.shape[0] == 3
    assert held.shape == (1, fit.shape[1])
    assert fit.nnz > 0
    assert held.nnz > 0


def test_linguistic_profile_has_fixed_finite_shape() -> None:
    nlp = spacy.blank("en")
    values = _linguistic_profile([nlp("A short sentence.")])
    assert values.shape == (1, 32)
    assert values.min() >= 0
    assert values.max() <= 1
