"""Focused tests for Feature Noise V3, the semantic mask and the shared evaluation protocol.

All data here is synthetic; no corpus or Test file is read.
"""

from __future__ import annotations

import numpy as np
import pytest

from neutralization.data.loader import Pair
from neutralization.evaluation.metrics import fixed_broken
from neutralization.evaluation.protocol import OuterRecord, mean_over_folds, to_text_set
from neutralization.noise_detection.feature_noise_v3 import (
    TextSet,
    _removal_keep,
    build_state,
    noise_score,
    predict_proba,
    semantic_factor,
)
from neutralization.semantic_decomposition.semantic_mask import protected_spans, protection_matrix
from sklearn.feature_extraction.text import TfidfVectorizer

CUE_CLAIM = {
    "evidence": "the government must be stopped",
    "owner_role": "author_voice_candidate",
    "author_stance": "asserts_or_describes",
    "negated": False,
    "uncertainty": False,
    "sarcasm_candidate": False,
    "quoted": False,
    "values": True,
}
PLAIN_CLAIM = {
    "evidence": "the bus stops at noon",
    "owner_role": "author_voice_candidate",
    "author_stance": "asserts_or_describes",
    "negated": False,
    "uncertainty": False,
    "sarcasm_candidate": False,
    "quoted": False,
}


def _text_set(n_per_author: int = 3) -> TextSet:
    authors = ["a1", "a2", "a3", "a4"]
    labels = [1, 0]
    texts, ys, auth = [], [], []
    for a_index, author in enumerate(authors):
        for k in range(n_per_author):
            label = labels[(a_index + k) % 2]
            words = "government stop bus noon" if label else "bus noon market quiet"
            texts.append(f"{words} {author} item{k} extra{a_index}")
            ys.append(label)
            auth.append(author)
    reps = [{"claims": [CUE_CLAIM if i % 2 == 0 else PLAIN_CLAIM]} for i in range(len(texts))]
    rewrites = [t + " rewritten" for t in texts]
    return TextSet(
        row_ids=[f"r{i}" for i in range(len(texts))],
        original=texts,
        rewrite=rewrites,
        original_reps=reps,
        rewrite_reps=reps,
        y=np.array(ys),
        authors=np.array(auth),
    )


def test_semantic_factor_is_bounded_and_depends_on_context() -> None:
    noise = np.array([0.0, 0.5, 1.0])
    sem = np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]])
    factor = semantic_factor(noise, sem, lam=1.0)
    assert factor.min() >= 0.0 and factor.max() <= 1.0
    assert factor[0, 2] == pytest.approx(0.0)
    assert factor[0, 1] == pytest.approx(0.5)
    assert factor[1, 1] == pytest.approx(1.0)


def test_text_without_representation_protects_all_features() -> None:
    vectorizer = TfidfVectorizer(ngram_range=(1, 2), min_df=1).fit(["bus stops at noon"])
    matrix = protection_matrix(vectorizer, [None, {"claims": []}])
    assert protected_spans(None) is None
    assert np.all(matrix[0] == 1.0)
    assert np.all(matrix[1] == 1.0)


def test_hard_removal_never_drops_protected_features() -> None:
    score = np.array([0.9, 0.8, 0.1, 0.2])
    protected = np.array([True, False, False, False])
    keep = _removal_keep(score, protected, fraction=0.5)
    assert 0 in keep
    assert 1 not in keep


def test_noise_score_is_in_unit_interval_and_zero_weights_are_respected() -> None:
    state = build_state(_text_set(), seed=7)
    full = noise_score(state)
    assert full.min() >= 0.0 and full.max() <= 1.0
    only_pair = noise_score(state, {"author_marg": 0, "author_cond": 0, "unstable": 0, "error": 0, "helpful": 0, "pair": 1.0})
    assert np.allclose(only_pair, state.reliability * state.components["pair"])


@pytest.mark.parametrize(
    "cfg",
    [
        {"method": "original", "param": None},
        {"method": "hard_remove", "param": 0.25},
        {"method": "soft_weight", "param": 0.5},
        {"method": "semantic_aware", "param": 0.5},
        {"method": "random_semantic_mask", "param": 0.5},
        {"method": "pair_stability", "param": 0.5},
    ],
)
def test_predict_proba_returns_probabilities(cfg: dict) -> None:
    data = _text_set()
    state = build_state(data, seed=7)
    proba = predict_proba(state, cfg, data)
    assert proba.shape == (len(data.row_ids),)
    assert np.all((proba >= 0.0) & (proba <= 1.0))


def test_row_scores_average_only_held_out_predictions() -> None:
    records = [
        OuterRecord(fold=0, method="m", row_id="x", author="a", y=1, p_right=0.2),
        OuterRecord(fold=1, method="m", row_id="x", author="a", y=1, p_right=0.6),
        OuterRecord(fold=0, method="m", row_id="y", author="b", y=0, p_right=0.1),
    ]
    entry = mean_over_folds(records)["m"]
    assert entry["row_ids"] == ["x", "y"]
    assert entry["p"][0] == pytest.approx(0.4)


def test_fixed_and_broken_counts_against_reference() -> None:
    y = np.array([1, 0, 1, 0])
    reference = np.array([0.2, 0.2, 0.8, 0.8])
    method = np.array([0.8, 0.8, 0.2, 0.2])
    counts = fixed_broken(y, method, reference)
    assert counts == {"fixed": 2, "broken": 2}


def test_to_text_set_flags_missing_representations() -> None:
    pair = Pair(row_id="r1", author="a", label="Right-wing", split="train", original="one text", few_shot="two text")
    text_set, missing = to_text_set([pair], {})
    assert missing == 2
    assert text_set.y.tolist() == [1]
