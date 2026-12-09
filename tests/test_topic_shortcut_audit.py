import json
from types import SimpleNamespace

import numpy as np
import pytest

from experiments.algorithm_selection.run_nested import digest
from experiments.algorithm_selection.run_topic_shortcut_audit import (
    eligible_topic,
    fit_supported,
    held_supported,
    load_audit,
    topic_novelty,
)


def test_topic_support_requires_multiple_authors_per_label():
    labels = np.asarray(["Left-wing"] * 6 + ["Right-wing"] * 6)
    authors = np.asarray(["a"] * 6 + ["b"] * 6)
    indices = np.arange(12)
    assert not eligible_topic(indices, labels, authors)
    authors = np.asarray(["a"] * 3 + ["c"] * 3 + ["b"] * 3 + ["d"] * 3)
    assert eligible_topic(indices, labels, authors)
    assert fit_supported(indices, labels, authors)
    assert not held_supported(np.array([0, 1, 6]), labels, authors)
    assert held_supported(np.array([0, 1, 6, 7]), labels, authors)


def test_self_audit_requires_exact_topic_fingerprint_and_source_coverage(tmp_path):
    topic_path = tmp_path / "topics.json"
    topic_path.write_text("{}", encoding="utf-8")
    audit_path = tmp_path / "audit.json"
    source = SimpleNamespace(pair=SimpleNamespace(row_id="one"))
    payload = {
        "topic_sha256": digest(topic_path),
        "audit_type": (
            "same AI reviewer; self-audit; author and narrative metadata withheld; prior aggregate results known"
        ),
        "rows": [{"pair_id": "one", "decision": "ambiguous"}],
    }
    audit_path.write_text(json.dumps(payload), encoding="utf-8")
    assert load_audit(audit_path, topic_path, [source]) == ["ambiguous"]
    payload["rows"][0]["pair_id"] = "missing"
    audit_path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError, match="exactly match"):
        load_audit(audit_path, topic_path, [source])


def test_novel_topic_support_excludes_unknown_and_counts_repeated_folds():
    topics = np.asarray(["economy", "elections", "economy", "economy", "culture",
                         "culture", "unknown"])
    labels = np.asarray(["Left-wing", "Right-wing", "Left-wing", "Right-wing",
                         "Left-wing", "Right-wing", "Left-wing"])
    authors = np.asarray(["a", "b", "c", "d", "c", "d", "c"])
    counts = topic_novelty([(np.array([0, 1]), np.arange(2, 7))], topics, labels, authors)
    assert counts["known_source_occurrences"] == 2
    assert counts["new_source_occurrences"] == 2
    assert counts["paired_supported_folds"] == 0
