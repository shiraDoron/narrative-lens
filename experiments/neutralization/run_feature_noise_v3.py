"""Run Feature Noise V3 and Semantic-Aware Noise Neutralization on Train (nested) and Development (once).

Protocol
--------
1. Train (96 pairs): nested Leave-Pair-of-Authors-Out. Each outer fold selects one parameter per
   family with an inner Leave-Pair-of-Authors-Out over its fit authors, then scores the held-out authors.
2. Train-only selection: one pre-registered choice per family from Leave-Pair-of-Authors-Out over all Train.
3. Development (43 pairs): the state is fitted once on all Train pairs and each chosen configuration
   is scored once. Development is never used to choose a configuration.

Only derived Train/Development files under local/neutralization are read. Row-level predictions go to
local/ (ignored); aggregate metrics go to results/.

Usage (from the repository root, with PYTHONPATH=src):
    python experiments/neutralization/run_feature_noise_v3.py
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from neutralization.data.loader import load_train_dev_pairs, leave_pair_of_authors_out_folds  # noqa: E402
from neutralization.evaluation.protocol import (  # noqa: E402
    load_grid,
    mean_over_folds,
    outer_evaluation,
    score_candidates,
    select_per_family,
    summarise_method,
    to_text_set,
)
from neutralization.semantic_decomposition.semantic_mask import load_representations  # noqa: E402

REFERENCE = "original|none"


def _summaries(
    entries: dict[str, dict[str, Any]], reference: dict[str, Any] | None
) -> dict[str, dict[str, Any]]:
    return {name: summarise_method(entry, reference) for name, entry in sorted(entries.items())}


def _to_jsonable(value: Any) -> Any:
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, (np.floating, np.integer)):
        return value.item()
    if isinstance(value, float) and np.isnan(value):
        return None
    return value


def public_summary(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: public_summary(item) for key, item in value.items() if key != "per_author_accuracy"}
    if isinstance(value, list):
        return [public_summary(item) for item in value]
    return value


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--grid", type=Path, default=ROOT / "configs" / "feature_noise_v3.json")
    parser.add_argument("--derived", type=Path, default=ROOT / "local" / "neutralization")
    parser.add_argument("--out", type=Path, default=ROOT / "results" / "feature_noise_v3")
    args = parser.parse_args()

    seed, candidates = load_grid(args.grid)
    reps = load_representations(args.derived / "representations.jsonl")
    pairs, audit = load_train_dev_pairs(
        args.derived / "cohort_train_dev.csv", args.derived / "corpus_train_dev.jsonl"
    )
    if set(audit.split_counts) - {"train", "val"}:
        raise RuntimeError("Derived data contains splits other than train and val")
    train = [p for p in pairs if p.split == "train"]
    dev = [p for p in pairs if p.split == "val"]

    records, nested = outer_evaluation(train, candidates, reps, seed)
    train_outer = mean_over_folds(records)
    train_reference = train_outer[REFERENCE]

    full_folds = leave_pair_of_authors_out_folds(train)
    train_selection = select_per_family(full_folds, candidates, reps, seed)

    train_fixed = _summaries({k: v for k, v in train_outer.items() if not k.startswith("nested|")}, train_reference)
    train_nested = _summaries({k: v for k, v in train_outer.items() if k.startswith("nested|")}, train_reference)

    dev_ts, dev_missing = to_text_set(dev, reps)
    train_ts, train_missing = to_text_set(train, reps)
    dev_preds = score_candidates(train_ts, dev_ts, candidates, seed)
    dev_entries = {
        name: {
            "row_ids": list(dev_ts.row_ids),
            "authors": [str(a) for a in dev_ts.authors],
            "y": dev_ts.y,
            "p": proba,
        }
        for name, proba in dev_preds.items()
    }
    chosen_dev = {f"nested|{fam}": dev_entries[cand] for fam, cand in train_selection.chosen.items()}
    dev_chosen = _summaries(chosen_dev, dev_entries[REFERENCE])
    dev_all = _summaries(dev_entries, dev_entries[REFERENCE])

    args.out.mkdir(parents=True, exist_ok=True)
    row_dir = args.derived / "results"
    row_dir.mkdir(parents=True, exist_ok=True)
    row_payload = {
        "train_outer": {k: {"row_ids": v["row_ids"], "y": v["y"], "p": v["p"]} for k, v in train_outer.items()},
        "dev": {k: {"row_ids": v["row_ids"], "y": v["y"], "p": v["p"]} for k, v in dev_entries.items()},
    }
    (row_dir / "feature_noise_v3_row_predictions.json").write_text(
        json.dumps(row_payload, default=_to_jsonable), encoding="utf-8"
    )

    aggregate = {
        "protocol": {
            "seed": seed,
            "train_pairs": len(train),
            "dev_pairs": len(dev),
            "outer_folds": len(nested),
            "candidates": [c.name for c in candidates],
            "reference": REFERENCE,
            "row_level_score": "mean held-out probability over folds that held the row out",
            "dev_scored_once": True,
            "dev_selection": "Leave-Pair-of-Authors-Out on all Train, pooled macro-F1, Brier tie-break",
            "missing_representations": {"train": train_missing, "dev": dev_missing},
            "load_audit": {"split_counts": audit.split_counts, "excluded_cohort_rows": len(audit.excluded_cohort_rows)},
        },
        "train_nested_outer": train_nested,
        "train_fixed_candidates": train_fixed,
        "train_selection_table": train_selection.table,
        "train_chosen": train_selection.chosen,
        "nested_selection_per_fold": nested,
        "dev_chosen": dev_chosen,
        "dev_all_candidates": dev_all,
    }
    private_summary = ROOT / "local" / "neutralization" / "results" / "feature_noise_v3_by_author.json"
    private_summary.parent.mkdir(parents=True, exist_ok=True)
    with private_summary.open("x", encoding="utf-8") as handle:
        json.dump(aggregate, handle, default=_to_jsonable, ensure_ascii=False, indent=2)
    (args.out / "aggregate.json").write_text(
        json.dumps(public_summary(aggregate), default=_to_jsonable, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"Wrote {args.out / 'aggregate.json'}")
    for name, s in train_nested.items():
        print(f"TRAIN nested {name}: F1={s['macro_f1']:.3f} AUC={s['roc_auc']:.3f} fixed={s['fixed']} broken={s['broken']}")
    for name, s in dev_chosen.items():
        print(f"DEV chosen {name}: F1={s['macro_f1']:.3f} AUC={s['roc_auc']:.3f} fixed={s['fixed']} broken={s['broken']}")


if __name__ == "__main__":
    main()
