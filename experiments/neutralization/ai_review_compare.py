"""Compare an AI-proposed narrative labelling with earlier proposed labels.

Inputs are local paths supplied on the command line. The AI workbook, the
blind-to-source key and the source texts are never written to the output;
only aggregate counts and blind IDs are emitted.

All labels here are AI proposals, not human validation.
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

import openpyxl
from sklearn.metrics import cohen_kappa_score

NARRATIVE_SHEET = "Narrative_Labels"


def norm(text: str) -> str:
    return " ".join(str(text).split())


def load_workbook_narrative(path: Path) -> list[dict]:
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    ws = wb[NARRATIVE_SHEET]
    rows = list(ws.iter_rows(values_only=True))
    header = rows[0]
    idx = {name: header.index(name) for name in header if name}
    out = []
    for r in rows[1:]:
        if not r or not r[idx["Blind ID"]]:
            continue
        out.append(
            {
                "blind_id": r[idx["Blind ID"]],
                "text": r[idx["Text"]],
                "ai_label": r[idx["Narrative Label"]],
                "ai_confidence": r[idx["Confidence"]],
                "verification": r[idx["Human verification"]],
            }
        )
    return out


def load_key_narrative(path: Path) -> dict[str, dict]:
    key = json.loads(path.read_text(encoding="utf-8"))
    return {row["blind_id"]: row for row in key["narrative"]}


def load_source_texts(external100: Path, blind_batch: Path) -> dict[str, str]:
    texts: dict[str, str] = {}
    for line in external100.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rec = json.loads(line)
            texts[f"external100:{rec['id']}"] = rec["text"]
    for line in blind_batch.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rec = json.loads(line)
            texts[f"blind_batch:{rec['review_id']}"] = rec["text"]
    return texts


# Assumed mapping of earlier L/R/A/U codes to workbook names. U is treated as
# "no clear narrative", which is an assumption rather than a verified equivalence.
PRIOR_TO_WORKBOOK = {
    "L": "Left-wing",
    "R": "Right-wing",
    "A": "Ambiguous",
    "U": "Insufficient Evidence",
}


def load_prior_labels(suggestions: Path, batch_verdicts: Path) -> dict[str, str]:
    """Map source key (e.g. external100:D001) to the earlier automatic label."""
    prior: dict[str, str] = {}
    for line in suggestions.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rec = json.loads(line)
            prior[f"external100:{rec['id']}"] = rec["label"]
    for line in batch_verdicts.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rec = json.loads(line)
            prior[f"blind_batch:{rec['id']}"] = rec["verdict"]
    return prior


def cohen_kappa(a: list[str], b: list[str]) -> float | None:
    if len(a) < 2 or len(set(a) | set(b)) < 2:
        return None
    return float(cohen_kappa_score(a, b))


def compare(workbook_rows, key, source_texts, prior):
    report: dict = {"n_workbook_rows": len(workbook_rows)}

    mismatched_text = []
    unresolved = []
    pairs = []
    for row in workbook_rows:
        entry = key.get(row["blind_id"])
        if entry is None:
            unresolved.append(row["blind_id"])
            continue
        source_key = f"{entry['source']}:{entry['source_id']}"
        src = source_texts.get(source_key)
        if src is None or norm(src) != norm(row["text"]):
            mismatched_text.append(row["blind_id"])
        pairs.append({**row, "source_key": source_key, "norm": norm(row["text"])})

    report["unresolved_blind_ids"] = len(unresolved)
    report["text_mismatch_with_source"] = len(mismatched_text)

    matched = [p for p in pairs if p["source_key"] in prior]
    report["n_matched_to_prior_labels"] = len(matched)
    report["n_without_prior_label"] = len(pairs) - len(matched)

    ai = [p["ai_label"] for p in matched]
    old = [PRIOR_TO_WORKBOOK[prior[p["source_key"]]] for p in matched]
    agree = sum(a == o for a, o in zip(ai, old))
    report["agreement_rate"] = round(agree / len(matched), 4) if matched else None
    report["cohen_kappa"] = cohen_kappa(ai, old)
    report["confusion_ai_vs_prior"] = {
        f"{a}|{o}": c for (a, o), c in Counter(zip(ai, old)).items()
    }
    report["ai_label_distribution"] = dict(Counter(p["ai_label"] for p in pairs))
    report["ai_confidence_distribution"] = dict(Counter(p["ai_confidence"] for p in pairs))
    report["prior_label_distribution_matched"] = dict(Counter(old))
    report["human_verification_values"] = dict(Counter(p["verification"] for p in pairs))
    return report, pairs


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--workbook", type=Path, required=True)
    ap.add_argument("--key", type=Path, required=True)
    ap.add_argument("--external100", type=Path, required=True)
    ap.add_argument("--blind-batch", type=Path, required=True)
    ap.add_argument("--prior-suggestions", type=Path, required=True)
    ap.add_argument("--batch-verdicts", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()

    rows = load_workbook_narrative(args.workbook)
    key = load_key_narrative(args.key)
    sources = load_source_texts(args.external100, args.blind_batch)
    prior = load_prior_labels(args.prior_suggestions, args.batch_verdicts)
    report, _ = compare(rows, key, sources, prior)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
