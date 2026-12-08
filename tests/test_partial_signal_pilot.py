"""Verify that partial Signal reviews do not change unknown feature occurrences."""

import numpy as np
import pytest
from sklearn.feature_extraction.text import TfidfVectorizer

from experiments.algorithm_selection.run_nested import Source
from experiments.algorithm_selection.run_partial_signal_pilot import Pilot, signal_features
from neutralization.data.loader import Pair
from neutralization.noise_detection.contextual_noise import signal_noise_weights


def test_unmarked_repeated_tokens_and_unknown_spans_remain_unchanged() -> None:
    text = "bright sun but sun"
    vectorizer = TfidfVectorizer(ngram_range=(1, 2)).fit([text])
    signal = {"status": "present", "spans": [{"start": 0, "end": 10, "text": "bright sun"}]}
    unknown = [{"start": 7, "end": 10, "text": "sun"}]
    q = signal_features(vectorizer, text, signal, unknown)
    vocab = vectorizer.vocabulary_
    assert q[vocab["bright"]] == 1
    assert np.isnan(q[vocab["sun"]])
    assert np.isnan(q[vocab["bright sun"]])
    assert np.isnan(q[vocab["but"]])
    weights = signal_noise_weights(np.zeros((1, len(q))), q[None, :], 0, 0.5)[0]
    assert weights[vocab["bright"]] == 1.5
    assert weights[vocab["sun"]] == weights[vocab["bright sun"]] == weights[vocab["but"]] == 1


def test_every_occurrence_must_be_contained_and_anchors_are_checked() -> None:
    text = "bright sun but sun"
    vectorizer = TfidfVectorizer(ngram_range=(1, 2)).fit([text])
    signal = {"status": "present", "spans": [{"start": 0, "end": 10, "text": "bright sun"}]}
    q = signal_features(vectorizer, text, signal, [])
    assert q[vectorizer.vocabulary_["bright sun"]] == 1
    assert np.isnan(q[vectorizer.vocabulary_["sun"]])
    with pytest.raises(ValueError, match="anchored"):
        signal_features(vectorizer, text, signal, [{"start": 0, "end": 6, "text": "wrong"}])


def test_held_label_does_not_change_weighted_prediction() -> None:
    def source(row_id: str, author: str, label: str, text: str) -> Source:
        pair = Pair(row_id, author, label, "train", text, text)
        return Source(pair, text, "", "", np.array([0]), {})

    fit = [
        source("1", "a", "Left-wing", "bright policy rises"),
        source("2", "a", "Right-wing", "bright policy falls"),
        source("3", "b", "Left-wing", "bright policy rises"),
        source("4", "b", "Right-wing", "bright policy falls"),
    ]
    held = source("5", "c", "Left-wing", "bright policy rises")
    role = {"signal": {"status": "present", "spans": [
        {"start": 0, "end": len(held.pair.original), "text": held.pair.original}
    ]}, "unknown": []}
    reviews = {"AI_signal": {s.pair.row_id: {
        "signal": {"status": "present", "spans": [
            {"start": 0, "end": len(s.pair.original), "text": s.pair.original}
        ]}, "unknown": []
    } for s in fit}}
    reviews["AI_signal"]["5"] = role
    before = Pilot([*fit, held], reviews).predict(fit, [held], "AI_signal", 0.5)[0]
    changed = source("5", "c", "Right-wing", held.pair.original)
    after = Pilot([*fit, changed], reviews).predict(fit, [changed], "AI_signal", 0.5)[0]
    np.testing.assert_allclose(before, after)
