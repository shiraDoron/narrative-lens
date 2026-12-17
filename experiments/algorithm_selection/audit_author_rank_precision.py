"""Audit author-rank numerical ties on verified Train, without serial experiments."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import sys
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

import numpy as np
import scipy
import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.feature_selection import mutual_info_classif

from experiments.algorithm_selection.audit_formula_independent import (
    NAMES,
    binary_mutual_information,
    classification_summary,
    conditional_author_mi,
    fit_model,
    independent_components,
    midranks,
    protection_matrix,
    rank_auc,
)
from experiments.algorithm_selection.prepare_recovered_train import CONVERTED_TRAIN_SHA256
from experiments.algorithm_selection.run_contextual import _source_folds, load_verified_sources
from experiments.algorithm_selection.run_signal import load_blind_evidence

PROTOCOL_SHA256 = "ce6eb0b5acbb372ea01af6ac8f65b8d0457f58bd4de0c44d4fa9b635741cbf87"
AUDIT_ID = "AUDIT-AUTHOR-RANK-PRECISION-TRAIN-002"


def exact_conditional_keys(presence, labels, authors):
    """Return exact positive rational keys whose logarithms rank empirical CMI."""
    presence = np.asarray(presence, dtype=bool)
    labels = np.asarray(labels)
    authors = np.asarray(authors)
    if presence.ndim != 2 or labels.shape != (len(presence),) or authors.shape != labels.shape:
        raise ValueError("Presence, labels and authors must align")
    if len(presence) == 0 or presence.shape[1] == 0:
        raise ValueError("At least one row and feature are required")
    blocks = []
    for label in np.unique(labels):
        by_label = labels == label
        rows = presence[by_label]
        codes = authors[by_label]
        blocks.append((rows, [codes == author for author in np.unique(codes)]))
    cache = {}
    keys = []
    for col in range(presence.shape[1]):
        signature = tuple(
            (len(rows), int(rows[:, col].sum()),
             tuple((int(group.sum()), int(rows[group, col].sum())) for group in groups))
            for rows, groups in blocks
        )
        if signature not in cache:
            value = Fraction(1)
            for ny, present, groups in signature:
                for na, ka in groups:
                    for joint, marginal in ((ka, present), (na - ka, ny - present)):
                        if joint:
                            value *= Fraction(joint * ny, na * marginal) ** joint
            cache[signature] = value
        keys.append(cache[signature])
    return keys


def exact_midranks(keys):
    """Normalized average ranks using exact equality and ordering of rational keys."""
    if not keys:
        raise ValueError("At least one key is required")
    order = sorted(range(len(keys)), key=keys.__getitem__)
    ranks = np.empty(len(keys), dtype=float)
    start = 0
    while start < len(order):
        end = start + 1
        while end < len(order) and keys[order[end]] == keys[order[start]]:
            end += 1
        ranks[order[start:end]] = (start + 1 + end) / (2 * len(order))
        start = end
    return ranks


def top_set(score):
    """Frozen diagnostic top 10%; index order resolves exact score ties."""
    count = math.ceil(.1 * len(score))
    return set(np.argsort(-score, kind="stable")[:count].tolist())


def audit(train, manifest, evidence, protocol):
    doc = protocol.read_text(encoding="utf-8")
    frozen = doc.split("## 9.", 1)[1].split("\n## ", 1)[0].strip()
    if hashlib.sha256(frozen.encode("utf-8")).hexdigest() != PROTOCOL_SHA256:
        raise ValueError("The frozen audit protocol does not match")
    sources = load_verified_sources(train, manifest)
    annotations = load_blind_evidence(evidence, sources, CONVERTED_TRAIN_SHA256)
    folds = _source_folds(sources)
    if len(folds) != 24:
        raise ValueError("Expected 24 fixed Train folds")
    indices = {source.pair.row_id: i for i, source in enumerate(sources)}
    differences = defaultdict(int)
    unique_features = {"historical_vs_independent": set(), "historical_vs_exact": set()}
    effects = {name: defaultdict(float) for name in ("balanced", "author_only")}
    probabilities = {
        name: {version: [[] for _ in sources] for version in ("historical", "exact")}
        for name in effects
    }
    fold_auc = {name: {version: [] for version in ("historical", "exact")} for name in effects}
    for fold_number, (fit, held) in enumerate(folds, 1):
        if {s.pair.author for s in fit} & {s.pair.author for s in held}:
            raise ValueError("Outer author leakage")
        vectorizer = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=2)
        x = vectorizer.fit_transform([s.pair.original for s in fit]).toarray()
        rewritten = vectorizer.transform([s.pair.few_shot for s in fit]).toarray()
        held_x = vectorizer.transform([s.pair.original for s in held]).toarray()
        y = np.asarray([int(s.pair.label == "Right-wing") for s in fit])
        held_y = np.asarray([s.pair.label == "Right-wing" for s in held])
        authors = np.asarray([s.pair.author for s in fit])
        codes = np.unique(authors, return_inverse=True)[1]
        presence = x > 0
        raw_ind = conditional_author_mi(presence, y, codes, binary_mutual_information)
        raw_hist = conditional_author_mi(
            presence.astype(float), y, codes,
            lambda b, a: mutual_info_classif(b, a, discrete_features=True, random_state=0),
        )
        historical = midranks(raw_hist) / len(raw_hist)
        independent = midranks(raw_ind) / len(raw_ind)
        keys = exact_conditional_keys(presence, y, codes)
        exact = exact_midranks(keys)
        features = vectorizer.get_feature_names_out()
        for label, other in (("historical_vs_independent", independent),
                             ("historical_vs_exact", exact),
                             ("independent_vs_exact", exact)):
            baseline = independent if label == "independent_vs_exact" else historical
            changed = baseline != other
            differences[label + "_feature_fold_occurrences"] += int(changed.sum())
            differences[label + "_affected_folds"] += int(changed.any())
            if label in unique_features:
                unique_features[label].update(features[changed].tolist())
            differences[label + "_max_rank_delta"] = max(
                differences[label + "_max_rank_delta"], float(np.max(np.abs(baseline - other)))
            )
        groups = defaultdict(list)
        for idx, key in enumerate(keys):
            groups[key].append(idx)
        split_groups = [group for group in groups.values()
                        if len(group) > 1 and len(set(raw_hist[group])) > 1]
        differences["exact_tie_groups_split_by_historical_float"] += len(split_groups)
        differences["features_in_split_exact_ties"] += sum(map(len, split_groups))
        tied_features = {idx for group in groups.values() if len(group) > 1 for idx in group}
        differences["historical_exact_rank_differences_in_exact_ties"] += int(sum(
            historical[idx] != exact[idx] for idx in tied_features
        ))
        differences["historical_independent_rank_differences_in_exact_ties"] += int(sum(
            historical[idx] != independent[idx] for idx in tied_features
        ))
        differences["max_historical_independent_mi_delta"] = max(
            differences["max_historical_independent_mi_delta"],
            float(np.max(np.abs(raw_hist - raw_ind))),
        )
        components, reliability = independent_components(
            x, rewritten, y, authors, np.stack([s.mask for s in fit])
        )
        p_fit = protection_matrix(vectorizer, fit, annotations)
        p_held = protection_matrix(vectorizer, held, annotations)
        for name, author_weight in (("balanced", .2), ("author_only", 1.0)):
            other = (sum(components[n] for n in NAMES[1:]) / 5
                     if name == "balanced" else np.zeros(x.shape[1]))
            global_hist = reliability * (other + author_weight * historical)
            global_exact = reliability * (other + author_weight * exact)
            effect = effects[name]
            effect["top10_changed_folds"] += int(top_set(global_hist) != top_set(global_exact))
            effect["top10_symmetric_difference_feature_fold_occurrences"] += len(
                top_set(global_hist) ^ top_set(global_exact)
            )
            for dataset, matrix, protected in (("fit", x, p_fit), ("held", held_x, p_held)):
                delta = (global_hist - global_exact)[None, :] * (~protected) * (matrix != 0)
                effect[dataset + "_present_feature_occurrences"] += int((matrix != 0).sum())
                effect[dataset + "_changed_noise_occurrences"] += int(np.count_nonzero(delta))
                effect[dataset + "_max_abs_noise_and_weight_delta"] = max(
                    effect[dataset + "_max_abs_noise_and_weight_delta"], float(np.max(np.abs(delta)))
                )
            for version, score in (("historical", global_hist), ("exact", global_exact)):
                model = fit_model(x * (1 - (~p_fit) * score), y)
                if model is None:
                    raise ValueError("Both fit labels are required")
                pred = model.predict_proba(held_x * (1 - (~p_held) * score))[:, 1]
                fold_auc[name][version].append(rank_auc(held_y, pred))
                for source, value in zip(held, pred, strict=True):
                    probabilities[name][version][indices[source.pair.row_id]].append(float(value))
        print(f"Processed fixed Train fold {fold_number}/24", file=sys.stderr, flush=True)
    classification = {}
    truth = np.asarray([s.pair.label == "Right-wing" for s in sources])
    for name in effects:
        history = probabilities[name]["historical"]
        exact = probabilities[name]["exact"]
        if any(not values for values in history + exact):
            raise ValueError("Missing held predictions")
        h = np.asarray([np.mean(values) for values in history])
        e = np.asarray([np.mean(values) for values in exact])
        h_occ = np.asarray([v for values in history for v in values])
        e_occ = np.asarray([v for values in exact for v in values])
        values = {}
        for version, pred in (("historical", h), ("exact", e)):
            values[version] = classification_summary(truth, pred)
            values[version]["mean_fold_auc"] = float(np.mean(fold_auc[name][version]))
        classification[name] = {
            "metrics": values,
            "held_prediction_occurrences": len(h_occ),
            "max_abs_held_occurrence_probability_delta": float(np.max(np.abs(h_occ - e_occ))),
            "changed_held_probability_occurrences_over_1e-12": int((np.abs(h_occ - e_occ) > 1e-12).sum()),
            "changed_held_decisions": int(((h_occ >= .5) != (e_occ >= .5)).sum()),
            "max_abs_pooled_probability_delta": float(np.max(np.abs(h - e))),
            "changed_pooled_predictions": int(((h >= .5) != (e >= .5)).sum()),
        }
    return {
        "audit_id": AUDIT_ID,
        "protocol_sha256": PROTOCOL_SHA256,
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "input_sha256": {
            name: hashlib.sha256(path.read_bytes()).hexdigest()
            for name, path in (("train", train), ("manifest", manifest), ("evidence", evidence))
        },
        "software": {"python": platform.python_version(), "numpy": np.__version__,
                     "scipy": scipy.__version__, "sklearn": sklearn.__version__},
        "scope": "96 verified Train sources; 24 author-pair folds; no Development or Test",
        "rank_differences": dict(differences),
        "unique_feature_counts": {name: len(features) for name, features in unique_features.items()},
        "fixed_parallel_effects": {name: dict(values) for name, values in effects.items()},
        "classification": classification,
        "limitations": [
            "Fit vocabulary and logistic solver are shared; other components and protection "
            "are independent calculations fixed across both rankings.",
            "Fixed parallel diagnostic candidates, not nested historical candidate selection.",
            "Top-ten-percent feature sets are diagnostic only, not historical soft-weight selection.",
            "AI annotations are not human validation; no semantic preservation claim.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("train", "manifest", "evidence", "protocol", "out"):
        parser.add_argument(f"--{arg}", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError("Use a fresh aggregate output")
    result = audit(args.train, args.manifest, args.evidence, args.protocol)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print("Aggregate Train rank-precision audit saved")


if __name__ == "__main__":
    main()
