"""Exploratory context-dependent feature weighting; never changes the source text."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

import numpy as np
from numpy.typing import NDArray
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import mutual_info_score

from neutralization.semantic_protection.selective import Candidate, CandidateGate, Evidence, Facet, protected_evidence

COMPONENTS = ("author_cond", "pair", "unstable", "error", "structure")


def structural_association(presence: NDArray, field_mask: NDArray) -> NDArray:
    """Return mean MI(feature presence; field presence) / entropy(field), using fit rows only."""
    presence = np.asarray(presence)
    field_mask = np.asarray(field_mask)
    if presence.ndim != 2 or field_mask.ndim != 2 or presence.shape[0] != field_mask.shape[0]:
        raise ValueError("Presence and field masks must be aligned 2-D arrays")
    if presence.shape[0] < 2 or presence.shape[1] == 0:
        raise ValueError("At least two fit rows and one feature are required")
    if not np.isin(presence, (0, 1)).all() or not np.isin(field_mask, (0, 1)).all():
        raise ValueError("Presence and field masks must be binary")
    scores = []
    for field in field_mask.T:
        entropy = mutual_info_score(field, field)
        if entropy > 0:
            scores.append([mutual_info_score(column, field) / entropy for column in presence.T])
    if not scores:
        raise ValueError("Structural dependence is unavailable without a varying fit field")
    return np.clip(np.mean(scores, axis=0), 0.0, 1.0)


def evidence_importance(
    vectorizer: TfidfVectorizer,
    texts: Sequence[str],
    evidence: Sequence[Mapping[Facet, Evidence]],
) -> NDArray:
    """Protect word features sharing a token with a reviewed span; unknown evidence protects all."""
    if len(texts) != len(evidence):
        raise ValueError("Texts and evidence must be aligned")
    if (vectorizer.analyzer != "word" or vectorizer.tokenizer is not None
            or vectorizer.preprocessor is not None or vectorizer.token_pattern != r"(?u)\b\w\w+\b"):
        raise ValueError("Evidence protection requires the standard word tokenizer")
    preprocess = vectorizer.build_preprocessor()
    tokenize = vectorizer.build_tokenizer()
    vocab = vectorizer.vocabulary_
    feature_tokens = {term: set(term.split()) for term in vocab}
    importance = np.zeros((len(texts), len(vocab)), dtype=float)
    for row, (text, annotation) in enumerate(zip(texts, evidence, strict=True)):
        spans = protected_evidence(text, annotation)
        if spans is None:
            importance[row, :] = 1.0
            continue
        protected_tokens = {token for span in spans for token in tokenize(preprocess(span.text))}
        for term, tokens in feature_tokens.items():
            if tokens & protected_tokens:
                importance[row, vocab[term]] = 1.0
    return importance


def contextual_noise(
    components: Mapping[str, NDArray],
    reliability: NDArray,
    importance: NDArray,
    weights: Mapping[str, float],
) -> NDArray:
    """Combine fit-derived signals with per-document importance; unknown importance abstains."""
    if set(components) != set(COMPONENTS) or set(weights) != set(COMPONENTS):
        raise ValueError("Supply every named noise component and weight")
    coeff = np.asarray([weights[name] for name in COMPONENTS], dtype=float)
    if not np.isfinite(coeff).all() or np.any(coeff < 0) or coeff.sum() <= 0:
        raise ValueError("Weights must be finite, nonnegative and not all zero")
    reliability = np.asarray(reliability, dtype=float)
    importance = np.asarray(importance, dtype=float)
    if reliability.ndim != 1 or reliability.size == 0:
        raise ValueError("Reliability must be a nonempty feature vector")
    if importance.ndim != 2 or importance.shape[1] != reliability.size:
        raise ValueError("Importance must have one column per feature")
    if not np.isfinite(reliability).all() or np.any((reliability < 0) | (reliability > 1)):
        raise ValueError("Reliability must be finite and in [0, 1]")
    valid_importance = np.isnan(importance) | ((importance >= 0) & (importance <= 1))
    if not valid_importance.all():
        raise ValueError("Importance must be in [0, 1] or NaN for unknown")
    vectors = []
    for name in COMPONENTS:
        value = np.asarray(components[name], dtype=float)
        if value.shape != reliability.shape or not np.isfinite(value).all() or np.any((value < 0) | (value > 1)):
            raise ValueError(f"{name} must be a finite feature vector in [0, 1]")
        vectors.append(value)
    global_noise = reliability * np.average(np.stack(vectors), axis=0, weights=coeff)
    safe_importance = np.where(np.isnan(importance), 1.0, importance)
    return (1.0 - safe_importance) * global_noise[None, :]


def attenuation(noise: NDArray, strength: float) -> NDArray:
    """Return multiplicative feature weights in [0, 1] for a selected strength."""
    noise = np.asarray(noise, dtype=float)
    if not np.isfinite(noise).all() or np.any((noise < 0) | (noise > 1)):
        raise ValueError("Noise must be finite and in [0, 1]")
    if not np.isfinite(strength) or not 0 <= strength <= 1:
        raise ValueError("Strength must be in [0, 1]")
    return 1.0 - strength * noise


def candidate_noise_gate(
    vectorizer: TfidfVectorizer, noise: NDArray, threshold: float
) -> CandidateGate:
    """Select candidates with an in-vocabulary score above the supplied threshold."""
    scores = np.asarray(noise, dtype=float)
    if scores.shape != (len(vectorizer.vocabulary_),) or not np.isfinite(scores).all():
        raise ValueError("Candidate scores must align with the vectorizer")
    if np.any((scores < 0) | (scores > 1)) or not np.isfinite(threshold) or not 0 <= threshold <= 1:
        raise ValueError("Candidate scores and threshold must be in [0, 1]")
    analyzer = vectorizer.build_analyzer()

    def gate(candidate: Candidate) -> bool:
        indices = [vectorizer.vocabulary_[term] for term in analyzer(candidate.span.text)
                   if term in vectorizer.vocabulary_]
        return bool(indices and max(scores[indices]) > threshold)

    return gate
