"""Synthetic controls for context-aware representation weighting."""

import numpy as np
import pytest
from sklearn.feature_extraction.text import TfidfVectorizer

from experiments.selective_neutralization.contextual_synthetic import evaluate, fitted_scores, fixtures
from neutralization.noise_detection.contextual_noise import (
    COMPONENTS,
    attenuation,
    candidate_noise_gate,
    contextual_noise,
    evidence_importance,
    signal_noise_weights,
    span_feature_importance,
    structural_association,
)
from neutralization.semantic_protection.selective import (
    Evidence, EvidenceStatus, Facet, Judgment, Span, neutralize, propose,
)


def _evidence(text: str, protected: str) -> dict[Facet, Evidence]:
    start = text.index(protected)
    evidence = {facet: Evidence(EvidenceStatus.ABSENT) for facet in Facet}
    evidence[Facet.FACTS] = Evidence(
        EvidenceStatus.PRESENT, (Span(start, start + len(protected), protected),)
    )
    return evidence


def test_contextual_score_protects_unknown_and_important_features() -> None:
    components = {name: np.array([1.0, 0.5]) for name in COMPONENTS}
    weights = {name: 1.0 for name in COMPONENTS}
    importance = np.array([[1.0, 0.0], [np.nan, 0.5]])
    noise = contextual_noise(components, np.array([1.0, 0.8]), importance, weights)
    np.testing.assert_allclose(noise, [[0.0, 0.4], [0.0, 0.2]])
    np.testing.assert_allclose(attenuation(noise, 0.5), [[1.0, 0.8], [1.0, 0.9]])


def test_component_ablation_and_invalid_values() -> None:
    components = {name: np.array([float(i == 0)]) for i, name in enumerate(COMPONENTS)}
    weights = {name: float(name == "author_cond") for name in COMPONENTS}
    assert contextual_noise(components, np.ones(1), np.zeros((1, 1)), weights)[0, 0] == 1
    weights["author_cond"] = 0.0
    weights["pair"] = 1.0
    assert contextual_noise(components, np.ones(1), np.zeros((1, 1)), weights)[0, 0] == 0
    with pytest.raises(ValueError):
        contextual_noise(components, np.ones(1), np.zeros((1, 1)), {**weights, "pair": -1})
    with pytest.raises(ValueError):
        attenuation(np.array([1.1]), 1.0)


def test_structural_dependence_uses_varying_fields_only() -> None:
    features = np.array([[0, 0], [0, 1], [1, 0], [1, 1]])
    mask = np.array([[0, 1], [0, 1], [1, 1], [1, 1]])
    np.testing.assert_allclose(structural_association(features, mask), [1.0, 0.0], atol=1e-12)
    with pytest.raises(ValueError, match="varying"):
        structural_association(features, np.ones((4, 1)))


def test_evidence_protects_boundary_ngrams_and_unknown_abstains() -> None:
    text = "Well, the council did not approve housing."
    vectorizer = TfidfVectorizer(ngram_range=(1, 2)).fit([text])
    complete = _evidence(text, "not approve")
    unknown = {**complete, Facet.IRONY: Evidence(EvidenceStatus.UNKNOWN)}
    matrix = evidence_importance(vectorizer, [text, text], [complete, unknown])
    vocab = vectorizer.vocabulary_
    assert matrix[0, vocab["did not"]] == 1
    assert matrix[0, vocab["approve housing"]] == 1
    assert matrix[0, vocab["well"]] == 0
    assert np.all(matrix[1] == 1)


def test_bad_evidence_and_unsupported_analyzer_fail_closed() -> None:
    text = "The council approved housing."
    vectorizer = TfidfVectorizer().fit([text])
    bad = _evidence(text, "council")
    bad[Facet.FACTS] = Evidence(EvidenceStatus.PRESENT, (Span(0, 3, "bad"),))
    with pytest.raises(ValueError, match="Span"):
        evidence_importance(vectorizer, [text], [bad])
    char_vectorizer = TfidfVectorizer(analyzer="char").fit([text])
    with pytest.raises(ValueError, match="standard word tokenizer"):
        evidence_importance(char_vectorizer, [text], [_evidence(text, "council")])


def test_signal_and_carrier_are_independent_and_unknown_abstains() -> None:
    noise = np.array([[0.8, 0.6, 0.3, 0.4]])
    signal = np.array([[0.0, 0.5, 0.0, np.nan]])
    carrier = np.array([[0.0, 0.0, 1.0, 0.0]])
    np.testing.assert_allclose(signal_noise_weights(noise, signal, 0.5, 0.4, carrier),
                               [[0.6, 0.9, 1.0, 1.0]])
    np.testing.assert_allclose(signal_noise_weights(noise, signal, 1.0, 1.0),
                               [[0.2, 0.9, 0.7, 1.0]])
    with pytest.raises(ValueError, match="Strengths"):
        signal_noise_weights(noise, signal, 1.1, 0.0)
    with pytest.raises(ValueError, match="Carrier"):
        signal_noise_weights(noise, signal, 0.5, 0.5, np.array([[0.5] * 4]))


def test_span_feature_mapping_distinguishes_unknown_from_absent() -> None:
    text = "The council did not approve housing."
    vectorizer = TfidfVectorizer(ngram_range=(1, 2)).fit([text])
    start = text.index("not approve")
    span = Span(start, start + len("not approve"), "not approve")
    mapped = span_feature_importance(vectorizer, [text, text, text], [[span], [], None])
    assert mapped[0, vectorizer.vocabulary_["did not"]] == 1
    assert not mapped[1].any()
    assert np.isnan(mapped[2]).all()


def test_scored_candidates_still_require_evidence_and_independent_review() -> None:
    text = "Well, the council approved housing."
    vectorizer = TfidfVectorizer(ngram_range=(1, 2)).fit([text])
    score = np.zeros(len(vectorizer.vocabulary_))
    score[vectorizer.vocabulary_["well"]] = 0.8
    gate = candidate_noise_gate(vectorizer, score, threshold=0.5)
    evidence = _evidence(text, "the council approved housing.")
    changed = lambda *_: {facet: Judgment.CHANGED for facet in Facet}
    out = neutralize(text, evidence, propose(text), changed, candidate_gate=gate)
    assert out.text == text
    assert out.decisions[0].reason == "review_changed_or_uncertain"
    preserved = lambda *_: {facet: Judgment.PRESERVED for facet in Facet}
    out = neutralize(text, evidence, propose(text), preserved, candidate_gate=gate)
    assert out.text == "the council approved housing."
    out = neutralize(text, evidence, propose(text), preserved, candidate_gate=candidate_noise_gate(
        vectorizer, score, threshold=0.9
    ))
    assert out.text == text
    assert out.decisions[0].reason == "candidate_not_selected"


def test_scored_unknown_evidence_and_punctuation_abstain() -> None:
    text = "The proposal failed!!!"
    vectorizer = TfidfVectorizer().fit([text])
    gate = candidate_noise_gate(vectorizer, np.ones(len(vectorizer.vocabulary_)), threshold=0.0)
    evidence = _evidence(text, "The proposal failed")
    reviewer = lambda *_: pytest.fail("No unsupported candidate should reach review")
    out = neutralize(text, evidence, propose(text), reviewer, candidate_gate=gate)
    assert out.decisions[0].reason == "candidate_not_selected"
    evidence[Facet.IRONY] = Evidence(EvidenceStatus.UNKNOWN)
    out = neutralize(text, evidence, propose(text), reviewer, candidate_gate=gate)
    assert out.decisions[0].reason == "evidence_incomplete_or_uncertain"
    assert out.text == text


def test_synthetic_fit_does_not_use_held_author_labels() -> None:
    x, importance, labels, groups = fixtures()
    fit = np.flatnonzero(groups < 6)
    held = np.flatnonzero(groups >= 6)
    first = fitted_scores(x, importance, labels, groups, fit, held, None, True)
    changed = labels.copy()
    changed[held] = 1 - changed[held]
    second = fitted_scores(x, importance, changed, groups, fit, held, None, True)
    np.testing.assert_allclose(first, second)


def test_synthetic_random_control_matches_attenuation_and_protection() -> None:
    metrics = evaluate()["metrics"]
    assert metrics["full"]["protected_mean_attenuation"] == 0
    assert metrics["random_matched"]["protected_mean_attenuation"] == 0
    assert metrics["random_matched"]["mean_attenuation"] == pytest.approx(metrics["full"]["mean_attenuation"])
    assert metrics["posthoc_unknown_importance"]["protected_mean_attenuation"] == 0
    assert metrics["posthoc_false_absence"]["protected_mean_attenuation"] > 0
