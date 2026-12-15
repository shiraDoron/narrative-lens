from types import SimpleNamespace

import numpy as np
import pytest

from experiments.algorithm_selection.run_evidence_views import (
    build_views,
    metadata_matrix,
    text_matrix,
)
from neutralization.semantic_protection.selective import Evidence, EvidenceStatus, Span
from neutralization.template_structure import POLITICAL_LABEL


def source(text):
    return SimpleNamespace(pair=SimpleNamespace(row_id="one", original=text))


def evidence(*spans):
    return Evidence(EvidenceStatus.PRESENT, spans)


def test_union_merges_overlaps_and_random_control_matches_length():
    text = "alpha beta gamma delta"
    roles = {"one": {
        "signal": evidence(Span(0, 10, "alpha beta"), Span(17, 22, "delta")),
        "carrier": evidence(Span(6, 16, "beta gamma")),
    }}
    original, signal, union, random, geometry = build_views([source(text)], roles)
    assert original == [text]
    assert signal == ["alpha beta delta"]
    assert union == [text]
    assert len(random[0]) == len(union[0])
    assert random[0] in text
    assert geometry.tolist() == [[22, 22, 2, 1.0]]
    assert build_views([source(text)], roles)[3] == random


@pytest.mark.parametrize("role", [
    Evidence(EvidenceStatus.UNKNOWN),
    Evidence(EvidenceStatus.PRESENT),
    evidence(Span(0, 5, "wrong")),
])
def test_missing_or_unanchored_roles_stop_the_run(role):
    roles = {"one": {"signal": evidence(Span(0, 5, "alpha")), "carrier": role}}
    with pytest.raises(ValueError):
        build_views([source("alpha beta")], roles)


def test_text_and_geometry_are_fit_only_on_training_rows():
    fit, held = np.array([0, 1]), np.array([2])
    blocks = [["common first", "common second", "secret secret"],
              ["shared first", "shared second", "private private"]]
    x_fit, x_held = text_matrix(blocks, fit, held)
    assert x_fit.shape == (2, 2)
    assert x_held.nnz == 0
    scaled_fit, scaled_held = metadata_matrix(np.array([[0.0], [2.0], [101.0]]), fit, held)
    assert scaled_fit[:, 0].tolist() == [-1.0, 1.0]
    assert scaled_held[0, 0] == 100.0


def test_explicit_label_redaction_preserves_unmatched_text():
    text = "A left-wing position and a right-wing response."
    assert POLITICAL_LABEL.sub("", text) == "A  position and a  response."
