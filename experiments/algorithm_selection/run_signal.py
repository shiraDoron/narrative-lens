"""Nested Train-only comparison of signal enhancement and contextual noise reduction.

The source, evidence, and role annotations are private. Only aggregate results
are written, outside the repository. No text is changed by this experiment.
"""

from __future__ import annotations

import argparse
import json
import platform
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import scipy
import sklearn
from sklearn.metrics import accuracy_score, f1_score, roc_auc_score
from sklearn.model_selection import StratifiedKFold
from sklearn.preprocessing import normalize

from experiments.algorithm_selection.run_contextual import (
    SEED, STRENGTHS, TRAIN_SHA256, _source_folds, load_evidence,
    load_verified_sources, split_predictions,
)
from experiments.algorithm_selection.run_nested import (
    Source, _author_classifier, _mask_predictions, _text_set, _vectorize, digest,
)
from experiments.algorithm_selection.run_representation_policy import _ece
from neutralization.evaluation.metrics import classification_metrics, fixed_broken
from neutralization.models.linear import fit_lr, p_right
from neutralization.noise_detection.contextual_noise import (
    COMPONENTS, attenuation, contextual_noise, evidence_importance,
    signal_noise_weights, span_feature_importance, structural_association,
)
from neutralization.noise_detection.feature_noise_v3 import build_state
from neutralization.semantic_protection.selective import Evidence, EvidenceStatus, Facet, Span, protected_evidence

Roles = dict[str, dict[str, Evidence]]
Annotations = dict[str, dict[Facet, Evidence]]
FAMILIES = ("noise", "signal", "combined", "carrier")
PROBE_FAMILIES = ("Original", *FAMILIES, *(f"random_{family}" for family in FAMILIES))


@dataclass(frozen=True)
class Candidate:
    """A preregistered weighting candidate, selected only on inner fit authors."""

    family: str
    component: str
    alpha: float
    beta: float

    @property
    def name(self) -> str:
        return f"{self.family}@{self.component}:{self.alpha}:{self.beta}"


def _read_assessment(item: dict, text: str) -> Evidence:
    status = EvidenceStatus(item["status"])
    spans = tuple(Span(span["start"], span["end"], span["text"])
                  for span in item.get("spans", []))
    if status == EvidenceStatus.PRESENT and not spans:
        raise ValueError("Present role requires source spans")
    if status != EvidenceStatus.PRESENT and spans:
        raise ValueError("Absent or unknown role cannot have spans")
    for span in spans:
        if not 0 <= span.start < span.end <= len(text) or text[span.start:span.end] != span.text:
            raise ValueError("Role span must match the source text")
    return Evidence(status, spans)


def candidate_grid() -> list[Candidate]:
    """Use the inherited coarse strength grid and the original simplex candidates."""
    components = ("balanced", *COMPONENTS)
    return (
        [Candidate("noise", c, a, 0.0) for c in components for a in STRENGTHS]
        + [Candidate("signal", "balanced", 0.0, b) for b in STRENGTHS]
        + [Candidate(f, c, a, b) for f in ("combined", "carrier")
           for c in components for a in STRENGTHS for b in STRENGTHS]
    )


def load_roles(path: Path, sources: list[Source], annotations: Annotations,
               train_sha256: str = TRAIN_SHA256) -> tuple[Roles, str]:
    """Validate blind signal/carrier assessments and their source-anchored spans."""
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("train_sha256") != train_sha256:
        raise ValueError("Role annotations are not bound to the frozen Train join")
    if payload.get("review_type") not in ("ai", "human"):
        raise ValueError("Declare the role review type as ai or human")
    if (payload.get("blind_to_classifier_predictions") is not True
            or payload.get("blind_to_source_labels") is not True):
        raise ValueError("Role assessments must be blind to source labels and classifier predictions")
    by_id = {source.pair.row_id: source for source in sources}
    roles: Roles = {}
    for row in payload["sources"]:
        rid = row["pair_id"]
        if rid not in by_id or rid in roles:
            raise ValueError("Duplicate or unknown role source")
        text = by_id[rid].pair.original
        assessed = {role: _read_assessment(row[role], text) for role in ("signal", "carrier")}
        roles[rid] = assessed
    if set(roles) != set(by_id):
        raise ValueError("Role IDs do not exactly match the Train join")
    return roles, payload["review_type"]


def load_reference(path: Path, sources: list[Source], train_sha256: str = TRAIN_SHA256) -> tuple[Roles, str]:
    """Load a separately annotated blind reference; never use it for model selection."""
    payload = json.loads(path.read_text(encoding="utf-8"))
    if (payload.get("train_sha256") != train_sha256 or payload.get("review_type") not in ("ai", "human")
            or payload.get("independent_of_role_annotations") is not True
            or payload.get("blind_to_source_labels") is not True
            or payload.get("blind_to_classifier_predictions") is not True):
        raise ValueError("Independent blind reference provenance is required")
    by_id = {source.pair.row_id: source for source in sources}
    references: Roles = {}
    for row in payload["sources"]:
        rid = row["pair_id"]
        if rid not in by_id or rid in references:
            raise ValueError("Duplicate or unknown reference source")
        text = by_id[rid].pair.original
        references[rid] = {role: _read_assessment(row[role], text)
                           for role in ("signal", "noise", "carrier")}
    if set(references) != set(by_id):
        raise ValueError("Reference IDs do not exactly match the Train join")
    return references, payload["review_type"]


def load_blind_evidence(path: Path, sources: list[Source], train_sha256: str = TRAIN_SHA256) -> Annotations:
    """Require the base evidence annotator to be blind to source labels as well."""
    meta = json.loads(path.read_text(encoding="utf-8"))
    if meta.get("blind_to_source_labels") is not True:
        raise ValueError("Narrative evidence must be blind to source labels")
    return load_evidence(path, sources, train_sha256)


def role_matrices(vectorizer, sources: list[Source], annotations: Annotations,
                  roles: Roles) -> tuple[np.ndarray, np.ndarray]:
    """Map reviewed narrative and carrier spans to features, preserving uncertainty."""
    texts = [s.pair.original for s in sources]
    signal_spans, carrier_spans = [], []
    for source in sources:
        rid = source.pair.row_id
        evidence = protected_evidence(source.pair.original, annotations[rid])
        signal, carrier = roles[rid]["signal"], roles[rid]["carrier"]
        signal_spans.append(None if evidence is None or signal.status in
                            (EvidenceStatus.UNKNOWN, EvidenceStatus.UNREVIEWED) else signal.spans)
        carrier_spans.append(None if carrier.status in
                             (EvidenceStatus.UNKNOWN, EvidenceStatus.UNREVIEWED) else carrier.spans)
    return (span_feature_importance(vectorizer, texts, signal_spans),
            span_feature_importance(vectorizer, texts, carrier_spans))


def validate_signal_protection(signal: np.ndarray, importance: np.ndarray) -> None:
    """Require every Signal feature to be protected, allowing spans across facets.

    Character-span containment is too strict for a representation assembled from
    several narrative facets. The safety condition belongs at the feature level,
    which is also where the weighting algorithm operates.
    """
    signal = np.asarray(signal, dtype=float)
    importance = np.asarray(importance, dtype=float)
    if signal.shape != importance.shape or signal.ndim != 2:
        raise ValueError("Signal and protection matrices must be aligned 2-D arrays")
    if np.any(np.nan_to_num(signal, nan=0.0) > importance):
        raise ValueError("Signal features must be covered by narrative protection")


def matched_random_weights(weights: np.ndarray, importance: np.ndarray, x: np.ndarray,
                           carrier: np.ndarray | None, seed: int) -> np.ndarray:
    """Permute signed changes within protected/unprotected strata, preserving their sums."""
    if weights.shape != importance.shape or weights.shape != x.shape:
        raise ValueError("Weights, protection and features must be aligned")
    if carrier is not None and carrier.shape != x.shape:
        raise ValueError("Carrier must align with features")
    rng = np.random.default_rng(seed)
    random_weights = np.ones_like(weights)
    delta = (weights - 1.0) * (x != 0)
    for i in range(len(x)):
        negative = (x[i] != 0) & (importance[i] == 0)
        if carrier is not None:
            negative &= carrier[i] == 0
        positive = (x[i] != 0) & (importance[i] == 1)
        if np.any(delta[i, negative] > 1e-12) or np.any(delta[i, positive] < -1e-12):
            raise ValueError("Signal and noise conflict with the protection strata")
        if np.any(delta[i, ~(negative | positive)] != 0):
            raise ValueError("Unexpected change outside eligible random-control strata")
        for eligible in (negative, positive):
            positions = np.flatnonzero(eligible)
            random_weights[i, positions] += rng.permutation(delta[i, positions])
    return random_weights


def _component_weights(component: str) -> dict[str, float]:
    if component == "balanced":
        return {name: 1.0 for name in COMPONENTS}
    if component not in COMPONENTS:
        raise ValueError("Unknown noise component")
    return {name: float(name == component) for name in COMPONENTS}


def representation_diagnostics(original: np.ndarray, factor: np.ndarray) -> dict[str, float]:
    """Count changes to present features and compare L2 distances before and after normalization."""
    if original.ndim != 2 or original.shape != factor.shape:
        raise ValueError("Original representation and factors must be aligned matrices")
    if not np.isfinite(original).all() or not np.isfinite(factor).all():
        raise ValueError("Representation and factors must be finite")
    present = original != 0
    weighted = original * factor
    raw_distance = np.linalg.norm(weighted - original, axis=1)
    normalized_distance = np.linalg.norm(normalize(weighted) - normalize(original), axis=1)
    return {
        "attenuated_features": float((present & (factor < 1)).sum()),
        "enhanced_features": float((present & (factor > 1)).sum()),
        "unchanged_features": float((present & (factor == 1)).sum()),
        "raw_distance_sum": float(raw_distance.sum()),
        "normalized_distance_sum": float(normalized_distance.sum()),
        "normalization_reduced_distance_sources": float((normalized_distance < raw_distance).sum()),
    }


def _partition_predictions(
    fit: list[Source], held: list[Source], annotations: Annotations, roles: Roles,
    probes: dict[str, tuple[np.ndarray, np.ndarray]] | None = None,
    requested_probes: set[str] | None = None,
    diagnostics: dict[str, dict[str, float]] | None = None,
    *, shared_author_probe: bool = False,
    reference: Roles | None = None,
    reference_features: dict[str, np.ndarray] | None = None,
    changed_sources: dict[str, set[str]] | None = None,
) -> dict[str, np.ndarray]:
    if not shared_author_probe and {s.pair.author for s in fit} & {s.pair.author for s in held}:
        raise ValueError("Classification folds must be author-disjoint")
    train, test = _text_set(fit), _text_set(held)
    state = build_state(train, seed=SEED)
    held_x = state.vectorizer.transform(test.original).toarray()
    components = {name: state.components[name] for name in COMPONENTS if name != "structure"}
    components["structure"] = structural_association((state.X > 0).astype(int),
                                                       np.stack([s.mask for s in fit]))
    importance_train = evidence_importance(state.vectorizer, train.original,
                                           [annotations[s.pair.row_id] for s in fit])
    importance_held = evidence_importance(state.vectorizer, test.original,
                                          [annotations[s.pair.row_id] for s in held])
    signal_train, carrier_train = role_matrices(state.vectorizer, fit, annotations, roles)
    signal_held, carrier_held = role_matrices(state.vectorizer, held, annotations, roles)
    if reference is not None and reference_features is not None:
        reference_features["original"] = held_x
        reference_features["estimated_signal"] = signal_held
        reference_features["estimated_carrier"] = carrier_held
        for role in ("signal", "noise", "carrier"):
            spans = [None if reference[s.pair.row_id][role].status in
                     (EvidenceStatus.UNKNOWN, EvidenceStatus.UNREVIEWED)
                     else reference[s.pair.row_id][role].spans for s in held]
            reference_features[role] = span_feature_importance(state.vectorizer, test.original, spans)
    for signal, importance in ((signal_train, importance_train), (signal_held, importance_held)):
        validate_signal_protection(signal, importance)

    previous = split_predictions(fit, held, annotations, shared_author_probe=shared_author_probe)
    predictions = {name: value for name, value in previous.items()
                   if name in ("Original", "Few-Shot") or name.startswith(("V1:", "V2:", "V3:"))}
    soft_train, soft_held = _vectorize([s.soft for s in fit], [s.soft for s in held])
    predictions["Fixed Template Soft"] = p_right(fit_lr(soft_train, state.y, seed=SEED), soft_held, state.prior)
    if probes is not None and requested_probes is not None and "Original" in requested_probes:
        probes["Original"] = (state.X, held_x)
    baseline_model = fit_lr(state.X, state.y, seed=SEED) if diagnostics is not None else None
    for candidate in candidate_grid():
        weights = _component_weights(candidate.component)
        noise_train = contextual_noise(components, state.reliability, importance_train, weights)
        noise_held = contextual_noise(components, state.reliability, importance_held, weights)
        carrier = candidate.family == "carrier"
        if candidate.family == "noise":
            train_factor = attenuation(noise_train, candidate.alpha)
            held_factor = attenuation(noise_held, candidate.alpha)
        else:
            train_factor = signal_noise_weights(noise_train, signal_train, candidate.alpha, candidate.beta,
                                                carrier_train if carrier else None)
            held_factor = signal_noise_weights(noise_held, signal_held, candidate.alpha, candidate.beta,
                                               carrier_held if carrier else None)
        random_name = candidate.name.replace(candidate.family + "@", "random_" + candidate.family + "@", 1)
        variants = [
            (candidate.name, train_factor, held_factor),
            (random_name,
             matched_random_weights(train_factor, importance_train, state.X,
                                    carrier_train if carrier else None, SEED),
             matched_random_weights(held_factor, importance_held, held_x,
                                    carrier_held if carrier else None, SEED + 1)),
        ]
        for name, factor_fit, factor_held in variants:
            x_fit, x_held = state.X * factor_fit, held_x * factor_held
            model = fit_lr(x_fit, state.y, seed=SEED)
            predictions[name] = p_right(model, x_held, state.prior)
            if probes is not None and requested_probes is not None and name in requested_probes:
                probes[name] = (x_fit, x_held)
            if diagnostics is not None and (requested_probes is None or name in requested_probes):
                delta = (factor_held - 1.0) * (held_x != 0)
                active = held_x != 0
                if changed_sources is not None:
                    changed_sources[name] = {
                        source.pair.row_id for source, changed in
                        zip(held, np.any(delta != 0, axis=1), strict=True) if changed
                    }
                diagnostics[name] = {"active": float((held_x != 0).sum()),
                                     "increase": float(np.maximum(delta, 0).sum()),
                                     "decrease": float(np.maximum(-delta, 0).sum()),
                                     "sources": float(len(held)),
                                     "changed": float(np.any(delta != 0, axis=1).sum()),
                                     "signal_unknown_sources": float(np.isnan(signal_held).all(axis=1).sum()),
                                     "carrier_unknown_sources": float(np.isnan(carrier_held).all(axis=1).sum()),
                                     "known_signal_features": float((active & (signal_held == 1)).sum()),
                                     "attenuated_known_signal_features": float(
                                         (active & (signal_held == 1) & (factor_held < 1)).sum()),
                                     "known_carrier_features": float((active & (carrier_held == 1)).sum()),
                                     "attenuated_known_carrier_features": float(
                                         (active & (carrier_held == 1) & (factor_held < 1)).sum()),
                                     "attenuated_protected_features": float(
                                         (active & (importance_held == 1) & (factor_held < 1)).sum())}
                diagnostics[name].update(representation_diagnostics(held_x, factor_held))
                baseline_probabilities = p_right(baseline_model, held_x, state.prior)
                diagnostics[name]["probability_shift_no_refit"] = float(np.abs(
                    p_right(baseline_model, x_held, state.prior) - baseline_probabilities
                ).sum())
                diagnostics[name]["probability_shift_after_refit"] = float(
                    np.abs(predictions[name] - baseline_probabilities).sum()
                )
                if baseline_model is not None and model is not None:
                    baseline_coefficient = baseline_model.coef_[0]
                    baseline_norm = float(np.linalg.norm(baseline_coefficient))
                    if baseline_norm > 0:
                        difference = np.linalg.norm(
                            factor_held * model.coef_[0] - baseline_coefficient, axis=1
                        ) / baseline_norm
                        diagnostics[name]["relative_coefficient_difference_sum"] = float(difference.sum())
                        diagnostics[name]["relative_coefficient_difference_sources"] = float(len(held))
                if name == candidate.name and candidate.family in ("signal", "combined", "carrier"):
                    known = ~np.isnan(signal_held)
                    no_signal = np.where(known, 0.0, np.nan)
                    broad_signal = np.where(known, importance_held, np.nan)
                    no_signal_factor = signal_noise_weights(
                        noise_held, no_signal, candidate.alpha, candidate.beta,
                        carrier_held if carrier else None,
                    )
                    broad_signal_factor = signal_noise_weights(
                        noise_held, broad_signal, candidate.alpha, candidate.beta,
                        carrier_held if carrier else None,
                    )
                    active = held_x != 0
                    diagnostics[name]["signal_omission_change"] = float(
                        (np.abs(held_factor - no_signal_factor) * active).sum()
                    )
                    diagnostics[name]["signal_promotion_change"] = float(
                        (np.abs(held_factor - broad_signal_factor) * active).sum()
                    )
                    if carrier:
                        no_carrier_fit = signal_noise_weights(
                            noise_train, signal_train, candidate.alpha, candidate.beta
                        )
                        no_carrier_held = signal_noise_weights(
                            noise_held, signal_held, candidate.alpha, candidate.beta
                        )
                        floor_changed = active & (carrier_held == 1) & (no_carrier_held < 1) & (held_factor > no_carrier_held)
                        diagnostics[name]["carrier_floor_protected_features"] = float(floor_changed.sum())
                        diagnostics[name]["carrier_changed_features"] = float(
                            (active & (held_factor != no_carrier_held)).sum()
                        )
                        no_carrier_model = fit_lr(state.X * no_carrier_fit, state.y, seed=SEED)
                        no_carrier_probabilities = p_right(
                            no_carrier_model, held_x * no_carrier_held, state.prior
                        )
                        diagnostics[name]["carrier_probability_shift"] = float(
                            np.abs(predictions[name] - no_carrier_probabilities).sum()
                        )
                        omitted_carrier = np.where(np.isnan(carrier_held), np.nan, 0.0)
                        carrier_factor = signal_noise_weights(
                            noise_held, signal_held, candidate.alpha, candidate.beta, omitted_carrier
                        )
                        diagnostics[name]["carrier_omission_change"] = float(
                            (np.abs(held_factor - carrier_factor) * active).sum()
                        )
    return predictions


def _family(name: str) -> str:
    return name.split("@", 1)[0].split(":", 1)[0]


def select(folds: list[tuple[list[Source], list[Source]]],
           annotations: Annotations, roles: Roles) -> dict[str, str]:
    """Select each arm in inner folds; random controls inherit the corresponding choice."""
    labels: list[int] = []
    values: dict[str, list[float]] = defaultdict(list)
    for fit, held in folds:
        labels.extend(int(s.pair.label == "Right-wing") for s in held)
        for name, prediction in _partition_predictions(fit, held, annotations, roles).items():
            if not name.startswith("random_"):
                values[name].extend(prediction)
    if not labels:
        raise ValueError("No valid inner folds")
    ranking = {}
    for name, prediction in values.items():
        result = classification_metrics(np.asarray(labels), np.asarray(prediction))
        if "@" in name:
            _, a, b = name.rsplit(":", 2)
            strength = float(a) + float(b)
        elif ":" in name:
            strength = float(name.rsplit(":", 1)[1])
        else:
            strength = 0.0
        ranking[name] = (round(result["macro_f1"], 12), -result["brier"], -strength)
    selected = {family: max((name for name in ranking if _family(name) == family), key=ranking.get)
                for family in dict.fromkeys(_family(name) for name in ranking)}
    for family in FAMILIES:
        selected["random_" + family] = selected[family].replace(family + "@", "random_" + family + "@", 1)
    return selected


def reference_totals(original: np.ndarray, transformed: np.ndarray,
                     reference: dict[str, np.ndarray]) -> dict[str, float]:
    """Accumulate independent reference agreement and held-representation energies."""
    present = original != 0
    signal, noise, carrier = (reference[k] for k in ("signal", "noise", "carrier"))
    estimated_signal, estimated_carrier = (reference[k] for k in ("estimated_signal", "estimated_carrier"))
    weights = np.divide(transformed, original, out=np.ones_like(original, dtype=float), where=present)
    known_pair = present & ~np.isnan(signal) & ~np.isnan(noise)
    ref_signal = known_pair & (signal == 1) & (noise == 0)
    ref_noise = known_pair & (noise == 1) & (signal == 0)
    energy = transformed ** 2
    totals: dict[str, float] = {
        "signal_energy": float(energy[ref_signal].sum()),
        "noise_energy": float(energy[ref_noise].sum()),
        "signal_energy_features": float(ref_signal.sum()),
        "noise_energy_features": float(ref_noise.sum()),
        "unknown_or_overlap_features": float((present & (~known_pair | ((signal == 1) & (noise == 1)))).sum()),
        "reference_signal_features": float((present & (signal == 1)).sum()),
        "reference_signal_attenuated": float((present & (signal == 1) & (weights < 1)).sum()),
        "reference_carrier_features": float((present & (carrier == 1)).sum()),
        "reference_carrier_attenuated": float((present & (carrier == 1) & (weights < 1)).sum()),
        "reference_noise_features": float((present & (noise == 1)).sum()),
        "reference_noise_amplified": float((present & (noise == 1) & (weights > 1)).sum()),
    }
    for role, expected, estimated in (("signal", signal, estimated_signal),
                                      ("carrier", carrier, estimated_carrier)):
        valid = present & ~np.isnan(expected) & ~np.isnan(estimated)
        totals[role + "_tp"] = float((valid & (expected == 1) & (estimated == 1)).sum())
        totals[role + "_fp"] = float((valid & (expected == 0) & (estimated == 1)).sum())
        totals[role + "_fn"] = float((valid & (expected == 1) & (estimated == 0)).sum())
        totals[role + "_unknown"] = float((present & ~valid).sum())
    return totals


def author_probe(sources: list[Source], annotations: Annotations, roles: Roles) -> dict:
    """Measure author recovery and representation dispersion on shared-author held texts."""
    authors = np.asarray([s.pair.author for s in sources])
    _, counts = np.unique(authors, return_counts=True)
    if len(counts) < 2 or np.any(counts < 2):
        return {"status": "unavailable", "reason": "At least two sources per author are required."}
    splitter = StratifiedKFold(n_splits=2, shuffle=True, random_state=SEED)
    actual: list[str] = []
    predicted: dict[str, list[str]] = defaultdict(list)
    between: dict[str, list[float]] = defaultdict(list)
    within: dict[str, list[float]] = defaultdict(list)
    for fit_idx, held_idx in splitter.split(np.zeros(len(sources)), authors):
        fit = [sources[i] for i in fit_idx]
        held = [sources[i] for i in held_idx]
        try:
            inner = _source_folds(fit)
        except ValueError as exc:
            return {"status": "unavailable", "reason": f"Author-probe inner folds: {exc}"}
        selected = select(inner, annotations, roles)
        requested = {selected[family] for family in PROBE_FAMILIES}
        probes: dict[str, tuple[np.ndarray, np.ndarray]] = {}
        _partition_predictions(fit, held, annotations, roles, probes, requested, shared_author_probe=True)
        fit_authors = np.asarray([s.pair.author for s in fit])
        held_authors = np.asarray([s.pair.author for s in held])
        actual.extend(held_authors.tolist())
        for family in PROBE_FAMILIES:
            train_x, held_x = probes[selected[family]]
            _, guesses = _author_classifier(train_x, held_x, fit_authors, held_authors)
            predicted[family].extend(guesses.tolist())
            overall = held_x.mean(axis=0)
            centres = np.stack([held_x[held_authors == author].mean(axis=0)
                                for author in np.unique(held_authors)])
            between[family].append(float(np.mean(np.sum((centres - overall) ** 2, axis=1))))
            if all(np.sum(held_authors == author) >= 2 for author in np.unique(held_authors)):
                within[family].append(float(np.mean([
                    np.mean(np.sum((held_x[held_authors == author] - centre) ** 2, axis=1))
                    for author, centre in zip(np.unique(held_authors), centres, strict=True)
                ])))
    metrics = {}
    for family, guesses in predicted.items():
        metrics[family] = {
            "accuracy": float(accuracy_score(actual, guesses)),
            "macro_f1": float(f1_score(actual, guesses, average="macro", zero_division=0)),
            "mean_between_author_centroid_dispersion": float(np.mean(between[family])),
            "mean_within_author_dispersion": float(np.mean(within[family])) if within[family] else None,
            "within_author_folds": len(within[family]),
        }
    return {"status": "completed", "protocol": "two stratified closed-set author folds", "metrics": metrics}


def paired_author_bootstrap(
    y: np.ndarray, probabilities: dict[str, np.ndarray], authors: np.ndarray,
    samples: int = 2000, seed: int = SEED,
) -> dict[str, dict[str, dict[str, float]]]:
    """Describe paired pooled Macro-F1 differences using author-cluster resampling.

    This holds the fitted out-of-fold predictions fixed; it does not refit
    models or remove dependence between overlapping training folds.
    """
    groups, author_index = np.unique(authors, return_inverse=True)
    if len(groups) < 2:
        raise ValueError("Author bootstrap requires at least two authors")
    draws = np.random.default_rng(seed).integers(0, len(groups), size=(samples, len(groups)))
    scores = {}
    for family, probability in probabilities.items():
        predicted = probability >= 0.5
        counts = np.stack([
            np.bincount(author_index, weights=(y == actual) & (predicted == prediction),
                        minlength=len(groups))
            for actual, prediction in ((0, 0), (0, 1), (1, 0), (1, 1))
        ], axis=1)
        tn, fp, fn, tp = counts[draws].sum(axis=1).T
        denominators = np.stack((2 * tn + fp + fn, 2 * tp + fp + fn), axis=1)
        numerators = np.stack((2 * tn, 2 * tp), axis=1)
        values = np.divide(numerators, denominators, out=np.zeros_like(numerators), where=denominators > 0)
        scores[family] = values.sum(axis=1) / (denominators > 0).sum(axis=1)
    comparisons: dict[str, dict[str, dict[str, float]]] = {}
    for family in FAMILIES:
        comparisons[family] = {}
        for reference in ("Original", "random_" + family):
            low, high = np.quantile(scores[family] - scores[reference], (0.025, 0.975))
            comparisons[family][reference] = {"lower_95": float(low), "upper_95": float(high)}
    return comparisons


def evaluate(sources: list[Source], annotations: Annotations, roles: Roles,
             reference: Roles | None = None) -> dict:
    """Evaluate every arm on identical nested author-held-out Train folds."""
    pooled: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    labels: dict[str, int] = {}
    fold_auc: dict[str, list[float]] = defaultdict(list)
    totals: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    reference_sums: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    selected_parameters: dict[str, list[tuple[str, float, float]]] = defaultdict(list)
    mask_predictions: dict[str, dict[str, list[np.ndarray]]] = defaultdict(lambda: defaultdict(list))
    masks: dict[str, np.ndarray] = {}
    changed_ids: dict[str, set[str]] = defaultdict(set)
    folds = _source_folds(sources)
    for fit, held in folds:
        selected = select(_source_folds(fit), annotations, roles)
        diagnostics: dict[str, dict[str, float]] = {}
        probes: dict[str, tuple[np.ndarray, np.ndarray]] = {}
        requested = {selected[family] for family in PROBE_FAMILIES}
        reference_features: dict[str, np.ndarray] = {}
        fold_changes: dict[str, set[str]] = {}
        if reference is None:
            predictions = _partition_predictions(
                fit, held, annotations, roles, probes, requested, diagnostics, changed_sources=fold_changes
            )
        else:
            predictions = _partition_predictions(fit, held, annotations, roles, probes, requested, diagnostics,
                                                 reference=reference, reference_features=reference_features,
                                                 changed_sources=fold_changes)
        masks_fit = np.stack([s.mask for s in fit])
        for family in PROBE_FAMILIES:
            x_fit, x_held = probes[selected[family]]
            if reference is not None:
                for key, value in reference_totals(reference_features["original"], x_held, reference_features).items():
                    reference_sums[family][key] += value
            estimates = _mask_predictions(x_fit, x_held, masks_fit, masks_fit.shape[1])
            for source, prediction in zip(held, estimates, strict=True):
                masks[source.pair.row_id] = source.mask
                mask_predictions[family][source.pair.row_id].append(prediction)
        y = np.asarray([int(s.pair.label == "Right-wing") for s in held])
        for family, candidate in selected.items():
            changed_ids[family].update(fold_changes.get(candidate, set()))
            probabilities = predictions[candidate]
            if "@" in candidate:
                head, alpha, beta = candidate.rsplit(":", 2)
                selected_parameters[family].append((head.split("@", 1)[1], float(alpha), float(beta)))
            fold_auc[family].append(float(roc_auc_score(y, probabilities)))
            for key, value in diagnostics.get(candidate, {}).items():
                totals[family][key] += value
            for source, label, probability in zip(held, y, probabilities, strict=True):
                labels[source.pair.row_id] = int(label)
                pooled[family][source.pair.row_id].append(float(probability))
    ids = sorted(labels)
    y = np.asarray([labels[rid] for rid in ids])
    average = {family: np.asarray([np.mean(rows[rid]) for rid in ids]) for family, rows in pooled.items()}
    metrics = {}
    for family, probability in average.items():
        metrics[family] = classification_metrics(y, probability)
        metrics[family]["ece_5_bins"] = _ece(y, probability)
        metrics[family]["mean_fold_auc"] = float(np.mean(fold_auc[family]))
        metrics[family].update(fixed_broken(y, probability, average["Original"]))
        if family in totals:
            d = totals[family]
            metrics[family].update({
                "mean_increase_per_present_feature": d["increase"] / d["active"] if d["active"] else None,
                "mean_decrease_per_present_feature": d["decrease"] / d["active"] if d["active"] else None,
                "changed_source_fold_fraction": d["changed"] / d["sources"],
                "signal_unknown_source_fold_fraction": d["signal_unknown_sources"] / d["sources"],
                "carrier_unknown_source_fold_fraction": d["carrier_unknown_sources"] / d["sources"],
                "attenuated_present_features": int(d["attenuated_features"]),
                "enhanced_present_features": int(d["enhanced_features"]),
                "unchanged_present_features": int(d["unchanged_features"]),
                "changed_unique_sources": len(changed_ids[family]),
                "known_signal_present_features": int(d["known_signal_features"]),
                "attenuated_known_signal_present_features": int(d["attenuated_known_signal_features"]),
                "known_carrier_present_features": int(d["known_carrier_features"]),
                "attenuated_known_carrier_present_features": int(d["attenuated_known_carrier_features"]),
                "attenuated_protected_present_features": int(d["attenuated_protected_features"]),
                "mean_raw_representation_distance": d["raw_distance_sum"] / d["sources"],
                "mean_l2_normalized_representation_distance": d["normalized_distance_sum"] / d["sources"],
                "normalization_reduced_distance_source_fraction": (
                    d["normalization_reduced_distance_sources"] / d["sources"]
                ),
                "mean_probability_shift_no_refit": d["probability_shift_no_refit"] / d["sources"],
                "mean_probability_shift_after_refit": d["probability_shift_after_refit"] / d["sources"],
                "relative_effective_coefficient_l2_change": (
                    d["relative_coefficient_difference_sum"] / d["relative_coefficient_difference_sources"]
                    if d["relative_coefficient_difference_sources"] else None
                ),
            })
            if family == "carrier":
                metrics[family].update({
                    "carrier_floor_protected_present_features": int(d["carrier_floor_protected_features"]),
                    "carrier_changed_present_features": int(d["carrier_changed_features"]),
                    "mean_carrier_probability_shift": d["carrier_probability_shift"] / d["sources"],
                })
            for key in ("signal_omission_change", "signal_promotion_change", "carrier_omission_change"):
                if key in d:
                    metrics[family][key + "_per_present_feature"] = d[key] / d["active"] if d["active"] else None
        if family in selected_parameters:
            choices = selected_parameters[family]
            metrics[family]["selection_counts"] = {
                "component": dict(Counter(c for c, _, _ in choices)),
                "alpha": dict(Counter(str(a) for _, a, _ in choices)),
                "beta": dict(Counter(str(b) for _, _, b in choices)),
            }
    active_subgroups = {}
    for family in (*FAMILIES, *(f"random_{family}" for family in FAMILIES)):
        selected_rows = np.asarray([rid in changed_ids[family] for rid in ids])
        if not selected_rows.any():
            active_subgroups[family] = {"n": 0}
            continue
        active_y = y[selected_rows]
        active_subgroups[family] = {
            "n": int(selected_rows.sum()),
            "method": classification_metrics(active_y, average[family][selected_rows]),
            "Original_same_sources": classification_metrics(active_y, average["Original"][selected_rows]),
        }
        for result in (active_subgroups[family]["method"], active_subgroups[family]["Original_same_sources"]):
            if not np.isfinite(result["roc_auc"]):
                result["roc_auc"] = None
    source_by_id = {source.pair.row_id: source for source in sources}
    authors = np.asarray([source_by_id[rid].pair.author for rid in ids])
    paired_uncertainty = paired_author_bootstrap(y, average, authors)
    fold_auc_comparisons = {}
    for family in FAMILIES:
        fold_auc_comparisons[family] = {}
        for baseline in ("Original", "random_" + family):
            differences = np.asarray(fold_auc[family]) - np.asarray(fold_auc[baseline])
            fold_auc_comparisons[family][baseline] = {
                "mean_difference": float(np.mean(differences)),
                "median_difference": float(np.median(differences)),
                "folds_higher": int((differences > 0).sum()),
                "folds_lower": int((differences < 0).sum()),
                "folds_equal": int((differences == 0).sum()),
            }
    mask_recovery = {}
    for family, rows in mask_predictions.items():
        actual = np.stack([masks[rid] for rid in ids])
        predicted_mask = np.stack([np.mean(rows[rid], axis=0) for rid in ids])
        aucs = [float(roc_auc_score(actual[:, j], predicted_mask[:, j]))
                for j in range(actual.shape[1]) if len(np.unique(actual[:, j])) == 2]
        mask_recovery[family] = {"macro_field_auc": float(np.mean(aucs)) if aucs else None,
                                 "fields_with_auc": len(aucs)}
    reference_metrics = {}
    for family, counts in reference_sums.items():
        metrics_for_family = dict(counts)
        metrics_for_family["annotation_dependent_energy_ratio"] = (
            counts["signal_energy"] / counts["noise_energy"]
            if counts["signal_energy_features"] and counts["noise_energy_features"] and counts["noise_energy"] > 0
            else None
        )
        reference_metrics[family] = metrics_for_family
    return {
        "experiment_id": "EXP-SIGNAL-TRAIN-001", "scope": "verified Train only", "outer_folds": len(folds),
        "seed": SEED, "train_sha256": TRAIN_SHA256, "metrics": metrics, "mask_recovery": mask_recovery,
        "closed_set_author_probe": author_probe(sources, annotations, roles),
        "fully_protected_unique_sources": sum(
            protected_evidence(source.pair.original, annotations[source.pair.row_id]) is None
            for source in sources
        ),
        "active_subgroups": active_subgroups,
        "paired_uncertainty": {
            "method": "2000 paired author-cluster bootstrap draws of fixed pooled-source predictions",
            "seed": SEED, "macro_f1_difference_percentile_95": paired_uncertainty,
            "mean_fold_auc_paired_differences": fold_auc_comparisons,
        },
        "reference_feature_audit": reference_metrics if reference is not None else None,
        "software": {"python": platform.python_version(), "numpy": np.__version__,
                     "scipy": scipy.__version__, "scikit_learn": sklearn.__version__},
        "unavailable": {
            "narrative_preservation": "Feature-span alignment does not replace independent multifacet review.",
            **({"reference_feature_audit": "Requires independent blinded reference annotations."}
               if reference is None else {}),
        },
        "limitations": [
            "No text is rewritten; unchanged text does not establish representation-level preservation.",
            "Blindness and review provenance are declarations, not independently verified.",
            "Carrier is an annotation-based constraint, not an independently validated measurement.",
            "Author recovery and dispersion are closed-set and not unseen-author generalization.",
            "Representation dispersion mixes style, narrative, topic and other differences.",
            "V1-V3 internal out-of-fold statistics share fit-set vocabulary and IDF.",
            "Random controls match signed changes among present protected and unprotected features.",
            "Role perturbations measure representation-factor sensitivity, not actual annotation-error rates.",
            "Reference provenance and independence are declarations; feature-token agreement is not semantic validation.",
            "Active subgroups are selected by observed intervention and are not unbiased generalization estimates.",
            "Author bootstrap conditions on fitted predictions; overlapping training folds remain dependent.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--roles", type=Path, required=True)
    parser.add_argument("--reference", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    if args.out.resolve().is_relative_to(root):
        raise ValueError("Output must be outside the repository")
    if args.out.exists():
        raise FileExistsError("Output already exists")
    sources = load_verified_sources(args.train, args.manifest)
    train_sha256 = digest(args.train)
    annotations = load_blind_evidence(args.evidence, sources, train_sha256)
    roles, review_type = load_roles(args.roles, sources, annotations, train_sha256)
    reference, reference_type = (load_reference(args.reference, sources, train_sha256)
                                 if args.reference else (None, None))
    result = evaluate(sources, annotations, roles, reference)
    result["train_sha256"] = train_sha256
    result["declared_role_review_type"] = review_type
    result["declared_evidence_review_type"] = json.loads(
        args.evidence.read_text(encoding="utf-8")
    )["review_type"]
    result["declared_reference_review_type"] = reference_type
    with args.out.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print("Aggregate result written to the requested private location.")


if __name__ == "__main__":
    main()
