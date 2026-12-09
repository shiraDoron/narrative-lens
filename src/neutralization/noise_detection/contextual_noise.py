"""Exploratory context-dependent feature weighting; never changes the source text."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

import numpy as np
from numpy.typing import NDArray
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import mutual_info_score

from neutralization.semantic_protection.selective import Candidate, CandidateGate, Evidence, Facet, Span, protected_evidence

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
    spans = [protected_evidence(text, annotation)
             for text, annotation in zip(texts, evidence, strict=True)]
    return np.nan_to_num(span_feature_importance(vectorizer, texts, spans), nan=1.0)


def span_feature_importance(
    vectorizer: TfidfVectorizer,
    texts: Sequence[str],
    spans_by_text: Sequence[Sequence[Span] | None],
) -> NDArray:
    """Map anchored spans to token-sharing features; None marks unknown, not absent."""
    if len(texts) != len(spans_by_text):
        raise ValueError("Texts and spans must be aligned")
    if (vectorizer.analyzer != "word" or vectorizer.tokenizer is not None
            or vectorizer.preprocessor is not None or vectorizer.token_pattern != r"(?u)\b\w\w+\b"):
        raise ValueError("Evidence protection requires the standard word tokenizer")
    preprocess = vectorizer.build_preprocessor()
    tokenize = vectorizer.build_tokenizer()
    vocab = vectorizer.vocabulary_
    feature_tokens = {term: set(term.split()) for term in vocab}
    importance = np.zeros((len(texts), len(vocab)), dtype=float)
    for row, (text, spans) in enumerate(zip(texts, spans_by_text, strict=True)):
        if spans is None:
            importance[row, :] = np.nan
            continue
        for span in spans:
            if not 0 <= span.start < span.end <= len(text) or text[span.start:span.end] != span.text:
                raise ValueError("Span must match a nonempty interval in the original text")
        protected_tokens = {token for span in spans for token in tokenize(preprocess(span.text))}
        for term, tokens in feature_tokens.items():
            if tokens & protected_tokens:
                importance[row, vocab[term]] = 1.0
    return importance


def signal_noise_weights(
    noise: NDArray,
    signal: NDArray,
    alpha: float,
    beta: float,
    carrier: NDArray | None = None,
) -> NDArray:
    """Return document-by-feature weights: 1 - alpha * noise + beta * signal.

    Noise and signal have matching 2-D shapes and values in [0, 1]; NaN
    denotes unknown signal. Alpha and beta are strengths in [0, 1]. If
    supplied, carrier is binary or NaN and shares the same shape. A known
    carrier imposes a minimum weight of 1; unknown signal or carrier leaves
    the weight unchanged. Without a carrier argument, no carrier floor applies.
    """
    noise = np.asarray(noise, dtype=float)
    signal = np.asarray(signal, dtype=float)
    if noise.ndim != 2 or noise.shape != signal.shape:
        raise ValueError("Noise and signal must be aligned 2-D arrays")
    if not np.isfinite(noise).all() or np.any((noise < 0) | (noise > 1)):
        raise ValueError("Noise must be finite and in [0, 1]")
    if not (np.isnan(signal) | ((signal >= 0) & (signal <= 1))).all():
        raise ValueError("Signal must be in [0, 1] or unknown")
    if not np.isfinite(alpha) or not np.isfinite(beta) or not 0 <= alpha <= 1 or not 0 <= beta <= 1:
        raise ValueError("Strengths must be finite and in [0, 1]")
    known = ~np.isnan(signal)
    weights = 1.0 - alpha * noise + beta * np.where(known, signal, 0.0)
    if carrier is not None:
        carrier = np.asarray(carrier, dtype=float)
        if carrier.shape != noise.shape or not (np.isnan(carrier) | np.isin(carrier, (0, 1))).all():
            raise ValueError("Carrier must be aligned, binary or unknown")
        known &= ~np.isnan(carrier)
        weights = np.where(carrier == 1, np.maximum(weights, 1.0), weights)
    return np.where(known, weights, 1.0)


def contextual_noise(
    components: Mapping[str, NDArray],
    reliability: NDArray,
    importance: NDArray,
    weights: Mapping[str, float],
) -> NDArray:
    """Return contextual noise for each document and feature.

    Each named component and reliability are fit-derived feature vectors in
    [0, 1]. Nonnegative component weights must have a positive sum.
    Importance is a document-by-feature matrix in [0, 1], or NaN for unknown.
    The result is reliability * weighted_mean(components) * (1 - importance);
    unknown importance is treated as fully protected.
    """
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
