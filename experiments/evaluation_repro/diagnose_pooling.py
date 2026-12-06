"""Explain pooled AUC with within- and cross-fold comparisons; no refitting."""
import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import rankdata, spearmanr
from sklearn.metrics import roc_auc_score

ROOT = Path(__file__).resolve().parents[2]


def decompose(records: list[dict]) -> dict:
    groups = defaultdict(list)
    for row in records:
        groups[row["fold"]].append((row["y"], row["p_right"]))

    y, p, percentiles = [], [], []
    inner_pairs, inner_credit = 0, 0.0
    label_rates, p_means = [], []
    for rows in groups.values():
        yf, pf = map(np.array, zip(*rows))
        count = int(yf.sum()) * int((1 - yf).sum())
        if count:
            inner_credit += roc_auc_score(yf, pf) * count
        inner_pairs += count
        y.extend(yf)
        p.extend(pf)
        percentiles.extend((rankdata(pf) - .5) / len(pf))
        label_rates.append(yf.mean())
        p_means.append(pf.mean())

    all_pairs = int(sum(y)) * (len(y) - int(sum(y)))
    all_auc = float(roc_auc_score(y, p))
    cross_pairs = all_pairs - inner_pairs
    return {
        "fold_rows_auc": all_auc,
        "auc_within_fold_pair_weighted": inner_credit / inner_pairs if inner_pairs else None,
        "auc_cross_fold_pair_weighted": (all_auc * all_pairs - inner_credit) / cross_pairs if cross_pairs else None,
        "cross_fold_pairs_fraction": cross_pairs / all_pairs,
        "pooled_auc_of_within_fold_percentiles": float(roc_auc_score(y, percentiles)),
        "fold_mean_p_vs_held_label_rate_spearman": float(spearmanr(label_rates, p_means).statistic)
        if len(set(p_means)) > 1 and len(set(label_rates)) > 1 else None,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--predictions", type=Path, default=ROOT / "local/evaluation/predictions.json")
    args = parser.parse_args()
    predictions = json.loads(args.predictions.read_text(encoding="utf-8"))
    by_method = defaultdict(list)
    for row in predictions:
        by_method[row["method"]].append(row)
    out = {name: decompose(rows) for name, rows in by_method.items()}
    path = ROOT / "results/evaluation_repro/pooling_diagnostics.json"
    path.write_text(json.dumps(out, indent=2, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
