"""Stage 1 diagnostic: how much do author identity and narrative label co-vary?

Train and Dev are analysed separately. The script reads only the derived Train/Dev
files and never touches the final Test split. Outputs are written to
results/author_label_structure/structure.json.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np
from scipy.stats import chi2_contingency
from sklearn.metrics import mutual_info_score, roc_auc_score

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from neutralization.data.loader import Pair, leave_pair_of_authors_out_folds, load_train_dev_pairs  # noqa: E402

POSITIVE = "Right-wing"
PERMUTATIONS = 5000
SEED = 7


def _cramers_v(table: np.ndarray) -> tuple[float, float, float]:
    """Return (chi2 p-value, Cramer's V, chi2 statistic). Expected counts may be small; see permutation p."""
    chi2, p, _, _ = chi2_contingency(table, correction=False)
    n = table.sum()
    k = min(table.shape) - 1
    v = float(np.sqrt(chi2 / (n * k))) if k > 0 and n > 0 else 0.0
    return float(p), v, float(chi2)


def _author_label_table(pairs: list[Pair]) -> tuple[list[str], np.ndarray, np.ndarray, np.ndarray]:
    authors = sorted({p.author for p in pairs})
    index = {a: i for i, a in enumerate(authors)}
    table = np.zeros((len(authors), 2), dtype=int)
    a_idx = np.array([index[p.author] for p in pairs])
    y = np.array([1 if p.label == POSITIVE else 0 for p in pairs])
    for ai, yi in zip(a_idx, y):
        table[ai, yi] += 1
    return authors, table, a_idx, y


def _author_prior_loao(pairs: list[Pair]) -> dict[str, Any]:
    """Author-only predictor: score held-out rows with the Right-rate of the other training authors.

    Uses the leave-pair-of-authors-out folds, so no held-out label enters the score.
    """
    scores: list[float] = []
    labels: list[int] = []
    rows_per_fold: list[dict[str, Any]] = []
    for train_fold, test_fold in leave_pair_of_authors_out_folds(pairs):
        n_right = sum(1 for p in train_fold if p.label == POSITIVE)
        rate = n_right / len(train_fold) if train_fold else 0.5
        for p in test_fold:
            scores.append(rate)
            labels.append(1 if p.label == POSITIVE else 0)
        rows_per_fold.append({"held_out_authors": sorted({p.author for p in test_fold}), "train_right_rate": rate, "n_test": len(test_fold)})
    y = np.array(labels)
    s = np.array(scores)
    auc = float(roc_auc_score(y, s)) if len(set(y.tolist())) == 2 else None
    acc = float(np.mean((s >= 0.5).astype(int) == y))
    return {
        "pooled_auc": auc,
        "pooled_accuracy_at_0.5": acc,
        "n_folds": len(rows_per_fold),
        "folds_with_single_label_training_data": int(sum(1 for f in rows_per_fold if f["train_right_rate"] in (0.0, 1.0))),
        "folds": rows_per_fold,
    }


def _permutation_p(table: np.ndarray, a_idx: np.ndarray, y: np.ndarray, observed_v: float, rng: np.random.Generator) -> float:
    count = 0
    for _ in range(PERMUTATIONS):
        shuffled = rng.permutation(y)
        t = np.zeros_like(table)
        np.add.at(t, (a_idx, shuffled), 1)
        keep = t.sum(axis=1) > 0
        _, v, _ = _cramers_v(t[keep])
        if v >= observed_v - 1e-12:
            count += 1
    return (count + 1) / (PERMUTATIONS + 1)


def analyse(name: str, pairs: list[Pair], rng: np.random.Generator) -> dict[str, Any]:
    authors, table, a_idx, y = _author_label_table(pairs)
    single_label = {a: ("Right-wing" if table[i, 1] and not table[i, 0] else "Left-wing" if table[i, 0] and not table[i, 1] else "mixed") for i, a in enumerate(authors)}
    p_chi, v, chi2 = _cramers_v(table)
    mi_bits = float(mutual_info_score(a_idx, y) / np.log(2))
    perm_p = _permutation_p(table, a_idx, y, v, rng)
    return {
        "split": name,
        "n_rows": len(pairs),
        "n_authors": len(authors),
        "label_counts": dict(Counter(p.label for p in pairs)),
        "author_label_table": {a: {"Left-wing": int(table[i, 0]), "Right-wing": int(table[i, 1])} for i, a in enumerate(authors)},
        "author_single_label": single_label,
        "chi2": chi2,
        "chi2_p": p_chi,
        "cramers_v": v,
        "permutation_p_cramers_v": perm_p,
        "mutual_information_bits": mi_bits,
        "author_only_loao": _author_prior_loao(pairs),
    }


def public_summary(result: dict[str, Any]) -> dict[str, Any]:
    output = dict(result)
    for split in ("train", "dev"):
        panel = {k: v for k, v in result[split].items()
                 if k not in ("author_label_table", "author_single_label")}
        loao = dict(panel["author_only_loao"])
        loao["folds"] = [{k: v for k, v in fold.items() if k != "held_out_authors"}
                         for fold in loao["folds"]]
        panel["author_only_loao"] = loao
        output[split] = panel
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--derived", type=Path, default=ROOT / "local" / "neutralization")
    parser.add_argument("--out", type=Path, default=ROOT / "results" / "author_label_structure" / "structure.json")
    args = parser.parse_args()

    tv_pairs, audit = load_train_dev_pairs(args.derived / "cohort_train_dev.csv", args.derived / "corpus_train_dev.jsonl")
    train = [p for p in tv_pairs if p.split == "train"]
    dev = [p for p in tv_pairs if p.split == "val"]
    rng = np.random.default_rng(SEED)
    result = {
        "train": analyse("train", train, rng),
        "dev": analyse("dev", dev, rng),
        "note": "Author-only predictor uses training-fold Right-rates only. Dev is reported separately and never used to choose anything.",
    }
    private = ROOT / "local" / "neutralization" / "results" / "author_label_structure_private.json"
    private.parent.mkdir(parents=True, exist_ok=True)
    with private.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(public_summary(result), ensure_ascii=False, indent=2), encoding="utf-8")
    for key in ("train", "dev"):
        r = result[key]
        print(f"{key}: n={r['n_rows']} authors={r['n_authors']} V={r['cramers_v']:.3f} "
              f"perm_p={r['permutation_p_cramers_v']:.4f} MI={r['mutual_information_bits']:.3f} "
              f"LOAO_author_AUC={r['author_only_loao']['pooled_auc']}")


if __name__ == "__main__":
    main()
