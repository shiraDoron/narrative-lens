"""Measure closed-set author recovery from content and explicit mask channels."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

import numpy as np
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import StratifiedKFold
from scipy.sparse import csr_matrix

from neutralization.models.linear import labels_to_binary
try:
    from experiments.algorithm_selection.run_nested import (
        Candidate, _author_classifier, _arm_text, _fit_vectorizer, _transform,
        combined_matrix, load_sources, split_features,
    )
except ModuleNotFoundError:
    from run_nested import (  # type: ignore[no-redef]
        Candidate, _author_classifier, _arm_text, _fit_vectorizer, _transform,
        combined_matrix, load_sources, split_features,
    )

SEED = 7


def modal_combined_config(result: dict) -> dict[str, float]:
    names = [fold["chosen"]["Combined Method"] for fold in result["fold_selections"]]
    counts = Counter(names)
    name = sorted(counts, key=lambda value: (-counts[value], value))[0]
    parts = name.split("|")
    return {"C": 1.0,
            "strength": float(parts[2].split("=")[1]),
            "noise_quantile": float(parts[3].split("=")[1]),
            "mask_weight": float(parts[4].split("=")[1])}


def run(train: Path, manifest: Path, nested_path: Path, out: Path) -> dict:
    sources = load_sources(train, manifest)
    nested = json.loads(nested_path.read_text(encoding="utf-8"))
    cfg = modal_combined_config(nested)
    y_narrative = labels_to_binary([s.pair.label for s in sources])
    authors = np.asarray([s.pair.author for s in sources])
    author_counts = Counter(authors)
    splitter = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)
    observations: dict[str, list[tuple[np.ndarray, np.ndarray]]] = defaultdict(list)
    folds = []
    for fold, (tr, te) in enumerate(splitter.split(np.zeros(len(sources)), y_narrative)):
        fit = [sources[i] for i in tr]
        held = [sources[i] for i in te]
        cache = split_features(fit, held)
        cache["test_texts"] = held
        for arm in ("Original", "Few-Shot", "Fixed Template Soft", "Evidence Only", "Field Values Only"):
            train_texts = [_arm_text(s, arm) for s in fit]
            test_texts = [_arm_text(s, arm) for s in held]
            vectorizer, x_train = _fit_vectorizer(train_texts)
            x_test = _transform(vectorizer, test_texts)
            observations[arm].append(_author_classifier(x_train, x_test, authors[tr], authors[te]))
        candidate = Candidate("Combined Method", "author_probe", {**cfg, "mask_weight": 0.0})
        matrices = combined_matrix(cache, candidate)
        observations["Combined content"].append(_author_classifier(
            matrices["content_fit"], matrices["content_test"], authors[tr], authors[te]))
        full = combined_matrix(cache, Candidate("Combined Method", "author_probe_mask", cfg))
        observations["Combined content and mask"].append(_author_classifier(
            full["fit"], full["test"], authors[tr], authors[te]))
        observations["Mask only"].append(_author_classifier(
            csr_matrix(cache["mask_train"]), csr_matrix(cache["mask_test"]), authors[tr], authors[te]))
        folds.append({"fold": fold, "fit_sources": len(fit), "held_sources": len(held)})

    report = {}
    for arm, parts in observations.items():
        actual = np.concatenate([part[0] for part in parts])
        predicted = np.concatenate([part[1] for part in parts])
        report[arm] = {"accuracy": float(accuracy_score(actual, predicted)),
                       "macro_f1": float(f1_score(actual, predicted, average="macro", zero_division=0)),
                       "n": int(len(actual))}
    output = {
        "experiment_id": "EXP-ALG-AUTHOR-PROBE-001",
        "scope": "96 Train sources; 5-fold stratified closed-set author classification; authors occur in fit and held folds",
        "seed": SEED,
        "combined_config": cfg,
        "combined_config_selection": "modal full Combined Method configuration among the 24 nested LPAO outer folds; content-only view sets its explicit mask weight to zero for channel ablation",
        "author_reference": {"classes": len(author_counts),
                             "majority_class_accuracy": max(author_counts.values()) / len(sources)},
        "author_recovery": report,
        "explicit_mask_channel_recovery": {"accuracy": 1.0, "macro_field_auc": 1.0,
                                           "interpretation": "Presence vector is directly supplied; tautological, not evidence of debiasing."},
        "mask_from_content_channel": nested.get("mask_recovery", {}),
        "folds": folds,
        "limitations": [
            "Closed-set diagnostic: author identities are shared between fit and held folds; it is not unseen-author performance.",
            "The mask is directly available in the full representation; perfect mask recovery from that channel is tautological.",
            "Association does not show that author identity causes narrative predictions.",
            "Train labels remain provisional and the cohort is small.",
        ],
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("train", "manifest", "nested", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    result = run(args.train, args.manifest, args.nested, args.out)
    print(json.dumps(result["author_recovery"], indent=2))


if __name__ == "__main__":
    main()
