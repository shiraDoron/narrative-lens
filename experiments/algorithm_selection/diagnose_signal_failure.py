"""Train-only diagnosis of Signal/Noise score quality and weighting mechanics.

This is not a new weighting method. It reuses the current feature scores and
weight equation at a fixed maximum strength, then compares score rankings to
held-author linear-model contributions. A label-aware oracle is reported only
as an optimistic Train diagnostic, never as generalization performance.
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import spearmanr
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS
from sklearn.metrics import roc_auc_score
from sklearn.preprocessing import normalize

from experiments.algorithm_selection.run_contextual import (
    SEED,
    _source_folds,
    load_verified_sources,
)
from experiments.algorithm_selection.run_nested import _text_set, digest
from experiments.algorithm_selection.run_signal import (
    _component_weights,
    load_blind_evidence,
    load_roles,
    matched_random_weights,
    role_matrices,
    validate_signal_protection,
)
from neutralization.evaluation.metrics import classification_metrics, fixed_broken
from neutralization.models.linear import fit_lr, p_right
from neutralization.noise_detection.contextual_noise import (
    COMPONENTS,
    attenuation,
    contextual_noise,
    evidence_importance,
    signal_noise_weights,
    structural_association,
)
from neutralization.noise_detection.feature_noise_v3 import build_state

FAMILIES = ("noise", "signal", "combined", "carrier")
COMPONENT_PAIRS = tuple(
    (left, right) for index, left in enumerate(COMPONENTS)
    for right in COMPONENTS[index + 1:]
)


def _safe_spearman(left: np.ndarray, right: np.ndarray) -> float | None:
    if len(left) < 3 or np.std(left) == 0 or np.std(right) == 0:
        return None
    value = float(spearmanr(left, right).statistic)
    return value if np.isfinite(value) else None


def _summary(values: list[float]) -> dict[str, float | int | None]:
    array = np.asarray(values, dtype=float)
    array = array[np.isfinite(array)]
    if not len(array):
        return {"n": 0, "mean": None, "median": None, "p10": None, "p90": None}
    return {
        "n": int(len(array)),
        "mean": float(np.mean(array)),
        "median": float(np.median(array)),
        "p10": float(np.quantile(array, 0.1)),
        "p90": float(np.quantile(array, 0.9)),
    }


def _model_scores(y: np.ndarray, probabilities: np.ndarray,
                  fold_auc: list[float]) -> dict:
    metrics = classification_metrics(y, probabilities)
    metrics["mean_fold_auc"] = float(np.mean(fold_auc))
    return metrics


def _weight_factors(noise_fit, noise_held, signal_fit, signal_held,
                    carrier_fit, carrier_held, importance_fit, importance_held,
                    x_fit, x_held, family: str) -> tuple[np.ndarray, np.ndarray]:
    """Apply the current EXP-SIGNAL equation at fixed alpha/beta = 1 where used."""
    if family == "noise":
        return attenuation(noise_fit, 1.0), attenuation(noise_held, 1.0)
    if family == "signal":
        return (
            signal_noise_weights(noise_fit, signal_fit, 0.0, 1.0),
            signal_noise_weights(noise_held, signal_held, 0.0, 1.0),
        )
    use_carrier = family == "carrier"
    return (
        signal_noise_weights(noise_fit, signal_fit, 1.0, 1.0,
                             carrier_fit if use_carrier else None),
        signal_noise_weights(noise_held, signal_held, 1.0, 1.0,
                             carrier_held if use_carrier else None),
    )


def run(train_path: Path, manifest_path: Path, evidence_path: Path,
        roles_path: Path) -> tuple[dict, dict]:
    sources = load_verified_sources(train_path, manifest_path)
    train_hash = digest(train_path)
    annotations = load_blind_evidence(evidence_path, sources, train_hash)
    roles, role_review_type = load_roles(roles_path, sources, annotations, train_hash)
    folds = _source_folds(sources)

    methods = ["Original|raw|refit", "Original|l2|refit"]
    methods += [f"{family}|{normalization}|{refit}"
                for family in (*FAMILIES, *(f"random_{name}" for name in FAMILIES))
                for normalization in ("raw", "l2")
                for refit in ("refit", "no_refit")]
    methods += ["Oracle Noise|raw|no_refit", "Oracle Signal|raw|no_refit",
                "Oracle Combined|raw|no_refit"]
    pooled: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    fold_auc: dict[str, list[float]] = defaultdict(list)
    labels: dict[str, int] = {}
    component_correlations: dict[str, list[float]] = defaultdict(list)
    component_stability: dict[str, list[float]] = defaultdict(list)
    score_values: dict[str, list[float]] = defaultdict(list)
    oracle_quality: dict[str, list[float]] = defaultdict(list)
    contribution_groups: dict[str, list[float]] = defaultdict(list)
    margin_effects: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    feature_effect_counts: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    pair_top_intersections: dict[str, list[float]] = defaultdict(list)
    private_folds = []
    feature_rank_maps: dict[str, list[dict[str, float]]] = defaultdict(list)

    for fold_no, (fit, held) in enumerate(folds, 1):
        fit_set, held_set = _text_set(fit), _text_set(held)
        state = build_state(fit_set, seed=SEED)
        x_fit = state.X
        x_held = state.vectorizer.transform(held_set.original).toarray()
        y_fit = state.y
        y_held = np.asarray([int(source.pair.label == "Right-wing") for source in held])
        prior = float(y_fit.mean())
        fit_masks = np.stack([source.mask for source in fit])
        components = {name: state.components[name] for name in COMPONENTS if name != "structure"}
        components["structure"] = structural_association(
            (x_fit > 0).astype(int), fit_masks
        )
        component_weights = _component_weights("balanced")
        importance_fit = evidence_importance(
            state.vectorizer, fit_set.original,
            [annotations[source.pair.row_id] for source in fit],
        )
        importance_held = evidence_importance(
            state.vectorizer, held_set.original,
            [annotations[source.pair.row_id] for source in held],
        )
        signal_fit, carrier_fit = role_matrices(state.vectorizer, fit, annotations, roles)
        signal_held, carrier_held = role_matrices(state.vectorizer, held, annotations, roles)
        validate_signal_protection(signal_fit, importance_fit)
        validate_signal_protection(signal_held, importance_held)
        held_q1_counts = ((x_held != 0) & (signal_held == 1)).sum(axis=0)
        held_q0_counts = ((x_held != 0) & (signal_held == 0)).sum(axis=0)
        noise_fit = contextual_noise(components, state.reliability, importance_fit,
                                     component_weights)
        noise_held = contextual_noise(components, state.reliability, importance_held,
                                      component_weights)
        global_noise = state.reliability * np.average(
            np.stack([components[name] for name in COMPONENTS]), axis=0,
            weights=np.asarray([component_weights[name] for name in COMPONENTS]),
        )
        terms = state.vectorizer.get_feature_names_out()
        for name, values in components.items():
            score_values[name].extend(values.tolist())
            feature_rank_maps[name].append(dict(zip(terms, values, strict=True)))
        score_values["global_noise"].extend(global_noise.tolist())
        score_values["effective_noise_unprotected_fit"].extend(
            noise_fit[(x_fit != 0) & (importance_fit == 0)].tolist()
        )
        known_signal = np.isfinite(signal_held) & (x_held != 0)
        score_values["signal_q_known_occurrences"].extend(signal_held[known_signal].tolist())
        score_values["signal_q_unknown_occurrence_fraction"].append(
            float(((x_held != 0) & np.isnan(signal_held)).sum() / max((x_held != 0).sum(), 1))
        )

        for left, right in COMPONENT_PAIRS:
            value = _safe_spearman(components[left], components[right])
            if value is not None:
                component_correlations[f"{left}|{right}"].append(value)
        for name, values in components.items():
            value = _safe_spearman(global_noise, values)
            if value is not None:
                component_correlations[f"global_noise|{name}"].append(value)

        model = fit_lr(x_fit, y_fit, C=1.0, seed=SEED)
        if model is None:
            raise RuntimeError("A Train fold has only one class")
        norm_fit, norm_held = normalize(x_fit), normalize(x_held)
        normalized_model = fit_lr(norm_fit, y_fit, C=1.0, seed=SEED)
        base_probability = p_right(model, x_held, prior)
        signed_y = (2.0 * y_held - 1.0)[:, None]
        contribution = signed_y * x_held * model.coef_[0][None, :]
        present = x_held != 0
        protected = importance_held == 1
        unprotected_present = present & (importance_held == 0)
        harm_by_feature = np.zeros(x_held.shape[1], dtype=float)
        counts_by_feature = unprotected_present.sum(axis=0)
        sums_by_feature = np.where(unprotected_present, -contribution, 0.0).sum(axis=0)
        harm_by_feature = np.divide(sums_by_feature, counts_by_feature,
                                     out=np.zeros_like(sums_by_feature),
                                     where=counts_by_feature > 0)
        eligible = counts_by_feature >= 2
        if eligible.sum() >= 3:
            for name, values in {"global_noise": global_noise, **components}.items():
                if len(np.unique(harm_by_feature[eligible] > 0)) == 2:
                    rho = _safe_spearman(values[eligible], harm_by_feature[eligible])
                    auc = float(roc_auc_score(harm_by_feature[eligible] > 0, values[eligible]))
                    if rho is not None:
                        oracle_quality[f"{name}_spearman_harm_target"].append(rho)
                    oracle_quality[f"{name}_auc_harmful_vs_not"].append(auc)
        # Collect feature-level score-to-harm maps locally only.
        private_folds.append({
            "fold": fold_no,
            "top_global_noise_terms": [
                {"term": str(terms[j]), "score": float(global_noise[j]),
                 "reliability": float(state.reliability[j]),
                 **{name: float(values[j]) for name, values in components.items()}}
                for j in np.argsort(-global_noise, kind="stable")[:25]
            ],
            "top_harm_target_terms": [
                {"term": str(terms[j]), "mean_negative_gold_margin_contribution": float(harm_by_feature[j]),
                 "held_unprotected_occurrences": int(counts_by_feature[j]),
                 "global_noise_score": float(global_noise[j]),
                 **{name: float(values[j]) for name, values in components.items()}}
                for j in np.argsort(-harm_by_feature, kind="stable")
                if eligible[j]
            ][:25],
            "top_signal_terms": [
                {"term": str(terms[j]), "known_q1_held_occurrences": int(held_q1_counts[j]),
                 "known_q0_held_occurrences": int(held_q0_counts[j]),
                 "global_noise_score": float(global_noise[j]),
                 **{name: float(values[j]) for name, values in components.items()}}
                for j in np.argsort(-held_q1_counts, kind="stable")[:25]
            ],
            "component_correlations": {
                key: value for key, values in component_correlations.items()
                if key in {f"{a}|{b}" for a, b in COMPONENT_PAIRS}
                for value in values[-1:]
            },
        })

        for group, mask in (
            ("Q1", present & (signal_held == 1)),
            ("Q0_known", present & (signal_held == 0)),
            ("Q_unknown", present & np.isnan(signal_held)),
            ("unprotected", unprotected_present),
            ("protected", present & protected),
        ):
            values = contribution[mask]
            if values.size:
                contribution_groups[group].extend(values.tolist())

        raw_factors = {}
        random_factors = {}
        for family in FAMILIES:
            fit_factor, held_factor = _weight_factors(
                noise_fit, noise_held, signal_fit, signal_held,
                carrier_fit, carrier_held, importance_fit, importance_held,
                x_fit, x_held, family,
            )
            random_family = "random_" + family
            carrier_arg_fit = carrier_fit if family == "carrier" else None
            carrier_arg_held = carrier_held if family == "carrier" else None
            random_factors[family] = (
                matched_random_weights(fit_factor, importance_fit, x_fit,
                                       carrier_arg_fit, SEED),
                matched_random_weights(held_factor, importance_held, x_held,
                                       carrier_arg_held, SEED + 1),
            )
            raw_factors[family] = (fit_factor, held_factor)
            raw_factors[random_family] = random_factors[family]

        factors_by_arm = dict(raw_factors)
        fold_probabilities = {"Original|raw|refit": base_probability}
        fold_probabilities["Original|l2|refit"] = p_right(
            normalized_model, norm_held, prior
        )
        # The label-aware oracle only edits held rows after observing their true label.
        oracle_noise = ((contribution < 0) & unprotected_present).astype(float)
        oracle_signal = ((contribution > 0) & present).astype(float)
        oracle_factors = {
            "Oracle Noise": 1.0 - oracle_noise,
            "Oracle Signal": 1.0 + oracle_signal,
            "Oracle Combined": 1.0 - oracle_noise + oracle_signal,
        }
        for name, factor in oracle_factors.items():
            fold_probabilities[f"{name}|raw|no_refit"] = p_right(
                model, x_held * factor, prior
            )

        baseline_wrong = ((base_probability >= 0.5).astype(int) != y_held)
        for arm, (factor_fit, factor_held) in factors_by_arm.items():
            for norm_name in ("raw", "l2"):
                transformed_fit = x_fit * factor_fit
                transformed_held = x_held * factor_held
                if norm_name == "l2":
                    transformed_fit = normalize(transformed_fit)
                    transformed_held = normalize(transformed_held)
                    frozen_model = normalized_model
                else:
                    frozen_model = model
                refit_model = fit_lr(transformed_fit, y_fit, C=1.0, seed=SEED)
                fold_probabilities[f"{arm}|{norm_name}|no_refit"] = p_right(
                    frozen_model, transformed_held, prior
                )
                fold_probabilities[f"{arm}|{norm_name}|refit"] = p_right(
                    refit_model, transformed_held, prior
                )
            delta_margin = np.sum(contribution * (factor_held - 1.0), axis=1)
            margin_effects[arm]["all"].extend(delta_margin.tolist())
            margin_effects[arm]["baseline_wrong"].extend(delta_margin[baseline_wrong].tolist())
            margin_effects[arm]["baseline_correct"].extend(delta_margin[~baseline_wrong].tolist())
            changed_features = present & (factor_held != 1.0)
            feature_effect_counts[arm]["changed_feature_occurrences"] += int(changed_features.sum())
            feature_effect_counts[arm]["changed_helpful_contribution_occurrences"] += int(
                (changed_features & (contribution > 0)).sum()
            )
            feature_effect_counts[arm]["changed_harmful_contribution_occurrences"] += int(
                (changed_features & (contribution < 0)).sum()
            )
            feature_effect_counts[arm]["attenuated_helpful_contribution_occurrences"] += int(
                (present & (factor_held < 1.0) & (contribution > 0)).sum()
            )
            feature_effect_counts[arm]["attenuated_harmful_contribution_occurrences"] += int(
                (present & (factor_held < 1.0) & (contribution < 0)).sum()
            )
            feature_effect_counts[arm]["enhanced_harmful_contribution_occurrences"] += int(
                (present & (factor_held > 1.0) & (contribution < 0)).sum()
            )
            feature_effect_counts[arm]["enhanced_helpful_contribution_occurrences"] += int(
                (present & (factor_held > 1.0) & (contribution > 0)).sum()
            )

        for name in methods:
            probability = fold_probabilities[name]
            fold_auc[name].append(float(roc_auc_score(y_held, probability)))
        for row_index, (source, label) in enumerate(zip(held, y_held, strict=True)):
            rid = source.pair.row_id
            labels[rid] = int(label)
            for name in methods:
                pooled[name][rid].append(float(fold_probabilities[name][row_index]))

        # Compare component ranks on shared vocabularies across folds.
        if fold_no > 1:
            for component in COMPONENTS:
                current = feature_rank_maps[component][-1]
                for previous in feature_rank_maps[component][:-1]:
                    shared = sorted(current.keys() & previous.keys())
                    if len(shared) >= 3:
                        value = _safe_spearman(
                            np.asarray([current[key] for key in shared]),
                            np.asarray([previous[key] for key in shared]),
                        )
                        if value is not None:
                            component_stability[component].append(value)
        if fold_no == 1:
            first_fold_top_sets = {
                name: set(terms[np.argsort(-values, kind="stable")[:100]])
                for name, values in components.items()
            }
        else:
            for name, values in components.items():
                current = set(terms[np.argsort(-values, kind="stable")[:100]])
                previous = first_fold_top_sets.get(name, set())
                pair_top_intersections[name].append(
                    len(current & previous) / max(len(current | previous), 1)
                )

    sorted_ids = sorted(labels)
    y_all = np.asarray([labels[rid] for rid in sorted_ids])
    aggregate_metrics = {}
    private_predictions = {}
    for name in methods:
        probability = np.asarray([
            np.mean(pooled[name][rid]) for rid in sorted_ids
        ])
        aggregate_metrics[name] = _model_scores(y_all, probability, fold_auc[name])
        private_predictions[name] = {
            "probabilities": probability.tolist(),
            "labels": y_all.tolist(),
            "ids": sorted_ids,
        }
    baseline = private_predictions["Original|raw|refit"]["probabilities"]
    for name in methods:
        if name == "Original|raw|refit" or name == "Original|l2|refit":
            continue
        aggregate_metrics[name].update(fixed_broken(
            y_all, np.asarray(private_predictions[name]["probabilities"]), np.asarray(baseline)
        ))

    top_term_entries = {
        "noise": [item["term"] for fold in private_folds
                  for item in fold["top_global_noise_terms"]],
        "held_harm": [item["term"] for fold in private_folds
                      for item in fold["top_harm_target_terms"]],
        "signal_q": [item["term"] for fold in private_folds
                     for item in fold["top_signal_terms"]],
    }
    surface_audit = {}
    for name, entries in top_term_entries.items():
        token_lists = [term.split() for term in entries]
        surface_audit[name] = {
            "top25_per_fold_entries": len(entries),
            "all_tokens_english_stopwords_fraction": float(np.mean([
                bool(tokens) and all(token in ENGLISH_STOP_WORDS for token in tokens)
                for tokens in token_lists
            ])),
            "any_english_stopword_fraction": float(np.mean([
                any(token in ENGLISH_STOP_WORDS for token in tokens) for tokens in token_lists
            ])),
        }

    result = {
        "experiment_id": "EXP-SIGNAL-FAILURE-DIAGNOSTIC-TRAIN-001",
        "parent_experiment": "EXP-SIGNAL-TRAIN-001",
        "scope": "Frozen verified 96-source Train only; 24 same leave-pair-of-authors-out folds; no Development or Test.",
        "purpose": "Diagnose current score quality and classifier mechanics; not a new algorithm or success evaluation.",
        "configuration": {
            "noise_components": list(COMPONENTS),
            "noise_component_weights": "equal (balanced component setting)",
            "fixed_strengths": "maximum existing grid strength: alpha=1 and/or beta=1; no tuning or parameter selection",
            "classifier": "same balanced LogisticRegression C=1 liblinear from run_signal, seed 7",
            "normalization": "row L2 normalization applied to both fit and held matrices; separate raw and normalized baselines",
            "matched_random": "existing matched_random_weights, seed 7 fit and seed 8 held; preserves signed changes within existing protection strata",
            "oracle": "Held-label-aware feature masks based on exact signed contribution to a fit-only original linear model; no refit; unavailable at inference and not a generalization estimate.",
        },
        "train_sha256": train_hash,
        "role_review_type": role_review_type,
        "folds": len(folds),
        "metrics": aggregate_metrics,
        "frozen_baseline_error_count": int(np.sum(
            (np.asarray(private_predictions["Original|raw|refit"]["probabilities"]) >= 0.5).astype(int)
            != y_all
        )),
        "mean_signed_gold_margin_change_by_method": {
            method: {group: _summary(values) for group, values in groups.items()}
            for method, groups in margin_effects.items()
        },
        "changed_feature_contributions_by_method": {
            method: dict(counts) for method, counts in feature_effect_counts.items()
        },
        "component_score_distributions": {name: _summary(values) for name, values in score_values.items()},
        "within_fold_component_correlations": {name: _summary(values)
                                                for name, values in component_correlations.items()},
        "cross_fold_rank_stability": {name: _summary(values)
                                      for name, values in component_stability.items()},
        "top100_jaccard_vs_fold1": {name: _summary(values)
                                    for name, values in pair_top_intersections.items()},
        "noise_score_vs_held_harm_target": {name: _summary(values)
                                            for name, values in oracle_quality.items()},
        "surface_types_of_top_features": surface_audit,
        "held_gold_margin_contribution_by_role": {
            name: {**_summary(values), "negative_fraction": float(np.mean(np.asarray(values) < 0)),
                   "positive_fraction": float(np.mean(np.asarray(values) > 0))}
            for name, values in contribution_groups.items()
        },
        "oracle_meanings": {
            "Oracle Noise": "attenuate an unprotected present feature iff its fit-only model contribution pushes against the held source's true label",
            "Oracle Signal": "amplify a present feature iff its fit-only model contribution supports the held source's true label",
            "Oracle Combined": "apply both held-label-aware rules; uses true labels and cannot run at inference",
        },
        "limits": [
            "Fixed maximum strengths are a mechanics diagnostic and are not the nested-selected EXP-SIGNAL operating point.",
            "N and Q use AI annotations and are not independently validated; no human reference feature audit exists.",
            "Held-label oracle uses information unavailable at inference and is an optimistic diagnostic only.",
            "Feature contributions explain a fitted linear model, not causal feature effects or semantic necessity.",
            "Only nine authors and 24 overlapping author-pair folds; folds are dependent.",
        ],
    }
    private = {
        "experiment_id": result["experiment_id"],
        "train_sha256": train_hash,
        "evidence_sha256": digest(evidence_path),
        "roles_sha256": digest(roles_path),
        "top_terms_and_fold_details": private_folds,
        "source_level_predictions": private_predictions,
        "private_note": "Contains source IDs, labels, predictions and feature terms. Keep under ignored local/ only.",
    }
    return result, private


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--roles", type=Path, required=True)
    parser.add_argument("--aggregate", type=Path, required=True)
    parser.add_argument("--private", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    if not args.private.resolve().is_relative_to(root / "local"):
        raise ValueError("Private feature terms and source-level outputs must remain under local/")
    if args.aggregate.resolve() == args.private.resolve():
        raise ValueError("Aggregate and private paths must be different")
    if args.aggregate.exists() or args.private.exists():
        raise FileExistsError("Use fresh output paths")
    result, private = run(args.train, args.manifest, args.evidence, args.roles)
    args.aggregate.parent.mkdir(parents=True, exist_ok=True)
    args.private.parent.mkdir(parents=True, exist_ok=True)
    args.aggregate.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    args.private.write_text(json.dumps(private, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({"experiment_id": result["experiment_id"], "metrics": result["metrics"]},
                     indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
