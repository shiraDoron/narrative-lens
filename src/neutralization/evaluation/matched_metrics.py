"""Matched-fold estimands and source-level pooling."""
from collections import defaultdict
from collections.abc import Sequence

import numpy as np
from sklearn.metrics import roc_auc_score

from neutralization.evaluation.protocol import OuterRecord


def metrics(y: np.ndarray, p: np.ndarray) -> dict[str, float | None]:
    true = np.asarray(y, dtype=bool)
    p = np.asarray(p, dtype=float)
    if not np.all(np.isfinite(p) & (p >= 0) & (p <= 1)):
        raise ValueError("Scores must be finite probabilities")
    pred = p >= 0.5
    tp, tn = int(np.sum(true & pred)), int(np.sum(~true & ~pred))
    fp, fn = int(np.sum(~true & pred)), int(np.sum(true & ~pred))
    positives, negatives = tp + fn, tn + fp
    mcc_denominator = np.sqrt((tp + fp) * positives * negatives * (tn + fn))
    return {
        "auc": float(roc_auc_score(true, p)) if positives and negatives else None,
        "macro_f1": tn / max(2 * tn + fn + fp, 1) + tp / max(2 * tp + fn + fp, 1),
        "accuracy": (tp + tn) / len(true),
        "balanced_accuracy": (tp / positives + tn / negatives) / 2 if positives and negatives else None,
        "mcc": float((tp * tn - fp * fn) / mcc_denominator) if mcc_denominator else 0.0,
        "brier": float(np.mean((p - true) ** 2)),
    }


def pair_auc_components(folds: Sequence[Sequence[OuterRecord]]) -> dict[str, dict[str, float | int | None]]:
    """Partition positive-negative comparisons by whether both texts share an author."""
    counts = {"same_author": 0, "different_authors": 0}
    credit = {"same_author": 0.0, "different_authors": 0.0}
    for rows in folds:
        pos, neg = [r for r in rows if r.y == 1], [r for r in rows if r.y == 0]
        for right in pos:
            for left in neg:
                key = "same_author" if right.author == left.author else "different_authors"
                counts[key] += 1
                credit[key] += float(right.p_right > left.p_right) + 0.5 * float(right.p_right == left.p_right)
    return {key: {"pairs": n, "auc": credit[key] / n if n else None} for key, n in counts.items()}


def summarize(records: Sequence[OuterRecord]) -> dict:
    """Require matched keys and summarize both within-fold and pooled scores."""
    methods = defaultdict(list)
    for r in records:
        methods[r.method].append(r)
    ref = methods["nested|original"]
    keys = {(r.fold, r.row_id, r.y, r.author) for r in ref}
    reference = {fold: metrics([r.y for r in ref if r.fold == fold],
                               np.array([r.p_right for r in ref if r.fold == fold]))
                 for fold in sorted({r.fold for r in ref})}
    summary = {}
    for name, values in methods.items():
        if len(values) != len(keys) or {(r.fold, r.row_id, r.y, r.author) for r in values} != keys:
            raise ValueError(f"Incompatible prediction coverage in {name}")
        folds, sources = defaultdict(list), defaultdict(list)
        for r in values:
            folds[r.fold].append(r)
            sources[r.row_id].append(r)
        pooled = [(group[0], np.mean([r.p_right for r in group])) for group in sources.values()]
        by_author = defaultdict(list)
        for row, p in pooled:
            by_author[row.author].append((row.y, p))
        scores = metrics([r.y for r, _ in pooled], np.array([p for _, p in pooled]))
        by_fold = {fold: metrics([r.y for r in rows], np.array([r.p_right for r in rows]))
                   for fold, rows in folds.items()}
        aucs = [m["auc"] for m in by_fold.values() if m["auc"] is not None]
        summary[name] = {
            "pooled": scores,
            "fold_rows_pool": metrics([r.y for r in values], np.array([r.p_right for r in values])), "mean_fold_auc": float(np.mean(aucs)), "median_fold_auc": float(np.median(aucs)),
            "folds": by_fold,
            "pair_auc_components": pair_auc_components(list(folds.values())),
            "fold_delta_vs_original": {k: {m: v - reference[k][m] for m, v in s.items() if v is not None}
                                       for k, s in by_fold.items()},
            "per_author": {a: {"n": len(group), **metrics(*[np.array(v) for v in zip(*group)])}
                           for a, group in by_author.items()},
        }
    # Rank nested family choices and fixed supplemental arms, without ranking grid variants twice.
    ranked = [name for name in summary if name.startswith("nested|") or "|" not in name]
    for name in ranked:
        cur = summary[name]
        cur["rank_pooled_auc"] = 1 + sum(summary[k]["pooled"]["auc"] > cur["pooled"]["auc"] for k in ranked)
        cur["rank_mean_fold_auc"] = 1 + sum(summary[k]["mean_fold_auc"] > cur["mean_fold_auc"] for k in ranked)
        cur["rank_fold_rows_pool_auc"] = 1 + sum(
            summary[k]["fold_rows_pool"]["auc"] > cur["fold_rows_pool"]["auc"] for k in ranked
        )
        cur["rank_change_to_mean_fold"] = cur["rank_fold_rows_pool_auc"] - cur["rank_mean_fold_auc"]
    return summary
