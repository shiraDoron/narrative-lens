"""Secondary evaluation of frozen Original/Few-Shot predictions on my binary labels.

These labels come from a single annotator (an AI assistant), not from consensus or
human validation. The result is exploratory and must not be used for parameter choice.
"""
import collections
import json
from pathlib import Path

from sklearn.metrics import (accuracy_score, balanced_accuracy_score, confusion_matrix,
                             f1_score, matthews_corrcoef, roc_auc_score)

HERE = Path(__file__).resolve().parent
LOCAL = HERE.parents[1] / "narrative_semantic_decomposition" / "local"


def load_my_binary():
    labels = {}
    for path in sorted(HERE.glob("blind_decisions_external_*.jsonl")):
        for line in open(path, encoding="utf-8"):
            if not line.strip():
                continue
            row = json.loads(line)
            label = row.get("proposed_label", row.get("label"))
            if row["id"].startswith("D") and label in {"Left", "Right"}:
                labels[row["id"]] = label
    return labels


def main():
    labels = load_my_binary()
    preds = json.load(open(LOCAL / "external100_predictions.json", encoding="utf-8"))
    results = {}
    for scenario in ["Original/Original", "FewShot/Original"]:
        per_seed = {}
        for key, rows in preds.items():
            if key.split("/", 1)[1] != scenario:
                continue
            by_id = {r["id"]: r for r in rows}
            ids = sorted(i for i in labels if i in by_id)
            y = [1 if labels[i] == "Right" else 0 for i in ids]
            yhat = [1 if by_id[i]["result"] == "Right-wing" else 0 for i in ids]
            score = [by_id[i]["p_right"] for i in ids]
            per_seed[key.split("/", 1)[0]] = {
                "n": len(ids),
                "macro_f1": round(f1_score(y, yhat, average="macro"), 3),
                "accuracy": round(accuracy_score(y, yhat), 3),
                "balanced_accuracy": round(balanced_accuracy_score(y, yhat), 3),
                "mcc": round(matthews_corrcoef(y, yhat), 3),
                "roc_auc": round(roc_auc_score(y, score), 3) if len(set(y)) > 1 else None,
                "confusion_[[TN,FP],[FN,TP]]": confusion_matrix(y, yhat, labels=[0, 1]).tolist(),
                "pred_right_rate": round(sum(yhat) / len(yhat), 3),
            }
        distinct = {json.dumps(v, sort_keys=True) for v in per_seed.values()}
        results[scenario] = {"per_seed": per_seed, "distinct_metric_sets_across_seeds": len(distinct)}
    label_counts = collections.Counter(labels.values())
    out = {"my_binary_label_counts": dict(label_counts), "caveat": "single annotator, exploratory", "results": results}
    (HERE / "secondary_eval_my_binary_labels.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
