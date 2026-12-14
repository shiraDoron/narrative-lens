"""Recompute only the frozen Feature Noise rewrite-sensitivity component.

Reads an explicitly separated Train JSONL, uses the historical V1/V2/V3
word-unigram/bigram presence representation, and emits aggregate values only.
It does not fit a classifier, read labels/authors, or accept Development/Test.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import numpy as np
from scipy.stats import rankdata
from sklearn.feature_extraction.text import TfidfVectorizer

EXPERIMENT_ID = "EXP-FORMULA-PAIR-COMPAT-TRAIN-001"


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    if not rows:
        raise ValueError("Train input is empty")
    if any(str(row.get("split", "")).lower() not in {"train", "train-only"} for row in rows):
        raise ValueError("Only explicitly separated Train rows are accepted")
    ids = [row.get("pair_id") for row in rows]
    if any(not value for value in ids) or len(set(ids)) != len(ids):
        raise ValueError("Train pair IDs must be present and unique")
    if any(not isinstance(row.get("original"), str) or not isinstance(row.get("few_shot"), str)
           for row in rows):
        raise ValueError("Each Train row must contain Original and Few-Shot text")

    vectorizer = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=2)
    original = vectorizer.fit_transform([row["original"] for row in rows]).toarray()
    few_shot = vectorizer.transform([row["few_shot"] for row in rows]).toarray()
    original_presence = (original > 0).astype(float)
    few_shot_presence = (few_shot > 0).astype(float)
    raw = np.abs(original_presence - few_shot_presence).mean(axis=0)
    ranked = rankdata(raw) / len(raw)
    return {
        "n_train_sources": len(rows),
        "vocabulary_feature_count": int(raw.size),
        "features_changed_in_at_least_one_pair": int(np.count_nonzero(raw)),
        "fraction_features_changed": float(np.mean(raw > 0)),
        "raw_pair_sensitivity_mean": float(np.mean(raw)),
        "raw_pair_sensitivity_median": float(np.median(raw)),
        "raw_pair_sensitivity_p90": float(np.quantile(raw, 0.9)),
        "raw_pair_sensitivity_min": float(np.min(raw)),
        "raw_pair_sensitivity_max": float(np.max(raw)),
        "ranked_pair_component_mean": float(np.mean(ranked)),
        "ranked_pair_component_median": float(np.median(ranked)),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--train-jsonl", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.train_jsonl.name.lower() != "train.jsonl":
        raise SystemExit("Input filename must be the separated train.jsonl")
    rows = [json.loads(line) for line in args.train_jsonl.read_text(encoding="utf-8").splitlines()
            if line.strip()]
    if len(rows) != 96:
        raise SystemExit("Expected the frozen 96-source Train input")
    result = {
        "experiment_id": EXPERIMENT_ID,
        "data_scope": "explicitly separated Train only",
        "component": "V1 pair_sensitivity / V2 pair_sensitivity / V3 pair",
        "representation": "TfidfVectorizer(ngram_range=(1,2), sublinear_tf=True, min_df=2); binary presence",
        "formula": "mean_i(abs(B_original[i,j] - B_few_shot[i,j]))",
        "fit_scope": "vectorizer fit on all supplied Train Original rows; no classifier or labels used",
        "aggregate": summarize(rows),
        "limitations": [
            "This is the raw pair primitive and its fit-vocabulary rank, not a historical composite N score.",
            "The feature vocabulary is fit on all 96 Train rows, unlike fold-specific fit vocabularies in nested runs.",
            "Few-Shot semantic preservation has not received independent human validation.",
            "The 27 controlled pairs are evidence-unit edits under different contrasts; these full-document scores do not align to their individual rows or interventions.",
            "No feature strings, row-level values, IDs, texts, labels or author values are emitted.",
        ],
        "development_access": False,
        "test_access": False,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
