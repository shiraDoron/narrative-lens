import json
from types import SimpleNamespace

import numpy as np
import pytest

from experiments.algorithm_selection.prepare_recovered_train import CONVERTED_TRAIN_SHA256
from experiments.algorithm_selection.run_corpus_confounding import load_topics, matrices, signal_text
from neutralization.semantic_protection.selective import Span


def test_signal_text_merges_overlapping_spans():
    text = "alpha beta gamma"
    spans = [Span(6, 10, "beta"), Span(0, 10, "alpha beta"), Span(11, 16, "gamma")]
    assert signal_text(text, spans) == text


def test_topics_require_matching_anchors_and_exact_coverage(tmp_path):
    source = SimpleNamespace(pair=SimpleNamespace(row_id="one", original="a policy text"))
    payload = {
        "train_sha256": CONVERTED_TRAIN_SHA256,
        "review": "single AI reviewer, not human",
        "blind_to_author_fields_and_labels": True,
        "rows": [{"pair_id": "one", "topic": "government", "anchor": "policy"}],
    }
    path = tmp_path / "topics.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    assert load_topics(path, [source]) == ["government"]
    payload["rows"][0]["anchor"] = "missing"
    path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError, match="anchor"):
        load_topics(path, [source])


def test_unseen_and_unknown_topics_are_zero_without_leaking_held_vocabulary():
    topics = ["economy", "government", "unknown", "security"]
    fit, held = matrices("AI topic", np.array([0, 1]), np.array([2, 3]),
                         [""] * 4, topics, [""] * 4)
    assert fit.shape == held.shape == (2, 2)
    assert held.nnz == 0


def test_full_text_vocabulary_is_fit_only_on_training_documents():
    texts = ["shared first", "shared second", "secret secret"]
    fit, held = matrices("Full text", np.array([0, 1]), np.array([2]),
                         texts, ["unknown"] * 3, [""] * 3)
    assert fit.shape == (2, 1)
    assert held.nnz == 0
