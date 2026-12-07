"""Evaluate V2 coverage on prefiltered Development inputs with frozen configuration."""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import importlib.util
import json
from pathlib import Path
import re

import openpyxl

from evidence_v2 import build, neutralized, gate_candidates

TOKEN = re.compile(r"\w+")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def safe_dev(path):
    rows = []
    seen = set()
    with path.open(encoding="utf-8") as source:
        for line in source:
            row = json.loads(line)
            rid, split = row["source_id"], row["split"]
            if split not in {"train", "val"} or rid in seen:
                raise ValueError("Expected a unique prefiltered Train/Dev corpus")
            seen.add(rid)
            if split == "val":
                rows.append(row)
    if len(rows) != 43:
        raise ValueError("Expected 43 paired Development sources")
    return rows


def coverage(legacy, values):
    result = Counter()
    for rid, text in values:
        before, after = legacy.build(rid, text), build(rid, text)
        old_out, new_out = legacy.neutralized(text, before), neutralized(text, after)
        tokens = list(TOKEN.finditer(text))
        result.update(texts=1, prior_abstained=before["abstain"], current_abstained=after["abstain"],
                      prior_edits=old_out != text, current_edits=new_out != text, edited_outputs_differ=old_out != new_out,
                      tokens=len(tokens), protected=sum(any(a <= t.start() and t.end() <= b
                                for a, b in after["protected"]) for t in tokens),
                      texts_with_number_cue=any(s["facets"]["numbers"] for s in after["sentences"]),
                      number_cues=sum(len(s["facets"]["numbers"]) for s in after["sentences"]),
                      texts_with_author_commitment=bool(after["commitments"]))
        if text:
            decision = gate_candidates(after, [{"span": [0, len(text)], "score": 1.0}])
            result["whole_source_candidate_blocked"] += decision["abstain"]
    return result


def workbook_coverage(path, verification):
    verified = json.loads(verification.read_text(encoding="utf-8"))
    if sha(path) != verified["inputs_sha256"]["human_labeling_AI_review.xlsx"]:
        raise ValueError("Use workbook verified by reconcile_labeling_workbook.py")
    by_id = defaultdict(list)
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    records = iter(wb["Evidence_Marking"].values)
    header = next(records)
    for r in records:
        d = dict(zip(header, r))
        if d["Blind ID"]:
            by_id[d["Blind ID"]].append(d)
    wb.close()
    covered = defaultdict(Counter)
    for rid, records in by_id.items():
        text = records[0]["Text"]
        mask = build(rid, text)
        for r in records:
            a, b = r["Start (0-based)"], r["End (exclusive)"]
            if text[a:b] != r["Evidence Span (exact quote)"]:
                raise ValueError("Invalid evidence offset")
            words = [(m.start(), m.end()) for m in TOKEN.finditer(text) if a <= m.start() and m.end() <= b]
            overlap = sum(any(lo <= x and y <= hi for lo, hi in mask["protected"]) for x, y in words)
            covered[r["Role"]].update(spans=1, span_tokens=len(words), protected_span_tokens=overlap,
                                      spans_with_hit=overlap > 0)
    return {"texts": len(by_id), "roles": covered,
            "overlapping_spans_count_tokens_repeatedly": True}


def main(a):
    spec = importlib.util.spec_from_file_location("protector_at_ce50eeb", a.baseline)
    legacy = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(legacy)
    dev = safe_dev(a.corpus)
    report = {"experiment_id": "EXP-SEM-V2-DEV-004", "config": {"candidate_minimum": .85,
              "historic_v2_commit": "ce50eeb", "current_v2_parent": "a02a38c"},
              "inputs_sha256": {p.name: sha(p) for p in (a.corpus,a.baseline,a.workbook,a.verification)},
              "dev": {arm: coverage(legacy, [(r["source_id"], r[key]) for r in dev])
                      for arm, key in (("original", "source"), ("few_shot", "rewrite"))},
              "separate_ai_evidence_panel": workbook_coverage(a.workbook, a.verification),
              "limits": "Intervention coverage only. No classifier, gold labels, threshold tuning or human evidence."}
    a.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("baseline", "corpus", "workbook", "verification", "out"):
        cli.add_argument("--" + name, type=Path, required=True)
    main(cli.parse_args())
