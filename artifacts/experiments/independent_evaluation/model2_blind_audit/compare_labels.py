"""Compare my blind labels with model 2's AI label suggestions.

Reads local, untracked files only. Writes an aggregate summary (no article text)
and a human-review queue of disagreements (kept untracked).
"""
import collections
import glob
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
LOCAL = ROOT / "artifacts" / "experiments" / "narrative_semantic_decomposition" / "local"
LABELS = ["L", "R", "A", "U"]
BINARY = {"L", "R"}


def norm(value):
    v = value.strip().lower()
    if v in {"l", "r", "a", "u"}:
        return v.upper()
    if v.startswith("left"):
        return "L"
    if v.startswith("right"):
        return "R"
    if v.startswith("ambig"):
        return "A"
    if v.startswith("insuff"):
        return "U"
    raise ValueError(f"unknown label: {value}")


def read_jsonl(path):
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def cohen_kappa(pairs, labels):
    n = len(pairs)
    if n == 0:
        return None
    observed = sum(a == b for a, b in pairs) / n
    ca = collections.Counter(a for a, _ in pairs)
    cb = collections.Counter(b for _, b in pairs)
    expected = sum((ca[k] / n) * (cb[k] / n) for k in labels)
    if expected == 1:
        return None
    return round((observed - expected) / (1 - expected), 3)


def load_mine():
    mine = {}
    base = HERE
    for pattern in ["blind_decisions_external_*.jsonl", "blind_decisions_supplementary_*.jsonl"]:
        for path in sorted(glob.glob(str(base / pattern))):
            for row in read_jsonl(path):
                key = row.get("id") or row.get("review_id")
                if key in mine:
                    raise ValueError(f"duplicate decision id {key}")
                raw_label = row.get("proposed_label", row.get("label"))
                mine[key] = {"label": norm(raw_label), "certainty": row["certainty"], "evidence": row["evidence"]}
    return mine


def load_model2():
    suggestions = {}
    for row in read_jsonl(LOCAL / "external100_suggestions.jsonl"):
        suggestions[row["id"]] = norm(row["label"])
    for row in read_jsonl(LOCAL / "supplementary_ai.jsonl"):
        suggestions[row["id"]] = norm(row["label"])
    return suggestions


def text_duplicates():
    groups = collections.defaultdict(list)
    for row in read_jsonl(LOCAL / "external100_blind.jsonl"):
        groups[hashlib.sha1(row["text"].encode("utf-8")).hexdigest()].append(row["id"])
    for row in read_jsonl(LOCAL / "supplementary_blind.jsonl"):
        groups[hashlib.sha1(row["text"].encode("utf-8")).hexdigest()].append(row["review_id"])
    return [ids for ids in groups.values() if len(ids) > 1]


def main():
    mine = load_mine()
    model2 = load_model2()
    common = sorted(set(mine) & set(model2))
    pairs = [(mine[i]["label"], model2[i]) for i in common]

    confusion = {a: {b: 0 for b in LABELS} for a in LABELS}
    for a, b in pairs:
        confusion[a][b] += 1

    bin_items = [(a, b) for a, b in pairs if a in BINARY and b in BINARY]
    by_certainty = {}
    for cert in sorted({mine[i]["certainty"] for i in common}):
        subset = [(mine[i]["label"], model2[i]) for i in common if mine[i]["certainty"] == cert]
        by_certainty[cert] = {
            "n": len(subset),
            "agreement": round(sum(a == b for a, b in subset) / len(subset), 3) if subset else None,
        }

    consensus = [a for a, b in pairs if a == b and a in BINARY]
    summary = {
        "n_mine": len(mine),
        "n_model2_ai_labels": len(model2),
        "n_common": len(common),
        "my_label_counts": dict(collections.Counter(mine[i]["label"] for i in common)),
        "model2_label_counts": dict(collections.Counter(model2[i] for i in common)),
        "exact_agreement_4class": round(sum(a == b for a, b in pairs) / len(pairs), 3),
        "kappa_4class": cohen_kappa(pairs, LABELS),
        "binary_both_present_n": len(bin_items),
        "binary_agreement": round(sum(a == b for a, b in bin_items) / len(bin_items), 3) if bin_items else None,
        "binary_kappa": cohen_kappa(bin_items, sorted(BINARY)),
        "consensus_binary_n": len(consensus),
        "consensus_binary_coverage": round(len(consensus) / len(common), 3),
        "agreement_by_my_certainty": by_certainty,
        "confusion_rows_mine_cols_model2": confusion,
        "text_duplicate_group_count": len(text_duplicates()),
    }
    (HERE / "label_agreement_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    queue = []
    for i in common:
        a, b = mine[i]["label"], model2[i]
        if a != b:
            queue.append({
                "id": i,
                "my_label": a,
                "my_certainty": mine[i]["certainty"],
                "my_evidence": mine[i]["evidence"],
                "model2_ai_label": b,
                "resolution": "pending_human_review",
            })
    with open(HERE / "human_review_queue.jsonl", "w", encoding="utf-8") as fh:
        for row in queue:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"disagreements queued: {len(queue)}")


if __name__ == "__main__":
    main()
