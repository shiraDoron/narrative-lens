"""Replay fixed legacy configurations on the same outer folds."""
import argparse
import json
import sys
from dataclasses import asdict
from collections import defaultdict
from functools import lru_cache
from unittest.mock import patch

import numpy as np
from scipy.sparse import csr_matrix
from sklearn.metrics import mutual_info_score
from pathlib import Path

from run import ROOT, OuterRecord, binary, leave_pair_of_authors_out_folds, load_train_dev_pairs
from neutralization.evaluation.matched_metrics import metrics

LEGACY = ROOT / "artifacts/experiments/independent_evaluation/feature_noise_neutralization"
sys.path.insert(0, str(LEGACY))
import feature_noise_neutralization as v1
import feature_noise_v2 as v2


def legacy_rows(pairs):
    return [{"id": p.row_id, "author": p.author, "label": p.label,
             "text": {"Original": p.original, "FewShot": p.few_shot}} for p in pairs]


def cached_discrete_mi(x: np.ndarray, y: np.ndarray, *, discrete_features: bool,
                       random_state: int) -> np.ndarray:
    """Reuse the exact sklearn score for features with the same binary contingency table."""
    if discrete_features is not True or not np.all(np.isin(x, (0, 1))):
        raise ValueError("The legacy cache requires discrete binary features")
    labels = np.unique(y)
    mask = [y == label for label in labels]
    present_by_group = np.array([x[group].sum(axis=0) for group in mask], dtype=np.int64).T
    totals = np.array([group.sum() for group in mask], dtype=np.int64)
    unique, lookup = np.unique(present_by_group, axis=0, return_inverse=True)
    scores = [mutual_info_score(None, None, contingency=csr_matrix(np.stack((totals - row, row))))
              for row in unique]
    return np.asarray(scores)[lookup]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("derived", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--nested", action="store_true", help="Re-select removal ratios inside each outer fit")
    parser.add_argument("--cache-discrete-mi", action="store_true",
                        help="Reuse exact sklearn MI for repeated binary contingency tables")
    args = parser.parse_args()
    if not args.out.resolve().is_relative_to((ROOT / "local").resolve()):
        parser.error("Write prediction rows under ignored local/")
    pairs, _ = load_train_dev_pairs(args.derived / "cohort_train_dev.csv", args.derived / "corpus_train_dev.jsonl")
    train = [p for p in pairs if p.split == "train"]
    results = []

    @lru_cache(maxsize=128)
    def states(authors: frozenset[str]):
        rows = legacy_rows([p for p in train if p.author in authors])
        if args.cache_discrete_mi:
            with patch.object(v1, "mutual_info_classif", cached_discrete_mi), patch.object(
                v2, "mutual_info_classif", cached_discrete_mi
            ):
                return v1.fit_state(rows), v2.fit_state(rows)
        return v1.fit_state(rows), v2.fit_state(rows)

    def predict(fit, held):
        s1, s2 = states(frozenset(p.author for p in fit))
        te = legacy_rows(held)
        for strength in (0.1, 0.25, 0.5):
            yield f"legacy_v1_remove_{strength}", v1.predict("remove", s1, te, round(strength * s1.X.shape[1]))
            yield f"legacy_v2_remove_{strength}", v2.predict(s2, te, {"method": "hard_remove", "param": strength})

    for fold, (fit, held) in enumerate(leave_pair_of_authors_out_folds(train)):
        variants = dict(predict(fit, held))
        if args.nested:
            probabilities = defaultdict(list)
            labels = []
            for inner_fit, inner_held in leave_pair_of_authors_out_folds(fit):
                labels.extend(binary(inner_held))
                for name, scores in predict(inner_fit, inner_held):
                    probabilities[name].extend(scores)
            values = {name: metrics(np.asarray(labels), np.asarray(p)) for name, p in probabilities.items()}
            for version in ("v1", "v2"):
                best = max((name for name in values if f"legacy_{version}_" in name),
                           key=lambda name: (round(values[name]["macro_f1"], 12), -values[name]["brier"]))
                variants[f"nested|legacy_{version}_remove"] = variants[best]
        for name, scores in variants.items():
            results.extend(OuterRecord(fold, name, p.row_id, p.author, int(y), float(score))
                           for p, y, score in zip(held, binary(held), scores, strict=True))
        print(f"Legacy {'nested' if args.nested else 'fixed'} fold {fold + 1}", flush=True)
    args.out.write_text(json.dumps([asdict(r) for r in results]), encoding="utf-8")


if __name__ == "__main__":
    main()
