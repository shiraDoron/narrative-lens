"""Re-check the semantic protector against AI-marked narrative evidence spans.

Inputs (local only, never committed):
  --workbook   AI-annotated review workbook (Evidence_Marking sheet)
  --key        local/human_labeling/key.json (evidence blind ID -> source blind ID)
  local/semantic_audit/blind_texts.jsonl   text per source blind ID
  local/semantic_audit/mask_key.json       protector cue spans per source blind ID

Output (per-text metadata, local only): local/semantic_audit/semantic_evidence_recheck.json
An aggregate-only summary can be written with --aggregate-out.

Marked spans are not exhaustive, so unmarked tokens are never treated as negatives
for the narrative-evidence target. Precision is therefore a lower-bound estimate.
The annotation is AI-generated and is not human validation.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from semantic_audit_evaluate import counts, mark_spans, prf, random_baseline, tokenize  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "local" / "semantic_audit" / "semantic_evidence_recheck.json"
NARRATIVE = "Narrative evidence"


def load_workbook_spans(path: Path) -> list[dict]:
    import openpyxl

    wb = openpyxl.load_workbook(path, read_only=True)
    rows = list(wb["Evidence_Marking"].iter_rows(values_only=True))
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
                "span": r[idx["Evidence Span (exact quote)"]],
                "role": r[idx["Role"]],
                "start": r[idx["Start (0-based)"]],
                "end": r[idx["End (exclusive)"]],
            }
        )
    return out


def offset_mask(tokens, spans: list[tuple[int, int]]) -> np.ndarray:
    mask = np.zeros(len(tokens), dtype=bool)
    for start, end in spans:
        for i, (_, s, e) in enumerate(tokens):
            if s >= start and e <= end:
                mask[i] = True
    return mask


def run(workbook: Path, key_path: Path, local: Path, reps: int, seed: int) -> dict:
    spans = load_workbook_spans(workbook)
    key = {r["blind_id"]: r["source_blind_id"] for r in json.loads(key_path.read_text(encoding="utf-8"))["evidence"]}
    texts = {
        r["blind_id"]: r["text"]
        for r in (json.loads(x) for x in (local / "blind_texts.jsonl").read_text(encoding="utf-8").splitlines() if x.strip())
    }
    cues = {k["blind_id"]: k["cue_spans"] for k in json.loads((local / "mask_key.json").read_text(encoding="utf-8"))}

    by_text: dict[str, list[dict]] = {}
    for s in spans:
        by_text.setdefault(s["blind_id"], []).append(s)

    offset_errors = 0
    unresolved = 0
    gold_rows, per_text = [], []
    total = {"tp": 0, "fp": 0, "fn": 0}
    style_hit = style_total = 0
    narr_tokens = narr_protected = 0
    n_narr_spans = n_narr_span_hit = 0
    coverage_protected = coverage_total = 0
    role_counts: Counter = Counter()

    for ev_id, rows in by_text.items():
        src = key.get(ev_id)
        if src is None or src not in texts:
            unresolved += 1
            continue
        text = texts[src]
        tokens = tokenize(text)
        for r in rows:
            role_counts[r["role"]] += 1
            if r["start"] is None or text[r["start"]:r["end"]].strip() != str(r["span"]).strip():
                offset_errors += 1

        narr = offset_mask(tokens, [(r["start"], r["end"]) for r in rows if r["role"] == NARRATIVE and r["start"] is not None])
        style = offset_mask(tokens, [(r["start"], r["end"]) for r in rows if r["role"] == "Stylistic" and r["start"] is not None])
        pred, missing = mark_spans(text, cues.get(src, []), tokens)
        unresolved += missing

        c = counts(pred, narr)
        for k in total:
            total[k] += c[k]
        style_hit += int(np.sum(pred & style))
        style_total += int(np.sum(style))
        narr_tokens += int(np.sum(narr))
        narr_protected += int(np.sum(pred & narr))
        coverage_protected += int(np.sum(pred))
        coverage_total += len(tokens)

        for r in rows:
            if r["role"] != NARRATIVE or r["start"] is None:
                continue
            n_narr_spans += 1
            span_mask = offset_mask(tokens, [(r["start"], r["end"])])
            if np.any(pred & span_mask):
                n_narr_span_hit += 1

        gold_rows.append((narr, style, int(np.sum(pred))))
        per_text.append({"blind_id": ev_id, "tokens": len(tokens), "narrative_tokens": int(np.sum(narr)), "protected_tokens": int(np.sum(pred))})

    metrics = prf(total)
    random = random_baseline(gold_rows, reps=reps, seed=seed)
    return {
        "experiment_id": "EXP-SEM-002-RECHECK",
        "annotation": "GPT-6.2 AI span marking; not human validation",
        "n_marked_spans": len(spans),
        "n_roles": dict(role_counts),
        "n_texts_evaluated": len(per_text),
        "offset_or_text_errors": offset_errors,
        "unresolved_or_missing_cues": unresolved,
        "protector_vs_narrative_evidence": {**metrics, **total},
        "token_coverage_protected": coverage_protected / coverage_total if coverage_total else 0.0,
        "narrative_token_protection_rate": narr_protected / narr_tokens if narr_tokens else 0.0,
        "narrative_span_hit_rate": n_narr_span_hit / n_narr_spans if n_narr_spans else 0.0,
        "style_token_protection_rate": style_hit / style_total if style_total else 0.0,
        "random_coverage_matched": random,
        "reps": reps,
        "seed": seed,
        "per_text": per_text,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--workbook", type=Path, required=True)
    ap.add_argument("--key", type=Path, required=True)
    ap.add_argument("--local", type=Path, default=ROOT / "local" / "semantic_audit")
    ap.add_argument("--reps", type=int, default=200)
    ap.add_argument("--seed", type=int, default=20260101)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--aggregate-out", type=Path)
    args = ap.parse_args()

    report = run(args.workbook, args.key, args.local, args.reps, args.seed)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    summary = {k: v for k, v in report.items() if k != "per_text"}
    if args.aggregate_out:
        args.aggregate_out.parent.mkdir(parents=True, exist_ok=True)
        args.aggregate_out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
