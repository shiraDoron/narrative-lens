"""Nested Train-only comparison of targeted repairs to the existing weighting formula."""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy.stats import rankdata, spearmanr
from sklearn.metrics import mutual_info_score, roc_auc_score

from experiments.algorithm_selection.run_contextual import _source_folds, load_verified_sources
from experiments.algorithm_selection.run_nested import _text_set, digest
from experiments.algorithm_selection.run_signal import (
    _component_weights,
    load_blind_evidence,
    load_roles,
    matched_random_weights,
    representation_diagnostics,
    role_matrices,
    validate_signal_protection,
)
from neutralization.evaluation.metrics import classification_metrics, fixed_broken
from neutralization.models.linear import fit_lr, p_right
from neutralization.noise_detection.contextual_noise import (
    COMPONENTS,
    contextual_noise,
    evidence_importance,
    signal_noise_weights,
)
from neutralization.noise_detection.feature_noise_v3 import _leave_one_author_out, build_state

EXPERIMENT_ID = "EXP-SIGNAL-REPAIR-TRAIN-001"
SEEDS = (7, 19)
STRENGTHS = (0.0, 0.5, 1.0)
METHODS = ("existing", "rank", "minmax", "no_structure", "learned",
           "fractional_signal", "combined", "noise_only", "signal_only")
START = "#### Prespecified repair comparison: EXP-SIGNAL-REPAIR-TRAIN-001"
END = "#### Why the four formula arms failed: EXP-SIGNAL-FAILURE-DIAGNOSTIC-TRAIN-001"


@dataclass(frozen=True)
class Candidate:
    method: str
    component: str
    alpha: float
    beta: float


def candidates() -> list[Candidate]:
    result = []
    for method in METHODS:
        components = ("balanced", *COMPONENTS) if method == "existing" else ("balanced",)
        alphas = (0.0,) if method == "signal_only" else STRENGTHS
        betas = (0.0,) if method == "noise_only" else STRENGTHS
        result.extend(Candidate(method, component, alpha, beta)
                      for component, alpha, beta in itertools.product(components, alphas, betas))
    return result


def normalized_components(components, mode):
    """Transform scores across the fit vocabulary; identify degenerate components."""
    transformed, constant = {}, []
    for name in COMPONENTS:
        values = np.asarray(components[name], dtype=float)
        if values.ndim != 1 or not values.size or not np.isfinite(values).all():
            raise ValueError("Noise components must be nonempty finite vectors")
        if mode == "rank":
            transformed[name] = rankdata(values) / len(values)
        elif mode == "minmax":
            width = float(values.max() - values.min())
            if width == 0:
                constant.append(name)
                transformed[name] = np.zeros_like(values)
            else:
                transformed[name] = (values - values.min()) / width
        elif mode == "raw":
            transformed[name] = values
        else:
            raise ValueError("Unknown component normalization")
    return transformed, constant


@lru_cache(maxsize=50000)
def _binary_mi(n00, n01, n10, n11):
    """Reuse sklearn's exact MI computation for repeated binary contingency tables."""
    if n00 + n01 == 0 or n10 + n11 == 0:
        return 0.0
    table = np.array([[n00, n01], [n10, n11]], dtype=int)
    return mutual_info_score(None, None, contingency=table)


def fast_structural_association(presence, field_mask):
    """Calculate the existing structural MI using cached binary contingency tables."""
    presence = np.asarray(presence)
    field_mask = np.asarray(field_mask)
    if presence.ndim != 2 or field_mask.ndim != 2 or presence.shape[0] != field_mask.shape[0]:
        raise ValueError("Presence and field masks must be aligned 2-D arrays")
    if presence.shape[0] < 2 or presence.shape[1] == 0:
        raise ValueError("At least two fit rows and one feature are required")
    if not np.isin(presence, (0, 1)).all() or not np.isin(field_mask, (0, 1)).all():
        raise ValueError("Presence and field masks must be binary")
    n = presence.shape[0]
    feature_counts = presence.sum(axis=0)
    scores = []
    for field in field_mask.T:
        entropy = mutual_info_score(field, field)
        if entropy == 0:
            continue
        field_count = int(field.sum())
        n11 = presence.T @ field
        n10 = feature_counts - n11
        n01 = field_count - n11
        n00 = n - n11 - n10 - n01
        scores.append([_binary_mi(*map(int, counts)) / entropy
                       for counts in zip(n00, n01, n10, n11, strict=True)])
    if not scores:
        raise ValueError("Structural dependence is unavailable without a varying fit field")
    return np.clip(np.mean(scores, axis=0), 0.0, 1.0)


def fractional_signal(vectorizer, binary_signal):
    """Use token overlap fraction, not confidence, while preserving unknown rows."""
    result = binary_signal.copy()
    vocab = vectorizer.vocabulary_
    for term, index in vocab.items():
        tokens = term.split()
        if len(tokens) == 2:
            if any(token not in vocab for token in tokens):
                raise ValueError("Bigram constituent missing from the fit vocabulary")
            result[:, index] = (binary_signal[:, vocab[tokens[0]]]
                                + binary_signal[:, vocab[tokens[1]]]) / 2.0
        elif len(tokens) != 1:
            raise ValueError("Expected unigram or bigram features")
    if not np.array_equal(np.isnan(result), np.isnan(binary_signal)):
        raise ValueError("Fractional signal must retain unknowns")
    if np.any(np.nan_to_num(result, nan=0.0) > np.nan_to_num(binary_signal, nan=0.0)):
        raise ValueError("Fractional signal must not create new marked features")
    return result


def learned_weights(state, components, importance, authors, seed):
    """Estimate simplex weights from fit-only leave-one-author-out margin harm."""
    _, row_coef, _ = _leave_one_author_out(state.X, state.y, authors, seed)
    eligible = (state.X != 0) & (importance == 0) & np.any(row_coef != 0, axis=1)[:, None]
    counts = eligible.sum(axis=0)
    contribution = -(2 * state.y - 1)[:, None] * state.X * row_coef
    harm = np.divide(np.where(eligible, contribution, 0).sum(axis=0), counts,
                     out=np.zeros(state.X.shape[1]), where=counts > 0)
    valid = counts >= 2
    correlations, undefined = {}, 0
    for name in COMPONENTS:
        values = components[name][valid]
        target = harm[valid]
        if len(values) < 3 or np.ptp(values) == 0 or np.ptp(target) == 0:
            correlations[name] = 0.0
            undefined += 1
        else:
            rho = float(spearmanr(values, target).statistic)
            if not np.isfinite(rho):
                raise ValueError("Non-finite fit-only harm correlation")
            correlations[name] = max(rho, 0.0)
    weights = np.asarray([0.05 + correlations[name] for name in COMPONENTS])
    weights /= weights.sum()
    return dict(zip(COMPONENTS, weights.tolist(), strict=True)), undefined


def make_partition(fit, held, annotations, roles, seed):
    """Build every fitted quantity from the current fit authors only."""
    if {s.pair.author for s in fit} & {s.pair.author for s in held}:
        raise ValueError("Partition must hold out authors")
    train, held_set = _text_set(fit), _text_set(held)
    state = build_state(train, seed=seed)
    held_x = state.vectorizer.transform(held_set.original).toarray()
    components = {name: state.components[name] for name in COMPONENTS if name != "structure"}
    components["structure"] = fast_structural_association(
        (state.X > 0).astype(int), np.stack([s.mask for s in fit])
    )
    importance_fit = evidence_importance(state.vectorizer, train.original,
                                         [annotations[s.pair.row_id] for s in fit])
    importance_held = evidence_importance(state.vectorizer, held_set.original,
                                          [annotations[s.pair.row_id] for s in held])
    signal_fit, carrier_fit = role_matrices(state.vectorizer, fit, annotations, roles)
    signal_held, carrier_held = role_matrices(state.vectorizer, held, annotations, roles)
    validate_signal_protection(signal_fit, importance_fit)
    validate_signal_protection(signal_held, importance_held)
    components_by_mode = {}
    constants = {}
    for mode in ("raw", "rank", "minmax"):
        components_by_mode[mode], constants[mode] = normalized_components(components, mode)
    weights_raw, undefined_raw = learned_weights(
        state, components_by_mode["raw"], importance_fit, train.authors, seed
    )
    weights_rank, undefined_rank = learned_weights(
        state, components_by_mode["rank"], importance_fit, train.authors, seed
    )
    return {
        "state": state, "held_x": held_x, "held_y": held_set.y,
        "importance_fit": importance_fit, "importance_held": importance_held,
        "binary_fit": signal_fit, "binary_held": signal_held,
        "fractional_fit": fractional_signal(state.vectorizer, signal_fit),
        "fractional_held": fractional_signal(state.vectorizer, signal_held),
        "carrier_fit": carrier_fit, "carrier_held": carrier_held,
        "components": components_by_mode, "constant_components": constants,
        "weights_raw": weights_raw, "weights_rank": weights_rank,
        "undefined_correlations": {"raw": undefined_raw, "rank": undefined_rank},
    }


def configuration(part, candidate):
    mode = "rank" if candidate.method in ("rank", "combined") else (
        "minmax" if candidate.method == "minmax" else "raw"
    )
    if candidate.method == "learned":
        weights = part["weights_raw"]
    elif candidate.method == "combined":
        weights = part["weights_rank"]
    elif candidate.method == "no_structure":
        weights = {name: float(name != "structure") for name in COMPONENTS}
    else:
        weights = _component_weights(candidate.component)
    fractional = candidate.method in ("fractional_signal", "combined")
    return part["components"][mode], weights, "fractional" if fractional else "binary"


def factors(part, candidate):
    state = part["state"]
    components, weights, signal_kind = configuration(part, candidate)
    result = []
    for side in ("fit", "held"):
        importance = part[f"importance_{side}"]
        noise = contextual_noise(components, state.reliability, importance, weights)
        signal = part[f"{signal_kind}_{side}"]
        carrier = part[f"carrier_{side}"]
        factor = signal_noise_weights(noise, signal, candidate.alpha, candidate.beta, carrier)
        active = state.X != 0 if side == "fit" else part["held_x"] != 0
        if np.any(active & (importance == 1) & (factor < 1)):
            raise ValueError("A protected feature was attenuated")
        unknown = np.isnan(signal) | np.isnan(carrier)
        if np.any(active & unknown & (factor != 1)):
            raise ValueError("Unknown signal or carrier must remain unchanged")
        result.append(factor)
    return result


def predict(part, candidate, seed, random_control=False):
    state = part["state"]
    fit_factor, held_factor = factors(part, candidate)
    if random_control:
        fit_factor = matched_random_weights(
            fit_factor, part["importance_fit"], state.X, part["carrier_fit"], seed
        )
        held_factor = matched_random_weights(
            held_factor, part["importance_held"], part["held_x"], part["carrier_held"], seed + 1
        )
    model = fit_lr(state.X * fit_factor, state.y, seed=seed)
    if model is None:
        raise ValueError("Evaluation fit must contain both labels")
    return p_right(model, part["held_x"] * held_factor, state.prior), held_factor


def select(inner_folds, annotations, roles, seed):
    """Choose configurations exclusively using inner held-author predictions."""
    grid = candidates()
    probabilities = [[] for _ in grid]
    labels = []
    for fit, held in inner_folds:
        part = make_partition(fit, held, annotations, roles, seed)
        labels.extend(part["held_y"].tolist())
        for index, candidate in enumerate(grid):
            prediction, _ = predict(part, candidate, seed)
            probabilities[index].extend(prediction.tolist())
    if not labels:
        raise ValueError("No valid inner folds")
    scores = []
    for candidate, prediction in zip(grid, probabilities, strict=True):
        metrics = classification_metrics(np.asarray(labels), np.asarray(prediction))
        scores.append((round(metrics["macro_f1"], 12), -metrics["brier"],
                       -(candidate.alpha + candidate.beta)))
    return {
        method: grid[max((i for i, candidate in enumerate(grid) if candidate.method == method),
                         key=lambda i: scores[i])]
        for method in METHODS
    }


def auc_or_none(y, scores):
    return float(roc_auc_score(y, scores)) if len(np.unique(y)) == 2 else None


def score_diagnostics(part, selected):
    """Compare fitted scores with held-label margin proxies for reporting only."""
    state, held_x, y = part["state"], part["held_x"], part["held_y"]
    model = fit_lr(state.X, state.y, seed=state.seed)
    if model is None:
        raise ValueError("Diagnostic fit must contain both labels")
    contribution = (2 * y - 1)[:, None] * held_x * model.coef_[0][None, :]
    eligible = (held_x != 0) & (part["importance_held"] == 0)
    counts = eligible.sum(axis=0)
    harm = np.divide(np.where(eligible, -contribution, 0).sum(axis=0), counts,
                     out=np.zeros(held_x.shape[1]), where=counts > 0)
    valid = counts >= 2
    noise_aucs, effective = {}, {}
    diagnostic_candidates = {
        "balanced_raw_reference": Candidate("reference", "balanced", 0.0, 0.0),
        **selected,
    }
    for method, candidate in diagnostic_candidates.items():
        components, weights, _ = configuration(part, candidate)
        weights_array = np.asarray([weights[name] for name in COMPONENTS])
        weighted = np.stack([components[name] for name in COMPONENTS]) * weights_array[:, None]
        weighted *= state.reliability[None, :] / weights_array.sum()
        score = weighted.sum(axis=0)
        noise_aucs[method] = auc_or_none(harm[valid] > 0, score[valid]) if valid.sum() >= 3 else None
        denominator = int(eligible.sum())
        effective[method] = {
            name: float((eligible * weighted[i]).sum() / denominator) if denominator else None
            for i, name in enumerate(COMPONENTS)
        }
    known = (held_x != 0) & (part["importance_held"] == 1)
    known &= np.isfinite(part["binary_held"]) & (contribution != 0)
    signal_aucs = {}
    for name in ("binary", "fractional"):
        values = part[f"{name}_held"][known]
        signal_aucs[name] = auc_or_none(contribution[known] > 0, values) if len(values) else None
    return noise_aucs, signal_aucs, effective


def summarize(seed, sources, annotations, roles):
    folds = _source_folds(sources)
    if len(folds) != 24:
        raise ValueError("Expected 24 frozen outer author-pair folds")
    predictions = defaultdict(lambda: defaultdict(list))
    labels = {}
    fold_auc = defaultdict(list)
    selections = defaultdict(Counter)
    diagnostic_aucs = defaultdict(list)
    signal_aucs = defaultdict(list)
    effective = defaultdict(lambda: defaultdict(list))
    changes = defaultdict(Counter)
    changed_source_ids = defaultdict(set)
    distributions = defaultdict(lambda: defaultdict(list))
    degenerate = Counter()
    undefined = Counter()
    for fold_number, (fit, held) in enumerate(folds, 1):
        selected = select(_source_folds(fit), annotations, roles, seed)
        part = make_partition(fit, held, annotations, roles, seed)
        state, x_held, y_held = part["state"], part["held_x"], part["held_y"]
        original_model = fit_lr(state.X, state.y, seed=seed)
        if original_model is None:
            raise ValueError("Outer fit must contain both labels")
        baseline = p_right(original_model, x_held, state.prior)
        values = {"Original": baseline}
        noise_auc, q_auc, contributions = score_diagnostics(part, selected)
        for mode, components in part["components"].items():
            for name, vector in components.items():
                for metric, value in (("min", np.min(vector)), ("max", np.max(vector)),
                                      ("mean", np.mean(vector)), ("variance", np.var(vector))):
                    distributions[f"{mode}|{name}"][metric].append(float(value))
            degenerate[mode] += len(part["constant_components"][mode])
        undefined.update(part["undefined_correlations"])
        for name, value in q_auc.items():
            if value is not None:
                signal_aucs[name].append(value)
        if noise_auc["balanced_raw_reference"] is not None:
            diagnostic_aucs["balanced_raw_reference"].append(noise_auc["balanced_raw_reference"])
        for component, value in contributions["balanced_raw_reference"].items():
            if value is not None:
                effective["balanced_raw_reference"][component].append(value)
        for method, candidate in selected.items():
            selections[method][f"{candidate.component}|{candidate.alpha}|{candidate.beta}"] += 1
            values[method], factor = predict(part, candidate, seed)
            values["random_" + method], random_factor = predict(part, candidate, seed, True)
            if noise_auc[method] is not None:
                diagnostic_aucs[method].append(noise_auc[method])
            for component, value in contributions[method].items():
                if value is not None:
                    effective[method][component].append(value)
            for name, chosen in ((method, factor), ("random_" + method, random_factor)):
                present = x_held != 0
                changed_rows = np.any(present & (chosen != 1), axis=1)
                changed_source_ids[name].update(
                    source.pair.row_id for source, changed in zip(held, changed_rows, strict=True)
                    if changed
                )
                changes[name]["present"] += int(present.sum())
                changes[name]["attenuated"] += int((present & (chosen < 1)).sum())
                changes[name]["enhanced"] += int((present & (chosen > 1)).sum())
                changes[name]["unchanged"] += int((present & (chosen == 1)).sum())
                changes[name]["changed_source_occurrences"] += int(
                    changed_rows.sum()
                )
                changes[name]["protected_attenuated"] += int(
                    (present & (part["importance_held"] == 1) & (chosen < 1)).sum()
                )
                diagnostics = representation_diagnostics(x_held, chosen)
                for key in ("raw_distance_sum", "normalized_distance_sum",
                            "normalization_reduced_distance_sources"):
                    changes[name][key] += diagnostics[key]
                no_refit = p_right(original_model, x_held * chosen, state.prior)
                changes[name]["probability_shift_no_refit_sum"] += float(
                    np.abs(no_refit - baseline).sum()
                )
                changes[name]["probability_shift_refit_sum"] += float(
                    np.abs(values[name] - baseline).sum()
                )
            components, weights, signal_kind = configuration(part, candidate)
            noise = contextual_noise(components, state.reliability, part["importance_held"], weights)
            without_carrier = signal_noise_weights(
                noise, part[f"{signal_kind}_held"], candidate.alpha, candidate.beta
            )
            changes[method]["carrier_floor_changed_features"] += int(
                ((x_held != 0) & (part["carrier_held"] == 1)
                 & (without_carrier < 1) & (factor > without_carrier)).sum()
            )
            changes[method]["unknown_carrier_abstention_features"] += int(
                ((x_held != 0) & np.isnan(part["carrier_held"])
                 & (factor != without_carrier)).sum()
            )
        for name, probability in values.items():
            fold_auc[name].append(float(roc_auc_score(y_held, probability)))
            for source, value, truth in zip(held, probability, y_held, strict=True):
                rid = source.pair.row_id
                labels[rid] = int(truth)
                predictions[name][rid].append(float(value))
        print(f"seed {seed}: completed outer fold {fold_number}/24", flush=True)
    ids = sorted(labels)
    y = np.asarray([labels[rid] for rid in ids])
    metrics, pooled = {}, {}
    for name, rows in predictions.items():
        if set(rows) != set(ids):
            raise ValueError(f"{name} did not predict every Train source")
        probability = np.asarray([np.mean(rows[rid]) for rid in ids])
        pooled[name] = probability
        metrics[name] = classification_metrics(y, probability)
        metrics[name]["mean_fold_auc"] = float(np.mean(fold_auc[name]))
        if name in changes:
            metrics[name]["intervention"] = dict(changes[name])
            metrics[name]["intervention"]["distinct_changed_sources"] = len(changed_source_ids[name])
    paired = {}
    for method in METHODS:
        paired[method] = {}
        for reference in ("Original", "random_" + method):
            differences = np.asarray(fold_auc[method]) - np.asarray(fold_auc[reference])
            paired[method][reference] = {
                **fixed_broken(y, pooled[method], pooled[reference]),
                "mean_brier_difference": float(np.mean(
                    (pooled[method] - y) ** 2 - (pooled[reference] - y) ** 2
                )),
                "mean_fold_auc_difference": float(np.mean(differences)),
                "folds_higher": int((differences > 0).sum()),
                "folds_lower": int((differences < 0).sum()),
                "folds_equal": int((differences == 0).sum()),
            }
    screens = {}
    for method in METHODS:
        result, random, original = metrics[method], metrics["random_" + method], metrics["Original"]
        screens[method] = {
            "numeric_screen": (
                result["macro_f1"] > original["macro_f1"] and result["macro_f1"] > random["macro_f1"]
                and result["mean_fold_auc"] > original["mean_fold_auc"]
                and result["mean_fold_auc"] > random["mean_fold_auc"]
                and result["balanced_accuracy"] >= original["balanced_accuracy"]
                and changes[method]["changed_source_occurrences"] > 0
            ),
            "full_decision": "unavailable: independent evidence and multifacet preservation review missing",
        }
    return {
        "seed": seed, "folds": len(folds), "metrics": metrics,
        "selection_counts": {k: dict(v) for k, v in selections.items()},
        "paired_descriptive_comparisons": paired,
        "held_noise_harm_auc": {
            k: {"mean": float(np.mean(v)), "folds": len(v)} for k, v in diagnostic_aucs.items()
        },
        "held_signal_model_usefulness_auc": {
            k: {"mean": float(np.mean(v)), "folds": len(v)} for k, v in signal_aucs.items()
        },
        "mean_effective_noise_contributions": {
            method: {key: float(np.mean(values)) for key, values in by_component.items()}
            for method, by_component in effective.items()
        },
        "fit_component_distribution": {
            component: {key: float(np.mean(values)) for key, values in stats.items()}
            for component, stats in distributions.items()
        },
        "constant_components_by_mode": dict(degenerate),
        "undefined_fit_harm_correlations": dict(undefined),
        "decision_screens": screens,
    }


def protocol_text(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    if text.count(START) != 1 or text.count(END) != 1:
        raise ValueError("Expected a single prespecified protocol section")
    return START + text.split(START, 1)[1].split(END, 1)[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("train", "manifest", "evidence", "roles", "protocol", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--seed", type=int, choices=SEEDS, required=True)
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError("Choose a fresh aggregate output")
    doc = Path(__file__).resolve().parents[2] / "docs" / "selective_neutralization.md"
    if args.protocol.read_text(encoding="utf-8") != protocol_text(doc):
        raise ValueError("Protocol lock does not match the prespecified documentation")
    sources = load_verified_sources(args.train, args.manifest)
    if len(sources) != 96:
        raise ValueError("This protocol requires exactly 96 Train sources")
    train_sha = digest(args.train)
    annotations = load_blind_evidence(args.evidence, sources, train_sha)
    roles, review = load_roles(args.roles, sources, annotations, train_sha)
    result = {
        "experiment_id": EXPERIMENT_ID,
        "scope": "verified 96-source Train only; no Development or Test",
        "protocol_sha256": hashlib.sha256(protocol_text(doc).encode("utf-8")).hexdigest(),
        "input_sha256": {
            "train": train_sha, "evidence_private": digest(args.evidence),
            "roles_private": digest(args.roles), "execution_code": digest(Path(__file__)),
        },
        "role_review": review,
        "seeds": {str(args.seed): summarize(args.seed, sources, annotations, roles)},
        "limitations": [
            "AI review is not human validation; independent reference and preservation review unavailable.",
            "V3 fit-internal held authors share fit vocabulary and IDF; outer-held authors never enter selection.",
            "Fractional signal measures lexical token overlap, not evidence confidence or semantic importance.",
            "Held gold-label margin diagnostics measure model behavior and never select model parameters.",
            "Overlapping folds and nine authors limit inference; zero intervention is not efficacy.",
        ],
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"{EXPERIMENT_ID}: aggregate saved to {args.out}")


if __name__ == "__main__":
    main()
