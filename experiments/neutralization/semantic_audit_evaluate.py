"""Score the semantic protector against a blind AI span annotation.

Inputs (local only, never committed):
  local/semantic_audit/blind_texts.jsonl   blind_id + text
  local/semantic_audit/gold_annotations.json  AI span annotation (cat N/S/T/A)
  local/semantic_audit/mask_key.json       protector cue spans per blind_id

Output (per-text metadata, local only):
  local/semantic_audit/semantic_audit_metrics.json
An aggregate-only summary can be written with --aggregate-out.

The gold annotation is an AI annotation and is not human validation.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
LOCAL = ROOT / "local" / "semantic_audit"
OUT = LOCAL / "semantic_audit_metrics.json"
TOKEN = re.compile(r"\w+")


def tokenize(text: str) -> list[tuple[str, int, int]]:
    return [(m.group(0).lower(), m.start(), m.end()) for m in TOKEN.finditer(text)]


def mark_spans(text: str, spans: list[str], tokens) -> tuple[np.ndarray, int]:
    """Return a boolean token mask for all tokens covered by the given substrings.

    Also returns how many spans could not be located in the text."""
    mask = np.zeros(len(tokens), dtype=bool)
    lowered = text.lower()
    missing = 0
    for span in spans:
        start = lowered.find(span.lower().strip())
        if start < 0 or not span.strip():
            missing += 1
            continue
        end = start + len(span.strip())
        for i, (_, s, e) in enumerate(tokens):
            if s >= start and e <= end:
                mask[i] = True
    return mask, missing


def gold_mask(spans: list[dict], text: str, tokens, cats: set[str]) -> np.ndarray:
    selected = [s["text"] for s in spans if s["cat"] in cats]
    mask, _ = mark_spans(text, selected, tokens)
    return mask


def counts(pred: np.ndarray, gold: np.ndarray) -> dict[str, int]:
    return {
        "tp": int(np.sum(pred & gold)),
        "fp": int(np.sum(pred & ~gold)),
        "fn": int(np.sum(~pred & gold)),
    }


def prf(c: dict[str, int]) -> dict[str, float]:
    tp, fp, fn = c["tp"], c["fp"], c["fn"]
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"precision": precision, "recall": recall, "f1": f1}


def random_baseline(
    gold_rows: list[tuple[np.ndarray, np.ndarray, int]],
    reps: int,
    seed: int,
) -> dict[str, dict[str, float]]:
    """Coverage-matched random masks: same number of protected tokens per text."""
    rng = np.random.default_rng(seed)
    runs = []
    for _ in range(reps):
        total = {"tp": 0, "fp": 0, "fn": 0}
        style_hit = style_total = 0
        for gold_n, gold_s, k in gold_rows:
            n_tokens = len(gold_n)
            pred = np.zeros(n_tokens, dtype=bool)
            if k:
                pred[rng.choice(n_tokens, size=min(k, n_tokens), replace=False)] = True
            c = counts(pred, gold_n)
            for key in total:
                total[key] += c[key]
            style_hit += int(np.sum(pred & gold_s))
            style_total += int(np.sum(gold_s))
        runs.append({**prf(total), "style_protection_rate": style_hit / style_total if style_total else 0.0})
    keys = ["precision", "recall", "f1", "style_protection_rate"]
    summary = {}
    for key in keys:
        vals = np.array([r[key] for r in runs])
        summary[key] = {
            "mean": float(vals.mean()),
            "p05": float(np.percentile(vals, 5)),
            "p95": float(np.percentile(vals, 95)),
        }
    return summary


def evaluate(texts: dict[str, str], gold: dict, keys: list[dict], reps: int, seed: int) -> dict:
    protector_total = {"tp": 0, "fp": 0, "fn": 0}
    per_text = []
    gold_rows = []
    style_hit = style_total = 0
    narrative_total = narrative_missed = 0
    cue_total = cue_overlap = 0
    cue_missing = 0
    abstain = 0
    token_total = protected_total = 0
    for key in keys:
        bid = key["blind_id"]
        text = texts[bid]
        tokens = tokenize(text)
        spans = gold["spans"][bid]
        gold_n = gold_mask(spans, text, tokens, {"N"})
        gold_s = gold_mask(spans, text, tokens, {"S"})
        if key["has_representation"]:
            pred, missing = mark_spans(text, key["cue_spans"], tokens)
        else:
            pred = np.ones(len(tokens), dtype=bool)
            missing = 0
            abstain += 1
        cue_missing += missing
        for cue in key["cue_spans"] if key["has_representation"] else []:
            cue_mask, _ = mark_spans(text, [cue], tokens)
            if cue_mask.sum() == 0:
                continue
            cue_total += 1
            cue_overlap += int(np.any(cue_mask & gold_n))
        c = counts(pred, gold_n)
        for k in protector_total:
            protector_total[k] += c[k]
        style_hit += int(np.sum(pred & gold_s))
        style_total += int(np.sum(gold_s))
        narrative_total += int(gold_n.sum())
        narrative_missed += int(np.sum(~pred & gold_n))
        token_total += len(tokens)
        protected_total += int(pred.sum())
        gold_rows.append((gold_n, gold_s, int(pred.sum())))
        per_text.append({
            "blind_id": bid,
            "tokens": len(tokens),
            "gold_narrative_tokens": int(gold_n.sum()),
            "protected_tokens": int(pred.sum()),
            **prf(c),
        })
    protector = {
        **prf(protector_total),
        "token_coverage": protected_total / token_total if token_total else 0.0,
        "missed_narrative_rate": narrative_missed / narrative_total if narrative_total else 0.0,
        "style_protection_rate": style_hit / style_total if style_total else 0.0,
        "cue_span_overlap_rate": cue_overlap / cue_total if cue_total else 0.0,
        "cue_spans_unlocated": cue_missing,
        "abstained_texts": abstain,
    }
    return {
        "protocol": {
            "annotation": "AI span annotation (not human)",
            "narrative_categories": ["N"],
            "style_categories": ["S"],
            "random_reps": reps,
            "random_seed": seed,
            "unit": "word tokens (\\w+, lowercase)",
        },
        "n_texts": len(keys),
        "protector": protector,
        "coverage_matched_random": random_baseline(gold_rows, reps, seed),
        "per_text": per_text,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--local", type=Path, default=LOCAL)
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--aggregate-out", type=Path)
    parser.add_argument("--reps", type=int, default=200)
    parser.add_argument("--seed", type=int, default=20260101)
    args = parser.parse_args()

    texts = {}
    for line in (args.local / "blind_texts.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        texts[row["blind_id"]] = row["text"]
    gold = json.loads((args.local / "gold_annotations.json").read_text(encoding="utf-8"))
    keys = json.loads((args.local / "mask_key.json").read_text(encoding="utf-8"))
    result = evaluate(texts, gold, keys, args.reps, args.seed)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    summary = {k: v for k, v in result.items() if k != "per_text"}
    if args.aggregate_out:
        args.aggregate_out.parent.mkdir(parents=True, exist_ok=True)
        args.aggregate_out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
