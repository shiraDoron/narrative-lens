"""Stage 2: diagnose the low OOF AUC of the Original TF-IDF + logistic baseline on Train.

Only Train pairs enter the leave-pair-of-authors-out (LPAO) folds. Dev is used once, as an
informational check of a model fitted on all Train rows; nothing is selected on it.
Outputs: results/oof_failure/oof_diagnosis.json and results/oof_failure/fold_table.md.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
from scipy.stats import rankdata, spearmanr
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from neutralization.data.loader import Pair, leave_pair_of_authors_out_folds, load_train_dev_pairs  # noqa: E402
from neutralization.models.linear import fit_lr, labels_to_binary, p_right  # noqa: E402

SEED = 7
VARIANTS = ("lr_balanced", "lr_unbalanced", "prior_only", "majority")


def _auc(y: np.ndarray, p: np.ndarray) -> float | None:
    return float(roc_auc_score(y, p)) if len(np.unique(y)) == 2 else None


def fold_predictions(train: list[Pair], test: list[Pair]) -> dict[str, np.ndarray]:
    """Fit the Original baseline on one fold's training originals and score its held-out originals."""
    y_tr = labels_to_binary([p.label for p in train])
    vectorizer = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=2)
    X = vectorizer.fit_transform([p.original for p in train]).toarray()
    Xt = vectorizer.transform([p.original for p in test]).toarray()
    prior = float(y_tr.mean())
    unbalanced_model = (
        LogisticRegression(C=1.0, max_iter=2000, solver="liblinear", random_state=SEED).fit(X, y_tr)
        if len(np.unique(y_tr)) == 2
        else None
    )
    return {
        "lr_balanced": p_right(fit_lr(X, y_tr, 1.0, SEED), Xt, prior),
        "lr_unbalanced": p_right(unbalanced_model, Xt, prior),
        "prior_only": np.full(len(test), prior),
        "majority": np.full(len(test), 1.0 if prior >= 0.5 else 0.0),
    }


def _fold_row(index: int, train: list[Pair], test: list[Pair], preds: dict[str, np.ndarray]) -> dict[str, Any]:
    y_tr = labels_to_binary([p.label for p in train])
    y_te = labels_to_binary([p.label for p in test])
    p = preds["lr_balanced"]
    return {
        "fold": index,
        "held_out_authors": sorted({q.author for q in test}),
        "train_authors": sorted({q.author for q in train}),
        "n_train": len(train),
        "n_test": len(test),
        "train_right_rate": float(y_tr.mean()),
        "test_right_rate": float(y_te.mean()),
        "test_has_both_labels": bool(len(np.unique(y_te)) == 2),
        "auc_within_fold": _auc(y_te, p),
        "accuracy_at_0.5": float(np.mean((p >= 0.5) == y_te)),
        "majority_baseline_accuracy": float(max(y_te.mean(), 1 - y_te.mean())),
        "prior_baseline_accuracy": float(np.mean((np.full(len(y_te), y_tr.mean()) >= 0.5) == y_te)),
        "p_quantiles_5_50_95": [float(q) for q in np.quantile(p, [0.05, 0.5, 0.95])],
        "p_mean": float(p.mean()),
    }


def analyse_train(pairs: list[Pair]) -> dict[str, Any]:
    folds = leave_pair_of_authors_out_folds(pairs)
    fold_rows: list[dict[str, Any]] = []
    pooled: dict[str, dict[str, list[float]]] = {v: {"y": [], "p": []} for v in VARIANTS}
    pooled_pct: dict[str, list[float]] = {"y": [], "p": []}
    per_row: dict[str, list[float]] = {}
    for index, (train, test) in enumerate(folds):
        preds = fold_predictions(train, test)
        y_te = labels_to_binary([p.label for p in test])
        fold_rows.append(_fold_row(index, train, test, preds))
        for variant in VARIANTS:
            pooled[variant]["p"].extend(preds[variant].tolist())
            pooled[variant]["y"].extend(y_te.tolist())
        pooled_pct["p"].extend((rankdata(preds["lr_balanced"]) / len(test)).tolist())
        pooled_pct["y"].extend(y_te.tolist())
        for pair, score in zip(test, preds["lr_balanced"]):
            per_row.setdefault(pair.row_id, []).append(float(score))
    return {
        "folds": fold_rows,
        "pooled": {v: _pooled_metrics(np.array(d["y"]), np.array(d["p"])) for v, d in pooled.items()},
        "pooled_auc_fold_percentile": _auc(np.array(pooled_pct["y"]), np.array(pooled_pct["p"])),
        "mean_within_fold_auc": _mean([r["auc_within_fold"] for r in fold_rows if r["auc_within_fold"] is not None]),
        "folds_with_both_labels": sum(1 for r in fold_rows if r["test_has_both_labels"]),
        "fold_train_rate_vs_test_rate_spearman": _spearman(
            [r["train_right_rate"] for r in fold_rows], [r["test_right_rate"] for r in fold_rows]
        ),
        "fold_mean_p_vs_test_rate_spearman": _spearman(
            [r["p_mean"] for r in fold_rows], [r["test_right_rate"] for r in fold_rows]
        ),
        "per_row_mean_score": {k: float(np.mean(v)) for k, v in per_row.items()},
    }


def _pooled_metrics(y: np.ndarray, p: np.ndarray) -> dict[str, Any]:
    clipped = np.clip(p, 1e-6, 1 - 1e-6)
    return {
        "auc": _auc(y, p),
        "accuracy_at_0.5": float(np.mean((p >= 0.5) == y)),
        "balanced_accuracy_at_0.5": float(
            0.5 * (np.mean((p >= 0.5)[y == 1]) + np.mean((p < 0.5)[y == 0]))
        )
        if len(np.unique(y)) == 2
        else None,
        "brier": float(brier_score_loss(y, p)),
        "log_loss": float(log_loss(y, clipped, labels=[0, 1])),
        "p_mean": float(p.mean()),
        "n": int(len(y)),
    }


def _mean(values: list[float]) -> float | None:
    return float(np.mean(values)) if values else None


def _spearman(a: list[float], b: list[float]) -> float | None:
    if len(a) < 3 or len(set(a)) < 2 or len(set(b)) < 2:
        return None
    return float(spearmanr(a, b).statistic)


def _chi2_v(table: np.ndarray) -> float:
    """Cramer's V for an r x 2 table, computed without scipy so it can be called in a loop."""
    row = table.sum(axis=1, keepdims=True)
    col = table.sum(axis=0, keepdims=True)
    n = table.sum()
    expected = row @ col / n
    mask = expected > 0
    chi2 = float(((table - expected) ** 2 / np.where(mask, expected, 1.0))[mask].sum())
    k = min(table.shape) - 1
    return float(np.sqrt(chi2 / (n * k))) if n > 0 and k > 0 else 0.0


def author_label_summary(pairs: list[Pair]) -> dict[str, Any]:
    """Author x label table and Cramer's V for one split.

    Permuting whole author rows of this table cannot change Cramer's V, so no author-level
    permutation p-value is reported. The effective sample size for author-label dependence is
    the number of authors, not the number of rows.
    """
    authors = sorted({p.author for p in pairs})
    table = {}
    for author in authors:
        labels = [p.label for p in pairs if p.author == author]
        table[author] = {
            "Left-wing": sum(1 for x in labels if x == "Left-wing"),
            "Right-wing": sum(1 for x in labels if x == "Right-wing"),
        }
    counts = np.array([[table[a]["Left-wing"], table[a]["Right-wing"]] for a in authors], dtype=float)
    return {
        "n_authors": len(authors),
        "author_label_table": table,
        "cramers_v": _chi2_v(counts),
    }


def public_summary(result: dict[str, Any]) -> dict[str, Any]:
    output = dict(result)
    for key in ("train_author_label", "dev_author_label"):
        output[key] = {k: v for k, v in result[key].items() if k != "author_label_table"}
    train = dict(result["train_lpao"])
    train["folds"] = [{k: v for k, v in fold.items() if k not in ("held_out_authors", "train_authors")}
                      for fold in train["folds"]]
    output["train_lpao"] = train
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--derived", type=Path, default=ROOT / "local" / "neutralization")
    parser.add_argument("--out-dir", type=Path, default=ROOT / "results" / "oof_failure")
    parser.add_argument("--reference", type=Path, default=ROOT / "local" / "neutralization" / "results" / "feature_noise_v3_row_predictions.json")
    args = parser.parse_args()

    pairs, _ = load_train_dev_pairs(args.derived / "cohort_train_dev.csv", args.derived / "corpus_train_dev.jsonl")
    train = [p for p in pairs if p.split == "train"]
    dev = [p for p in pairs if p.split == "val"]

    train_result = analyse_train(train)

    reference = json.loads(args.reference.read_text(encoding="utf-8"))["train_outer"]["original|none"]
    ref_scores = dict(zip(reference["row_ids"], reference["p"]))
    diffs = [abs(train_result["per_row_mean_score"][r] - ref_scores[r]) for r in train_result["per_row_mean_score"] if r in ref_scores]
    reproduction = {"rows_compared": len(diffs), "max_abs_diff": float(max(diffs)) if diffs else None}

    dev_preds = fold_predictions(train, dev)
    dev_y = labels_to_binary([p.label for p in dev])
    dev_check = {v: _pooled_metrics(dev_y, dev_preds[v]) for v in VARIANTS}

    result = {
        "seed": SEED,
        "train_label_counts": dict(Counter(p.label for p in train)),
        "dev_label_counts": dict(Counter(p.label for p in dev)),
        "train_lpao": {k: v for k, v in train_result.items() if k != "per_row_mean_score"},
        "reproduction_vs_saved_original": reproduction,
        "train_author_label": author_label_summary(train),
        "dev_author_label": author_label_summary(dev),
        "dev_single_fit_informational": dev_check,
        "note": "Dev results are informational only; no choice was made on them.",
    }
    private = ROOT / "local" / "neutralization" / "results" / "oof_diagnosis_private.json"
    private.parent.mkdir(parents=True, exist_ok=True)
    with private.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)
    published = public_summary(result)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    (args.out_dir / "oof_diagnosis.json").write_text(json.dumps(published, ensure_ascii=False, indent=2), encoding="utf-8")
    write_fold_table(args.out_dir / "fold_table.md", published["train_lpao"]["folds"])
    print(json.dumps({"pooled": {v: train_result["pooled"][v]["auc"] for v in VARIANTS},
                      "fold_percentile_auc": train_result["pooled_auc_fold_percentile"],
                      "mean_within_fold_auc": train_result["mean_within_fold_auc"],
                      "reproduction": reproduction,
                      "train_cramers_v": result["train_author_label"]["cramers_v"],
                      "dev_cramers_v": result["dev_author_label"]["cramers_v"]}, indent=2))


def write_fold_table(path: Path, rows: list[dict[str, Any]]) -> None:
    lines = [
        "| fold | n test | train Right rate | test Right rate | AUC within fold | acc@0.5 | majority acc | prior acc | p 5/50/95 pct |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        auc = "n/a (one label)" if r["auc_within_fold"] is None else f"{r['auc_within_fold']:.3f}"
        q = r["p_quantiles_5_50_95"]
        lines.append(
            f"| {r['fold']} | {r['n_test']} | {r['train_right_rate']:.2f} | "
            f"{r['test_right_rate']:.2f} | {auc} | {r['accuracy_at_0.5']:.2f} | {r['majority_baseline_accuracy']:.2f} | "
            f"{r['prior_baseline_accuracy']:.2f} | {q[0]:.2f} / {q[1]:.2f} / {q[2]:.2f} |"
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
