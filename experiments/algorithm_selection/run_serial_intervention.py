"""Predeclared serial-vs-parallel weighting study on verified Train only.

Row-level texts, labels, authors, predictions, and masks are never written to
public outputs. This intervention changes feature weights, not source text.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import scipy
import sklearn
from scipy.stats import rankdata
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.feature_selection import mutual_info_classif
from sklearn.metrics import accuracy_score, f1_score, roc_auc_score
from sklearn.model_selection import StratifiedKFold

from experiments.algorithm_selection.prepare_recovered_train import CONVERTED_TRAIN_SHA256
from experiments.algorithm_selection.run_contextual import _source_folds, load_verified_sources
from experiments.algorithm_selection.run_nested import Source, digest
from experiments.algorithm_selection.run_signal import (
    load_blind_evidence, load_roles, role_matrices,
)
from neutralization.evaluation.metrics import classification_metrics
from neutralization.models.linear import fit_lr, p_right
from neutralization.noise_detection.contextual_noise import evidence_importance, structural_association

SEED = 7
ALPHA = 0.5
BETA = 1.0
COMPONENT_ORDER = ("author_cond", "pair", "unstable", "error", "structure")
CANONICAL = COMPONENT_ORDER
REVERSE = tuple(reversed(COMPONENT_ORDER))
EPS = 1e-12


def _rank(values: np.ndarray) -> np.ndarray:
    return rankdata(values, method="average") / len(values)


def _mi(values: np.ndarray, target: np.ndarray) -> np.ndarray:
    return mutual_info_classif(values, target, discrete_features=True, random_state=0)


def estimate_invariant_components(x: np.ndarray, x_rewrite: np.ndarray, y: np.ndarray,
                                  authors: np.ndarray, field_mask: np.ndarray) -> tuple[dict[str, np.ndarray], np.ndarray]:
    """Recompute presence-defined scores, invariant to strictly positive scaling."""
    if x.ndim != 2 or x_rewrite.shape != x.shape:
        raise ValueError("Original/rewrite fit matrices must align")
    if len(y) != len(x) or len(authors) != len(x) or field_mask.shape[0] != len(x):
        raise ValueError("Fit labels, authors, and structural mask must align")
    present = x > 0
    rewrite_present = x_rewrite > 0
    author_codes = np.unique(authors, return_inverse=True)[1]

    author_cond_raw = np.zeros(x.shape[1])
    for label in np.unique(y):
        selected = y == label
        if len(np.unique(author_codes[selected])) > 1:
            author_cond_raw += selected.mean() * _mi(present[selected].astype(float), author_codes[selected])

    pair_raw = np.abs(present.astype(float) - rewrite_present.astype(float)).mean(axis=0)
    reliability = present.sum(axis=0) / (present.sum(axis=0) + 3.0)

    structure = structural_association(present.astype(int), field_mask)
    return {"author_cond": _rank(author_cond_raw),
            "pair": _rank(pair_raw), "structure": structure}, reliability


def estimate_model_sensitive_components(x: np.ndarray, y: np.ndarray,
                                        authors: np.ndarray) -> dict[str, np.ndarray]:
    """Recompute both classifier-dependent scores from one fit-only LOAO pass."""
    # These scores require leave-one-author-out predictions on the current fit.
    oof = np.zeros(len(x), dtype=float)
    row_coef = np.zeros_like(x)
    votes: list[np.ndarray] = []
    for author in np.unique(authors):
        held = authors == author
        fit = ~held
        model = fit_lr(x[fit], y[fit], C=1.0, seed=SEED)
        oof[held] = p_right(model, x[held], float(y[fit].mean()))
        if model is not None:
            row_coef[held] = model.coef_[0]
            votes.append(np.sign(model.coef_[0]))
    vote_matrix = np.asarray(votes) if votes else np.zeros((1, x.shape[1]))
    stability = (vote_matrix == np.sign(vote_matrix.sum(axis=0))).mean(axis=0)
    predicted = (oof >= 0.5).astype(int)
    wrong = predicted != y
    direction = np.where(predicted == 1, 1.0, -1.0)[:, None]
    push = np.clip(x * row_coef * direction, 0, None)
    error_raw = push[wrong].sum(axis=0) / max(int(wrong.sum()), 1)

    return {"unstable": _rank(1.0 - stability), "error": _rank(error_raw)}


def estimate_model_sensitive_component(x: np.ndarray, y: np.ndarray, authors: np.ndarray,
                                       component: str) -> np.ndarray:
    """Return the active classifier-dependent score from current fit authors only."""
    if component not in ("unstable", "error"):
        raise ValueError("Only unstable and error depend on refitted classifier outputs")
    return estimate_model_sensitive_components(x, y, authors)[component]


def estimate_components(x: np.ndarray, x_rewrite: np.ndarray, y: np.ndarray,
                        authors: np.ndarray, field_mask: np.ndarray) -> tuple[dict[str, np.ndarray], np.ndarray]:
    """Compute all five frozen components for parallel and fixed-score references."""
    scores, reliability = estimate_invariant_components(x, x_rewrite, y, authors, field_mask)
    scores.update(estimate_model_sensitive_components(x, y, authors))
    return scores, reliability


def _status_carrier(carrier: np.ndarray) -> np.ndarray:
    """Encode absent/present/unknown as 0/1/2; unknown is fail-closed."""
    return np.where(np.isnan(carrier), 2, (carrier >= 0.5).astype(int))


def component_factor(score: np.ndarray, reliability: np.ndarray, p_mask: np.ndarray,
                     alpha: float, carrier_status: np.ndarray | None = None,
                     carrier_guard: bool = False) -> np.ndarray:
    """Apply one serial Noise stage with frozen source-anchored safety masks."""
    if p_mask.ndim != 2 or p_mask.shape[1] != len(score):
        raise ValueError("Protection mask must align with feature scores")
    eligible = p_mask < 0.5
    if carrier_guard:
        if carrier_status is None or carrier_status.shape != p_mask.shape:
            raise ValueError("Carrier status is required and must align under the guard")
        eligible &= carrier_status == 0
    decrement = alpha * reliability[None, :] * score[None, :] / 5.0
    return np.where(eligible, 1.0 - decrement, 1.0)


def signal_factor(signal: np.ndarray, beta: float) -> np.ndarray:
    """Boost reviewed Signal only; Unknown/Unreviewed is unchanged."""
    known_signal = np.nan_to_num(signal, nan=0.0)
    return 1.0 + beta * known_signal


def _matched_factor(base: np.ndarray, factor: np.ndarray, p_mask: np.ndarray,
                    carrier_status: np.ndarray | None, seed: int) -> np.ndarray:
    """Permute exact signed factor changes within each source and frozen strata."""
    if base.shape != factor.shape or base.shape != p_mask.shape:
        raise ValueError("Random-control matrices must align")
    if carrier_status is not None and carrier_status.shape != base.shape:
        raise ValueError("Carrier status must align")
    rng = np.random.default_rng(seed)
    output = np.ones_like(factor)
    delta = factor - 1.0
    for row in range(len(base)):
        present = base[row] != 0
        if carrier_status is None:
            strata = [p_mask[row] < 0.5, p_mask[row] >= 0.5]
        else:
            strata = [((p_mask[row] < 0.5) == unprotected) & (carrier_status[row] == status)
                      for unprotected in (True, False) for status in (0, 1, 2)]
        seen: set[int] = set()
        for eligible in strata:
            indices = np.flatnonzero(present & eligible)
            if not len(indices):
                continue
            if any(int(index) in seen for index in indices):
                continue
            seen.update(map(int, indices))
            output[row, indices] += rng.permutation(delta[row, indices])
        if seen != set(np.flatnonzero(present)):
            raise ValueError("Random control failed to cover all present features")
    if np.any(output <= 0):
        raise ValueError("Matched random factors must remain positive")
    return output


def _diagnostics(base_x: np.ndarray, factor: np.ndarray, p_mask: np.ndarray,
                 carrier_status: np.ndarray | None) -> dict[str, float]:
    present = base_x != 0
    changed = present & (np.abs(factor - 1.0) > EPS)
    attenuated = present & (factor < 1.0 - EPS)
    enhanced = present & (factor > 1.0 + EPS)
    protected_attenuated = attenuated & (p_mask >= 0.5)
    carrier_attenuated = 0
    if carrier_status is not None:
        carrier_attenuated = int((attenuated & (carrier_status != 0)).sum())
    denominator = int(present.sum())
    raw_delta = base_x * (factor - 1.0)
    per_row = np.linalg.norm(raw_delta, axis=1)
    return {
        "present_occurrences": float(denominator),
        "changed_present_occurrences": float(changed.sum()),
        "fraction_present_occurrences_changed": float(changed.sum() / denominator) if denominator else 0.0,
        "unique_features_affected": float(np.any(changed, axis=0).sum()),
        "fraction_vocabulary_affected": float(np.any(changed, axis=0).mean()) if base_x.shape[1] else 0.0,
        "attenuated_occurrences": float(attenuated.sum()),
        "enhanced_occurrences": float(enhanced.sum()),
        "P_protected_attenuated_occurrences": float(protected_attenuated.sum()),
        "Carrier_or_Unknown_attenuated_occurrences": float(carrier_attenuated),
        "fold_has_any_changed_present_occurrence": float(bool(changed.any())),
        # The full-vocabulary form includes absent dimensions and is not comparable to matched controls.
        "mean_L1_weight_change_per_source_all_vocabulary_dimensions":
            float(np.abs(factor - 1.0).sum(axis=1).mean()),
        "mean_L1_present_feature_weight_change_per_source":
            float((np.abs(factor - 1.0) * present).sum(axis=1).mean()),
        "mean_L2_representation_change_per_source": float(per_row.mean()),
    }


def _score_drift(original: dict[str, np.ndarray], current: dict[str, np.ndarray],
                 initial_reliability: np.ndarray, current_reliability: np.ndarray) -> dict[str, dict[str, float]]:
    output = {}
    for name in COMPONENT_ORDER:
        delta = np.abs(current[name] - original[name])
        output[name] = {"mean_abs_score_change": float(delta.mean()),
                        "max_abs_score_change": float(delta.max())}
    delta = np.abs(current_reliability - initial_reliability)
    output["document_frequency_reliability"] = {"mean_abs_score_change": float(delta.mean()),
                                                 "max_abs_score_change": float(delta.max())}
    return output


def _fit_probability(x_fit: np.ndarray, y_fit: np.ndarray, x_held: np.ndarray) -> np.ndarray:
    return p_right(fit_lr(x_fit, y_fit, C=1.0, seed=SEED), x_held, float(y_fit.mean()))


def _serial_run(order: tuple[str, ...], x_fit_base: np.ndarray, x_held_base: np.ndarray,
                rewrite_fit_base: np.ndarray, y_fit: np.ndarray, authors_fit: np.ndarray,
                field_mask: np.ndarray, p_fit: np.ndarray, p_held: np.ndarray,
                signal_fit: np.ndarray, signal_held: np.ndarray,
                carrier_fit: np.ndarray, carrier_held: np.ndarray,
                *, dynamic: bool, signal_first: bool = False,
                carrier_guard: bool = False,
                initial_scores: dict[str, np.ndarray] | None = None,
                initial_reliability: np.ndarray | None = None
                ) -> tuple[list[dict], np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    current_fit = x_fit_base.copy()
    current_held = x_held_base.copy()
    current_rewrite = rewrite_fit_base.copy()
    total_fit = np.ones_like(current_fit)
    total_held = np.ones_like(current_held)
    history: list[dict] = []
    carrier_fit_status = _status_carrier(carrier_fit)
    carrier_held_status = _status_carrier(carrier_held)
    if initial_scores is None or initial_reliability is None:
        initial_scores, initial_reliability = estimate_components(
            current_fit, current_rewrite, y_fit, authors_fit, field_mask
        )
    current_scores = initial_scores
    current_reliability = initial_reliability

    def apply_signal() -> None:
        nonlocal current_fit, current_held, current_rewrite, total_fit, total_held
        f_fit, f_held = signal_factor(signal_fit, BETA), signal_factor(signal_held, BETA)
        current_fit *= f_fit
        current_held *= f_held
        current_rewrite *= f_fit
        total_fit *= f_fit
        total_held *= f_held
        history.append({"stage": "Signal", "fit": current_fit.copy(), "held": current_held.copy(),
                        "factor_fit": total_fit.copy(), "factor_held": total_held.copy(),
                        "score_drift": _score_drift(initial_scores, current_scores,
                                                      initial_reliability, current_reliability)})

    if signal_first:
        apply_signal()
    if not dynamic:
        current_scores, current_reliability = initial_scores, initial_reliability
    for component in order:
        if dynamic:
            invariant_scores, current_reliability = estimate_invariant_components(
                current_fit, current_rewrite, y_fit, authors_fit, field_mask
            )
            for invariant in ("author_cond", "pair", "structure"):
                if not np.allclose(invariant_scores[invariant], initial_scores[invariant],
                                   rtol=0.0, atol=1e-12):
                    raise ValueError(f"Positive scaling changed invariant score {invariant}")
            if not np.allclose(current_reliability, initial_reliability,
                               rtol=0.0, atol=1e-12):
                raise ValueError("Positive scaling changed document-frequency reliability")
            if component in invariant_scores:
                active_score = invariant_scores[component]
            else:
                active_score = estimate_model_sensitive_component(
                    current_fit, y_fit, authors_fit, component
                )
            current_scores = {**current_scores, component: active_score}
        else:
            active_score = current_scores[component]
        f_fit = component_factor(active_score, current_reliability, p_fit,
                                 ALPHA, carrier_fit_status, carrier_guard)
        f_held = component_factor(active_score, current_reliability, p_held,
                                  ALPHA, carrier_held_status, carrier_guard)
        current_fit *= f_fit
        current_held *= f_held
        current_rewrite *= f_fit
        total_fit *= f_fit
        total_held *= f_held
        history.append({"stage": component, "fit": current_fit.copy(), "held": current_held.copy(),
                        "factor_fit": total_fit.copy(), "factor_held": total_held.copy(),
                        "score_drift": {component: {
                            "mean_abs_score_change": float(np.abs(active_score - initial_scores[component]).mean()),
                            "max_abs_score_change": float(np.abs(active_score - initial_scores[component]).max()),
                        }, "document_frequency_reliability": {
                            "mean_abs_score_change": float(np.abs(current_reliability - initial_reliability).mean()),
                            "max_abs_score_change": float(np.abs(current_reliability - initial_reliability).max()),
                        }}})
    if not signal_first:
        apply_signal()
    return history, total_fit, total_held, current_fit, current_held


def _run_outer_fold(fit: list[Source], held: list[Source], annotations, roles,
                    fold_number: int) -> dict[str, list[dict]]:
    if {s.pair.author for s in fit} & {s.pair.author for s in held}:
        raise ValueError("Outer classification fold is not author-disjoint")
    vectorizer = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=2)
    original_texts = [s.pair.original for s in fit]
    rewrite_texts = [s.pair.few_shot for s in fit]
    held_texts = [s.pair.original for s in held]
    vectorizer.fit(original_texts)
    xf = vectorizer.transform(original_texts).toarray()
    xfw = vectorizer.transform(rewrite_texts).toarray()
    xh = vectorizer.transform(held_texts).toarray()
    xhw = vectorizer.transform([s.pair.few_shot for s in held]).toarray()
    xhs = vectorizer.transform([s.soft for s in held]).toarray()
    yf = np.asarray([int(s.pair.label == "Right-wing") for s in fit])
    yh = np.asarray([int(s.pair.label == "Right-wing") for s in held])
    af = np.asarray([s.pair.author for s in fit])
    field_mask = np.stack([s.mask for s in fit])
    # Source-anchored evidence and roles are mapped through this fold's fit vocabulary.
    p_fit = evidence_importance(vectorizer, original_texts,
                                [annotations[s.pair.row_id] for s in fit])
    p_held = evidence_importance(vectorizer, held_texts,
                                 [annotations[s.pair.row_id] for s in held])
    q_fit, c_fit = role_matrices(vectorizer, fit, annotations, roles)
    q_held, c_held = role_matrices(vectorizer, held, annotations, roles)
    for signal, protected in ((q_fit, p_fit), (q_held, p_held)):
        if np.any(np.nan_to_num(signal, nan=0.0) > protected):
            raise ValueError("Signal features must be covered by source-anchored protection")
    c_fit_status, c_held_status = _status_carrier(c_fit), _status_carrier(c_held)

    results: dict[str, list[dict]] = defaultdict(list)

    def record(arm: str, stage: str, model_fit: np.ndarray, model_held: np.ndarray,
               factor_fit: np.ndarray, factor_held: np.ndarray, *, random: bool = False,
               score_drift=None):
        probs = _fit_probability(model_fit, yf, model_held)
        diag = _diagnostics(xh, factor_held, p_held, c_held_status)
        if random:
            diag["P_protected_attenuated_occurrences"] = 0.0
            if "Carrier guard" in arm:
                diag["Carrier_or_Unknown_attenuated_occurrences"] = 0.0
        results[arm].append({"stage": stage, "probabilities": probs, "truth": yh,
                             "metrics_source": [s.pair.row_id for s in held],
                             "diagnostics": diag, "score_drift": score_drift or {}})
        # Paired random control matches the current total per-source change multiset.
        if arm in {"Parallel balanced", "Fixed serial canonical", "Dynamic serial canonical",
                   "Dynamic serial reverse", "Dynamic Signal first", "Dynamic Carrier guard first",
                   "Signal only"} and not random:
            guard = arm == "Dynamic Carrier guard first"
            strata_fit = c_fit_status if guard else None
            strata_held = c_held_status if guard else None
            random_fit = _matched_factor(xf, factor_fit, p_fit, strata_fit,
                                        SEED + fold_number + len(results[arm]))
            random_held = _matched_factor(xh, factor_held, p_held, strata_held,
                                          SEED + fold_number + len(results[arm]) + 1)
            # A guard-arm control must retain the same strict protection stratum.
            random_name = "Matched random / " + arm
            random_probs = _fit_probability(xf * random_fit, yf, xh * random_held)
            random_diag = _diagnostics(xh, random_held, p_held, c_held_status)
            results[random_name].append({"stage": stage, "probabilities": random_probs,
                                         "truth": yh, "metrics_source": [s.pair.row_id for s in held],
                                         "diagnostics": random_diag,
                                         "score_drift": score_drift or {}})

    # Historical text controls use the same fold vocabulary and fit sources.
    record("Original", "baseline", xf, xh, np.ones_like(xf), np.ones_like(xh))
    record("Few-Shot", "baseline", xf, xhw, np.ones_like(xf), np.ones_like(xhw))
    record("Fixed Template Soft", "baseline", xf, xhs, np.ones_like(xf), np.ones_like(xhs))

    scores, reliability = estimate_components(xf, xfw, yf, af, field_mask)
    mean_score = np.mean(np.stack([scores[name] for name in COMPONENT_ORDER]), axis=0)
    parallel_noise_fit = np.where(p_fit < 0.5,
                                  1.0 - ALPHA * reliability[None, :] * mean_score[None, :], 1.0)
    parallel_noise_held = np.where(p_held < 0.5,
                                   1.0 - ALPHA * reliability[None, :] * mean_score[None, :], 1.0)
    parallel_fit = parallel_noise_fit * signal_factor(q_fit, BETA)
    parallel_held = parallel_noise_held * signal_factor(q_held, BETA)
    record("Parallel balanced", "noise_plus_signal", xf * parallel_fit, xh * parallel_held,
           parallel_fit, parallel_held, score_drift=_score_drift(scores, scores, reliability, reliability))

    signal_fit, signal_held = signal_factor(q_fit, BETA), signal_factor(q_held, BETA)
    record("Signal only", "Signal", xf * signal_fit, xh * signal_held,
           signal_fit, signal_held)

    for name, order, dynamic, signal_first, guard in (
        ("Fixed serial canonical", CANONICAL, False, False, False),
        ("Dynamic serial canonical", CANONICAL, True, False, False),
        ("Dynamic serial reverse", REVERSE, True, False, False),
        ("Dynamic Signal first", CANONICAL, True, True, False),
        ("Dynamic Carrier guard first", CANONICAL, True, False, True),
    ):
        history, _, _, _, _ = _serial_run(
            order, xf, xh, xfw, yf, af, field_mask, p_fit, p_held,
            q_fit, q_held, c_fit, c_held, dynamic=dynamic,
            signal_first=signal_first, carrier_guard=guard,
            initial_scores=scores, initial_reliability=reliability,
        )
        for item in history:
            record(name, item["stage"], item["fit"], item["held"],
                   item["factor_fit"], item["factor_held"], score_drift=item["score_drift"])
    return results


def _aggregate(fold_results: list[dict[str, list[dict]]], sources: list[Source]) -> dict:
    truth_by_id = {s.pair.row_id: int(s.pair.label == "Right-wing") for s in sources}
    arm_stage: dict[tuple[str, str], dict[str, list]] = defaultdict(lambda: {"probs": defaultdict(list), "fold_auc": [], "diagnostics": defaultdict(list), "drift": defaultdict(list)})
    for fold_result in fold_results:
        for arm, entries in fold_result.items():
            for entry in entries:
                bucket = arm_stage[(arm, entry["stage"])]
                y = entry["truth"]
                p = entry["probabilities"]
                bucket["fold_auc"].append(float(roc_auc_score(y, p)) if len(np.unique(y)) == 2 else float("nan"))
                for rid, probability in zip(entry["metrics_source"], p, strict=True):
                    bucket["probs"][rid].append(float(probability))
                for key, value in entry["diagnostics"].items():
                    bucket["diagnostics"][key].append(float(value))
                for component, values in entry["score_drift"].items():
                    for metric, value in values.items():
                        bucket["drift"][f"{component}.{metric}"].append(float(value))
    output = {}
    for (arm, stage), bucket in arm_stage.items():
        ids = sorted(bucket["probs"])
        y = np.asarray([truth_by_id[rid] for rid in ids])
        probability = np.asarray([np.mean(bucket["probs"][rid]) for rid in ids])
        metrics = classification_metrics(y, probability)
        metrics["pooled_auc"] = metrics.pop("roc_auc")
        metrics["mean_fold_auc"] = float(np.nanmean(bucket["fold_auc"]))
        metrics["outer_folds"] = len(bucket["fold_auc"])
        metrics["diagnostics"] = {k: float(np.mean(v)) for k, v in bucket["diagnostics"].items()}
        metrics["diagnostics"]["outer_folds_with_any_changed_occurrence"] = float(
            np.sum(bucket["diagnostics"].get("fold_has_any_changed_present_occurrence", []))
        )
        metrics["score_drift"] = {k: float(np.mean(v)) for k, v in bucket["drift"].items()}
        output.setdefault(arm, {})[stage] = metrics
    # Add deltas between consecutive reported checkpoints for each arm.
    for arm, stages in output.items():
        previous = None
        for stage, values in stages.items():
            if previous is not None:
                values["delta_from_previous_checkpoint"] = {
                    key: values[key] - stages[previous][key]
                    for key in ("macro_f1", "mean_fold_auc", "pooled_auc", "balanced_accuracy")
                }
            previous = stage
    return output


def _author_probe(sources: list[Source], annotations, roles) -> dict:
    """Separate fixed five-fold closed-set probe; reports recoverability only."""
    authors = np.asarray([s.pair.author for s in sources])
    if np.min(np.unique(authors, return_counts=True)[1]) < 5:
        return {"status": "unavailable", "reason": "At least five texts per author are required for fixed five-fold stratification."}
    splitter = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)
    actual: dict[str, list] = defaultdict(list)
    guesses: dict[str, list] = defaultdict(list)
    for fold, (fit_index, held_index) in enumerate(splitter.split(np.zeros(len(sources)), authors)):
        print(f"Author Probe fold {fold + 1}/5", file=sys.stderr, flush=True)
        fit = [sources[i] for i in fit_index]
        held = [sources[i] for i in held_index]
        if {s.pair.author for s in fit} != {s.pair.author for s in held}:
            return {"status": "invalid", "reason": "Probe folds must contain every author in both partitions."}
        vectorizer = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=2)
        orig_fit_text = [s.pair.original for s in fit]
        vectorizer.fit(orig_fit_text)
        xf = vectorizer.transform(orig_fit_text).toarray()
        xfw = vectorizer.transform([s.pair.few_shot for s in fit]).toarray()
        xh = vectorizer.transform([s.pair.original for s in held]).toarray()
        xhw = vectorizer.transform([s.pair.few_shot for s in held]).toarray()
        xhs = vectorizer.transform([s.soft for s in held]).toarray()
        y = np.asarray([int(s.pair.label == "Right-wing") for s in fit])
        a = np.asarray([s.pair.author for s in fit])
        fields = np.stack([s.mask for s in fit])
        p_fit = evidence_importance(vectorizer, orig_fit_text,
                                    [annotations[s.pair.row_id] for s in fit])
        p_held = evidence_importance(vectorizer, [s.pair.original for s in held],
                                     [annotations[s.pair.row_id] for s in held])
        q_fit, c_fit = role_matrices(vectorizer, fit, annotations, roles)
        q_held, c_held = role_matrices(vectorizer, held, annotations, roles)
        cfs, chs = _status_carrier(c_fit), _status_carrier(c_held)
        scores, reliability = estimate_components(xf, xfw, y, a, fields)
        transformations: dict[str, tuple[np.ndarray, np.ndarray]] = {
            "Original": (np.ones_like(xf), np.ones_like(xh)),
            "Few-Shot": (np.ones_like(xf), np.ones_like(xhw)),
            "Fixed Template Soft": (np.ones_like(xf), np.ones_like(xhs)),
            "Signal only": (signal_factor(q_fit, BETA), signal_factor(q_held, BETA)),
        }
        mean = np.mean(np.stack([scores[n] for n in COMPONENT_ORDER]), axis=0)
        transformations["Parallel balanced"] = (
            np.where(p_fit < .5, 1 - ALPHA * reliability[None, :] * mean[None, :], 1) * signal_factor(q_fit, BETA),
            np.where(p_held < .5, 1 - ALPHA * reliability[None, :] * mean[None, :], 1) * signal_factor(q_held, BETA),
        )
        for name, order, dynamic, signal_first, guard in (
            ("Fixed serial canonical", CANONICAL, False, False, False),
            ("Dynamic serial canonical", CANONICAL, True, False, False),
            ("Dynamic serial reverse", REVERSE, True, False, False),
            ("Dynamic Signal first", CANONICAL, True, True, False),
            ("Dynamic Carrier guard first", CANONICAL, True, False, True),
        ):
            hist, tf, th, *_ = _serial_run(order, xf, xh, xfw, y, a, fields, p_fit, p_held,
                                            q_fit, q_held, c_fit, c_held, dynamic=dynamic,
                                            signal_first=signal_first, carrier_guard=guard,
                                            initial_scores=scores, initial_reliability=reliability)
            transformations[name] = (tf, th)

        author_fit = np.asarray([s.pair.author for s in fit])
        author_held = np.asarray([s.pair.author for s in held])
        for name, (ff, fh) in transformations.items():
            if name == "Few-Shot":
                x_train, x_test = xf, xhw
            elif name == "Fixed Template Soft":
                x_train, x_test = xf, xhs
            else:
                x_train, x_test = xf * ff, xh * fh
            # Randomized endpoint uses same exact per-source signed change distribution.
            model = sklearn.linear_model.LogisticRegression(
                C=1.0, max_iter=1000, random_state=SEED,
                solver="lbfgs", class_weight="balanced",
            ).fit(x_train, author_fit)
            guesses[name].extend(model.predict(x_test).tolist())
            actual[name].extend(author_held.tolist())
            if name in ("Signal only", "Parallel balanced", "Fixed serial canonical",
                        "Dynamic serial canonical", "Dynamic serial reverse",
                        "Dynamic Signal first", "Dynamic Carrier guard first"):
                guard = name == "Dynamic Carrier guard first"
                rfit = _matched_factor(xf, ff, p_fit, cfs if guard else None, SEED + fold + 100)
                rheld = _matched_factor(xh, fh, p_held, chs if guard else None, SEED + fold + 101)
                random_name = "Matched random / " + name
                random_model = sklearn.linear_model.LogisticRegression(
                    C=1.0, max_iter=1000, random_state=SEED,
                    solver="lbfgs", class_weight="balanced",
                ).fit(xf * rfit, author_fit)
                guesses[random_name].extend(random_model.predict(xh * rheld).tolist())
                actual[random_name].extend(author_held.tolist())
    return {"status": "completed", "protocol": "5-fold StratifiedKFold by author; fixed C=1 balanced lbfgs; closed set",
            "metrics": {name: {"accuracy": float(accuracy_score(actual[name], guesses[name])),
                               "macro_f1": float(f1_score(actual[name], guesses[name], average="macro", zero_division=0))}
                        for name in actual},
            "interpretation": "Known-author recovery under this separately fixed probe; not unseen-author generalization, pure style, or semantic preservation."}


def primary_success_gate(classification: dict) -> dict:
    """Evaluate the predeclared canonical-dynamic gate without selecting an arm."""
    primary = classification["Dynamic serial canonical"]["Signal"]
    references = {
        "Original": classification["Original"]["baseline"],
        "Parallel balanced": classification["Parallel balanced"]["noise_plus_signal"],
        "Matched random / Dynamic serial canonical":
            classification["Matched random / Dynamic serial canonical"]["Signal"],
    }
    f1_comparisons = {name: primary["macro_f1"] > value["macro_f1"]
                      for name, value in references.items()}
    auc_comparisons = {name: primary["mean_fold_auc"] > value["mean_fold_auc"]
                       for name, value in references.items()}
    primary_diag = primary["diagnostics"]
    guard_diag = classification["Dynamic Carrier guard first"]["Signal"]["diagnostics"]
    criteria = {
        "macro_f1_exceeds_all_references": all(f1_comparisons.values()),
        "mean_fold_auc_exceeds_all_references": all(auc_comparisons.values()),
        "balanced_accuracy_at_least_original": primary["balanced_accuracy"] >= references["Original"]["balanced_accuracy"],
        "zero_P_protected_attenuation": primary_diag["P_protected_attenuated_occurrences"] == 0,
        "zero_Carrier_or_Unknown_attenuation_in_guard_arm":
            guard_diag["Carrier_or_Unknown_attenuated_occurrences"] == 0,
        "nontrivial_change_in_at_least_12_outer_folds":
            primary_diag["outer_folds_with_any_changed_occurrence"] >= 12,
    }
    return {
        "primary_arm": "Dynamic serial canonical",
        "comparators": list(references),
        "macro_f1_comparison_pass": f1_comparisons,
        "mean_fold_auc_comparison_pass": auc_comparisons,
        "criteria": criteria,
        "passed": all(criteria.values()),
        "predeclared_thresholds_changed": False,
    }


def evaluate(sources: list[Source], annotations, roles) -> dict:
    folds = _source_folds(sources)
    if len(sources) != 96 or len(folds) != 24:
        raise ValueError("Require the 96 frozen Train sources and the existing 24 author-pair folds")
    fold_results = []
    for i, (fit, held) in enumerate(folds):
        fold_results.append(_run_outer_fold(fit, held, annotations, roles, i))
        print(f"Classification outer fold {i + 1}/{len(folds)}",
              file=sys.stderr, flush=True)
    classification = _aggregate(fold_results, sources)
    return {
        "experiment_id": "EXP-SERIAL-INTERVENTION-TRAIN-001",
        "scope": "96 verified Train sources; 9 authors; existing 24 Leave-Pair-of-Authors-Out folds; no Development or Test",
        "fixed_parameters": {"alpha": ALPHA, "beta": BETA, "C": 1.0, "component_weights": "equal", "seed": SEED},
        "classification": classification,
        "primary_success_gate": primary_success_gate(classification),
        "author_probe": _author_probe(sources, annotations, roles),
        "outer_folds": len(folds),
        "annotation_provenance": "AI-only source-anchored signal/carrier/evidence annotations; not human validation",
        "limitations": [
            "Nine authors and overlapping author-pair folds yield exploratory, dependent estimates.",
            "All source-anchored masks are AI annotations, not independent human judgments.",
            "The closed-set author Probe is not an unseen-author metric or a pure style measure.",
            "Reweighting changes the representation, not source text; it cannot establish narrative preservation.",
            "No order or parameter was selected using outer-fold metrics; settings were fixed at protocol freeze.",
            "Matched random controls preserve per-source signed change magnitudes within declared strata, not feature dependence.",
        ],
        "software": {"python": platform.python_version(), "numpy": np.__version__,
                     "scipy": scipy.__version__, "scikit_learn": sklearn.__version__},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--roles", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError("Use a fresh aggregate output path")
    sources = load_verified_sources(args.train, args.manifest)
    train_sha = digest(args.train)
    if train_sha != CONVERTED_TRAIN_SHA256:
        raise ValueError("Train input is not the frozen converted Train export")
    annotations = load_blind_evidence(args.evidence, sources, train_sha)
    roles, role_type = load_roles(args.roles, sources, annotations, train_sha)
    result = evaluate(sources, annotations, roles)
    result["input_sha256"] = {
        "train": train_sha,
        "train_manifest": digest(args.manifest),
        "evidence": digest(args.evidence),
        "roles": digest(args.roles),
    }
    result["review_type"] = role_type
    result["runner_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({"experiment_id": result["experiment_id"], "outer_folds": result["outer_folds"],
                      "arms": len(result["classification"]), "output": str(args.out)}, indent=2))


if __name__ == "__main__":
    main()
