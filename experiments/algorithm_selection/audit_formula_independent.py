"""Independently recompute published Train-only score diagnostics."""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import platform
from pathlib import Path

import numpy as np
import scipy
import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.feature_selection import mutual_info_classif
from sklearn.linear_model import LogisticRegression

from experiments.algorithm_selection.prepare_recovered_train import CONVERTED_TRAIN_SHA256
from experiments.algorithm_selection.run_contextual import _source_folds, load_verified_sources
from experiments.algorithm_selection.run_signal import load_blind_evidence
from neutralization.semantic_protection.selective import EvidenceStatus, Facet

NAMES = ("author_cond", "pair", "unstable", "error", "structure")


def midranks(values):
    """Average one-based ranks, calculated without scipy.stats.rankdata."""
    values = np.asarray(values)
    if values.ndim != 1 or not values.size or not np.isfinite(values).all():
        raise ValueError("Ranks require a nonempty finite vector")
    order = np.argsort(values, kind="stable")
    sorted_values = values[order]
    starts = np.r_[0, np.flatnonzero(sorted_values[1:] != sorted_values[:-1]) + 1]
    ends = np.r_[starts[1:], len(values)]
    ranks = np.empty(len(values), dtype=float)
    for start, end in zip(starts, ends, strict=True):
        ranks[order[start:end]] = (start + 1 + end) / 2
    return ranks


def binary_mutual_information(presence, categories):
    """Plug-in MI in nats, independently from contingency counts."""
    presence = np.asarray(presence, dtype=bool)
    categories = np.asarray(categories)
    if presence.ndim != 2 or len(categories) != len(presence) or len(presence) < 2:
        raise ValueError("MI inputs must have aligned rows")
    n = len(categories)
    totals = presence.sum(axis=0)
    result = np.zeros(presence.shape[1], dtype=float)
    for category in np.unique(categories):
        rows = categories == category
        nk = int(rows.sum())
        present = presence[rows].sum(axis=0)
        for joint, marginal in ((present, totals), (nk - present, n - totals)):
            mask = joint > 0
            result[mask] += (joint[mask] / n) * np.log(
                joint[mask] * n / (marginal[mask] * nk)
            )
    return result


def structural_scores(presence, masks):
    masks = np.asarray(masks, dtype=bool)
    if masks.ndim != 2 or len(masks) != len(presence):
        raise ValueError("Field masks must align")
    values = []
    for field in masks.T:
        p = float(field.mean())
        if 0 < p < 1:
            entropy = -p * np.log(p) - (1 - p) * np.log(1 - p)
            values.append(binary_mutual_information(presence, field) / entropy)
    if not values:
        raise ValueError("At least one field must vary")
    return np.clip(np.mean(values, axis=0), 0, 1)


def fit_model(x, y):
    if len(np.unique(y)) < 2:
        return None
    return LogisticRegression(C=1, max_iter=2000, class_weight="balanced",
                              solver="liblinear", random_state=7).fit(x, y)


def conditional_author_mi(presence, y, authors, mi_function):
    association = np.zeros(presence.shape[1])
    for label in (0, 1):
        selected = y == label
        if len(np.unique(authors[selected])) > 1:
            association += selected.mean() * mi_function(presence[selected], authors[selected])
    return association


def independent_components(x, rewritten, y, authors, masks):
    n, width = x.shape
    presence, rewrite_presence = x > 0, rewritten > 0
    association = conditional_author_mi(presence, y, authors, binary_mutual_information)
    pair = np.abs(presence.astype(int) - rewrite_presence.astype(int)).mean(axis=0)
    probability = np.zeros(n)
    row_coefficients = np.zeros_like(x)
    votes = []
    for author in np.unique(authors):
        held = authors == author
        fit = ~held
        model = fit_model(x[fit], y[fit])
        if model is None:
            probability[held] = y[fit].mean()
        else:
            probability[held] = model.predict_proba(x[held])[:, 1]
            row_coefficients[held] = model.coef_[0]
            votes.append(np.sign(model.coef_[0]))
    signs = np.asarray(votes) if votes else np.zeros((1, width))
    stability = np.mean(signs == np.sign(signs.sum(axis=0)), axis=0)
    predicted = probability >= 0.5
    wrong = predicted != y
    direction = np.where(predicted, 1.0, -1.0)
    pushes = np.maximum(0, x * row_coefficients * direction[:, None])
    error = pushes[wrong].sum(axis=0) / max(int(wrong.sum()), 1)
    raw = (association, pair, 1 - stability, error)
    components = {name: midranks(values) / width
                  for name, values in zip(NAMES[:4], raw, strict=True)}
    components["structure"] = structural_scores(presence, masks)
    df = presence.sum(axis=0)
    return components, df / (df + 3.0)


def protection_matrix(vectorizer, sources, annotations):
    """Independently implement the documented token-overlap and unknown rules."""
    features = vectorizer.get_feature_names_out()
    feature_tokens = [set(feature.split()) for feature in features]
    tokenize = vectorizer.build_tokenizer()
    preprocess = vectorizer.build_preprocessor()
    result = np.zeros((len(sources), len(features)), dtype=bool)
    for i, source in enumerate(sources):
        facets = annotations[source.pair.row_id]
        if (set(facets) != set(Facet)
                or facets[Facet.FACTS].status != EvidenceStatus.PRESENT
                or any(item.status in (EvidenceStatus.UNKNOWN, EvidenceStatus.UNREVIEWED)
                       for item in facets.values())):
            result[i] = True
            continue
        tokens = set()
        for item in facets.values():
            for span in item.spans:
                tokens.update(tokenize(preprocess(span.text)))
        result[i] = [bool(tokens & feature) for feature in feature_tokens]
    return result


def rank_auc(truth, score):
    """Mann–Whitney AUC with average ties; no sklearn metric call."""
    truth = np.asarray(truth, dtype=bool)
    score = np.asarray(score, dtype=float)
    n_pos = int(truth.sum())
    n_neg = len(truth) - n_pos
    if n_pos == 0 or n_neg == 0:
        raise ValueError("AUC requires positive and negative outcomes")
    return float((midranks(score)[truth].sum() - n_pos * (n_pos + 1) / 2) / (n_pos * n_neg))


def classification_summary(truth, score):
    """Compute pooled classification metrics directly from predictions."""
    truth = np.asarray(truth, dtype=bool)
    score = np.asarray(score, dtype=float)
    if truth.ndim != 1 or truth.shape != score.shape or not len(truth):
        raise ValueError("Classification inputs must be nonempty and aligned")
    if not np.isfinite(score).all() or np.any((score < 0) | (score > 1)):
        raise ValueError("Predictions must be probabilities")
    predicted = score >= .5
    tp = int(np.sum(truth & predicted))
    tn = int(np.sum(~truth & ~predicted))
    fp = int(np.sum(~truth & predicted))
    fn = int(np.sum(truth & ~predicted))
    if not (tp + fn and tn + fp):
        raise ValueError("Both narrative classes are required")
    f1_positive = 2 * tp / (2 * tp + fp + fn)
    f1_negative = 2 * tn / (2 * tn + fp + fn)
    return {
        "macro_f1": (f1_positive + f1_negative) / 2,
        "accuracy": (tp + tn) / len(truth),
        "balanced_accuracy": ((tp / (tp + fn)) + (tn / (tn + fp))) / 2,
        "roc_auc": rank_auc(truth, score),
        "brier": float(np.mean((truth - score) ** 2)),
    }


def serial_examples():
    """Finite arithmetic controls, not fitted noise components or a classifier."""
    terms = np.array([.01, .02, .03, .04, .05])
    fixed_finals = []
    for order in itertools.permutations(range(5)):
        value = 1.0
        for stage in order:
            value *= 1 - terms[stage]
        fixed_finals.append(value)
    trace = [1.0]
    for term in terms:
        trace.append(trace[-1] * (1 - term))

    def dynamic_step(z, stage):
        x, y = z
        if stage == 0:
            return (x * (1 - .5 * y), y)
        if stage == 1:
            return (x, y * (1 - .5 * x))
        if stage == 2:
            return (.95 * x, y)
        if stage == 3:
            return (x, .9 * y)
        return (.98 * x, .96 * y)

    def dynamic_trace(order):
        values = [(1.0, 1.0)]
        for stage in order:
            values.append(dynamic_step(values[-1], stage))
        return values

    orders = list(itertools.permutations(range(5)))
    dynamic_finals = np.asarray([dynamic_trace(order)[-1] for order in orders])
    return {
        "scope": "hand-specified synthetic operators; not fitted components or text",
        "component_attenuations": terms.tolist(),
        "parallel_weight": float(1 - terms.sum()),
        "fixed_serial_trace": trace,
        "fixed_serial_120_orders_min": float(min(fixed_finals)),
        "fixed_serial_120_orders_max": float(max(fixed_finals)),
        "dynamic_forward_trace": dynamic_trace(range(5)),
        "dynamic_reverse_trace": dynamic_trace(reversed(range(5))),
        "dynamic_120_orders_coordinate_min": dynamic_finals.min(axis=0).tolist(),
        "dynamic_120_orders_coordinate_max": dynamic_finals.max(axis=0).tolist(),
        "dynamic_120_orders_distinct_outputs_12_decimals": len({
            tuple(np.round(row, 12)) for row in dynamic_finals
        }),
        "signal_only_factor": 1.4,
        "disjoint_protected_signal_parallel_and_serial_factor": 1.4,
        "hypothetical_overlapping_signal_parallel_factor": 1.25,
        "hypothetical_overlapping_signal_serial_factor": .85 * 1.4,
        "carrier_floor_before_later_attenuation": .85,
        "carrier_floor_after_attenuation": 1.0,
    }


def audit(train, manifest, evidence, reference):
    sources = load_verified_sources(train, manifest)
    annotations = load_blind_evidence(evidence, sources, CONVERTED_TRAIN_SHA256)
    expected = json.loads(reference.read_text(encoding="utf-8"))
    if (expected["experiment_id"] != "EXP-SIGNAL-REPAIR-TRAIN-001"
            or expected["train_sha256"] != CONVERTED_TRAIN_SHA256):
        raise ValueError("Unexpected historical comparison")
    expected = expected["seeds"]["7"]
    folds = _source_folds(sources)
    if len(folds) != 24:
        raise ValueError("Expected 24 held-author-pair folds")
    source_index = {source.pair.row_id: i for i, source in enumerate(sources)}
    held_probabilities = [[] for _ in sources]
    original_fold_auc = []
    distributions = {name: {metric: [] for metric in ("min", "max", "mean", "variance")}
                     for name in NAMES}
    contributions = {name: [] for name in NAMES}
    fold_auc = []
    differing_author_ranks = 0
    max_author_rank_difference = 0.0
    max_author_mi_difference = 0.0
    for fit, held in folds:
        if {s.pair.author for s in fit} & {s.pair.author for s in held}:
            raise ValueError("Outer author leakage")
        vectorizer = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=2)
        x = vectorizer.fit_transform([s.pair.original for s in fit]).toarray()
        rewritten = vectorizer.transform([s.pair.few_shot for s in fit]).toarray()
        held_x = vectorizer.transform([s.pair.original for s in held]).toarray()
        y = np.asarray([int(s.pair.label == "Right-wing") for s in fit])
        held_y = np.asarray([int(s.pair.label == "Right-wing") for s in held])
        authors = np.asarray([s.pair.author for s in fit])
        components, reliability = independent_components(
            x, rewritten, y, authors, np.stack([s.mask for s in fit])
        )
        author_codes = np.unique(authors, return_inverse=True)[1]
        independent_mi = conditional_author_mi(x > 0, y, author_codes, binary_mutual_information)
        library_mi = conditional_author_mi(
            (x > 0).astype(float), y, author_codes,
            lambda b, a: mutual_info_classif(b, a, discrete_features=True, random_state=0),
        )
        library_ranks = midranks(library_mi) / len(library_mi)
        rank_delta = np.abs(components["author_cond"] - library_ranks)
        differing_author_ranks += int(np.count_nonzero(rank_delta))
        max_author_rank_difference = max(max_author_rank_difference, float(rank_delta.max()))
        max_author_mi_difference = max(
            max_author_mi_difference, float(np.max(np.abs(independent_mi - library_mi)))
        )
        for name, vector in components.items():
            for metric, value in (("min", np.min(vector)), ("max", np.max(vector)),
                                  ("mean", np.mean(vector)), ("variance", np.var(vector))):
                distributions[name][metric].append(float(value))
        weighted = np.stack([components[name] * reliability / 5 for name in NAMES])
        protected = protection_matrix(vectorizer, held, annotations)
        eligible = (held_x != 0) & ~protected
        denominator = int(eligible.sum())
        if not denominator:
            raise ValueError("No unprotected held feature occurrences")
        for i, name in enumerate(NAMES):
            contributions[name].append(float((eligible * weighted[i]).sum() / denominator))
        model = fit_model(x, y)
        if model is None:
            raise ValueError("Outer fit must contain both narrative classes")
        probabilities = model.predict_proba(held_x)[:, 1]
        original_fold_auc.append(rank_auc(held_y, probabilities))
        for source, probability in zip(held, probabilities, strict=True):
            held_probabilities[source_index[source.pair.row_id]].append(float(probability))
        margin = (2 * held_y - 1)[:, None] * held_x * model.coef_[0][None, :]
        count = eligible.sum(axis=0)
        harm = np.divide(np.where(eligible, -margin, 0).sum(axis=0), count,
                         out=np.zeros(x.shape[1]), where=count > 0)
        valid = count >= 2
        fold_auc.append(rank_auc(harm[valid] > 0, weighted.sum(axis=0)[valid]))
    summary = {name: {metric: float(np.mean(values)) for metric, values in stats.items()}
               for name, stats in distributions.items()}
    effective = {name: float(np.mean(values)) for name, values in contributions.items()}
    expected_stats = expected["fit_component_distribution"]
    expected_effective = expected["mean_effective_noise_contributions"]["balanced_raw_reference"]
    stat_diffs = [abs(summary[name][metric] - expected_stats[f"raw|{name}"][metric])
                  for name in NAMES for metric in ("min", "max", "mean", "variance")]
    effect_diffs = [abs(effective[name] - expected_effective[name]) for name in NAMES]
    auc = float(np.mean(fold_auc))
    expected_auc = expected["held_noise_harm_auc"]["balanced_raw_reference"]["mean"]
    if any(not values for values in held_probabilities):
        raise ValueError("Each source must have held-author predictions")
    pooled = np.asarray([np.mean(values) for values in held_probabilities])
    original = classification_summary(
        [source.pair.label == "Right-wing" for source in sources], pooled
    )
    original["mean_fold_auc"] = float(np.mean(original_fold_auc))
    expected_original = expected["metrics"]["Original"]
    baseline_diff = {key: abs(value - expected_original[key]) for key, value in original.items()}
    return {
        "audit_id": "AUDIT-FORMULA-INDEPENDENT-TRAIN-001",
        "scope": "verified 96 Train sources, 24 held-author-pair folds; no Development or Test",
        "reference_experiment": "EXP-SIGNAL-REPAIR-TRAIN-001, seed 7, balanced_raw_reference",
        "sha256": {
            name: hashlib.sha256(path.read_bytes()).hexdigest()
            for name, path in {
                "train": train, "manifest": manifest, "evidence": evidence,
                "reference": reference, "audit_script": Path(__file__),
            }.items()
        },
        "component_distribution": summary,
        "mean_effective_contributions": effective,
        "held_margin_harm_auc": auc,
        "original_classification_reproduction": {
            "independent_metrics": original,
            "absolute_differences_from_published": baseline_diff,
            "all_within_tolerance": bool(max(baseline_diff.values()) <= 1e-10),
        },
        "serial_arithmetic": serial_examples(),
        "comparison": {
            "expected_held_margin_harm_auc": expected_auc,
            "auc_absolute_difference": abs(auc - expected_auc),
            "max_distribution_absolute_difference": max(stat_diffs),
            "max_effective_contribution_absolute_difference": max(effect_diffs),
            "tolerance": 1e-10,
            "component_statistics_within_tolerance": bool(max(stat_diffs) <= 1e-10),
            "effective_contributions_within_tolerance": bool(max(effect_diffs) <= 1e-10),
            "author_rank_different_feature_fold_occurrences": differing_author_ranks,
            "max_author_rank_absolute_difference": max_author_rank_difference,
            "max_raw_author_mi_absolute_difference_nats": max_author_mi_difference,
        },
        "limitations": [
            "Not a semantic noise ground truth: AUC uses held-label linear-margin harm proxy.",
            "The same validated input loader, author folds, TF-IDF and logistic solver are reused.",
            "Ranks, count-based MI, span mapping, score aggregation and AUC are independently implemented.",
            "Inner OOF classifier uses vocabulary and IDF fit on the whole outer-fit partition.",
            "No new serial classifier, selection, semantic preservation or independent test was evaluated.",
        ],
        "software": {"python": platform.python_version(), "numpy": np.__version__,
                     "scipy": scipy.__version__, "sklearn": sklearn.__version__},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("train", "manifest", "evidence", "reference", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError("Use a fresh aggregate output")
    result = audit(args.train, args.manifest, args.evidence, args.reference)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print("Independent Train audit aggregate saved")


if __name__ == "__main__":
    main()
