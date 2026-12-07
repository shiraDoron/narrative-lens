"""Verify the GPT-6.2 workbook against local source keys and archived AI judgments."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path

import openpyxl
import numpy as np

from ai_review_compare import compare, cohen_kappa, load_prior_labels, load_source_texts, load_workbook_narrative
from semantic_audit_evaluate import mark_spans, tokenize
from semantic_evidence_recheck import offset_mask

ROLES = {"Narrative evidence": "N", "Stylistic": "S", "Topical": "T", "Ambiguous": "A"}
OUTCOMES = {"Preserved", "Partially Preserved", "Not Preserved"}


def lines(path):
    with path.open(encoding="utf-8-sig") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def index(rows, key):
    mapped = {r[key]: r for r in rows}
    if len(mapped) != len(rows) or None in mapped or "" in mapped:
        raise ValueError(f"Duplicate or blank {key}")
    return mapped


def worksheet(ws, id_col):
    iterator = iter(ws.values)
    header = next(iterator)
    return [dict(zip(header, row)) for row in iterator if row[header.index(id_col)]]


def exact_keys(rows, key, title):
    if set(rows) != set(key):
        raise ValueError(f"ID set differs from local key in {title}")


def agreement(a, b):
    return {"n": len(a), "exact": sum(x == y for x, y in zip(a, b, strict=True)),
            "cohen_kappa": cohen_kappa(a, b),
            "confusion_current_vs_prior": dict(Counter(f"{x}|{y}" for x, y in zip(a, b, strict=True)))}


def main(a):
    folder = a.local
    workbook = folder / "human_labeling_AI_review.xlsx"
    key_path = folder / "key.json"
    key = json.loads(key_path.read_text(encoding="utf-8"))
    wb = openpyxl.load_workbook(workbook, read_only=True, data_only=True)
    reported_ai = "GPT-6.2 (workbook metadata)"
    narrative = load_workbook_narrative(workbook)
    nk = index(key["narrative"], "blind_id")
    exact_keys(index(narrative, "blind_id"), nk, "Narrative_Labels")
    en = a.semantic / "external100_blind.jsonl"
    batch = a.noise / "blind_batch.jsonl"
    suggestions = a.semantic / "external100_suggestions.jsonl"
    verdicts = a.noise / "independent_ai.jsonl"
    label_result, _ = compare(narrative, nk, load_source_texts(en, batch), load_prior_labels(suggestions, verdicts))
    if (len(narrative) != 106 or label_result["text_mismatch_with_source"]
            or label_result["n_matched_to_prior_labels"] != 106
            or label_result["human_verification_values"] != {"Pending": 106}):
        raise ValueError("Narrative coverage, verification or source mismatch")

    with a.cohort.open(encoding="utf-8-sig", newline="") as handle:
        cohort = index(list(csv.DictReader(handle)), "row_id")
    paired = index(lines(a.corpus), "source_id")
    if any(r["split"] not in ("train", "val") for r in paired.values()):
        raise ValueError("Input must be prefiltered Train/Dev")
    pk = index(key["pairs"], "blind_id")
    pairs = index(worksheet(wb["Preservation_OrigFewShot"], "Blind Pair ID"), "Blind Pair ID")
    exact_keys(pairs, pk, "Preservation_OrigFewShot")
    prior_by_source = index(lines(a.semantic / "preservation_key.jsonl"), "source_id")
    prior_texts = index(lines(a.semantic / "preservation_blind.jsonl"), "review_id")
    prior_decisions = index(lines(a.preservation_prior), "review_id")
    prior_recode = {"Preserved": "Preserved", "MeaningChanged": "Not Preserved",
                    "Changed": "Not Preserved", "Partially Preserved": "Partially Preserved",
                    "Not Preserved": "Not Preserved"}
    comparable, previous, unavailable = [], [], Counter()
    for blind_id, r in pairs.items():
        k = pk[blind_id]
        rid, split = k["row_id"], k["split"]
        source = paired[rid]
        if (split not in ("train", "val") or split != source["split"] or split != cohort[rid]["split"]
                or r["Original"] != source["source"] or r["Few-Shot Rewrite"] != source["rewrite"]
                or r["Overall"] not in OUTCOMES or r["Human verification"] != "Pending"):
            raise ValueError("Pair content, status or split mismatch")
        if rid not in prior_by_source:
            unavailable["no_prior_pair"] += 1
            continue
        prior_id = prior_by_source[rid]["review_id"]
        p = prior_texts[prior_id]
        if (p["source"], p["candidate"]) != (r["Original"], r["Few-Shot Rewrite"]):
            unavailable["different_text"] += 1
            continue
        verdict = prior_decisions.get(prior_id, {}).get("verdict")
        if verdict not in prior_recode:
            unavailable[f"unmapped_verdict:{verdict}"] += 1
            continue
        comparable.append(r["Overall"])
        previous.append(prior_recode[verdict])
    dims = ("Stance", "Values", "Attribution", "Responsibility", "Causality", "Strength", "Time", "Hedging", "Legitimacy")
    preservation = {"n": len(pairs), "overall": dict(Counter(r["Overall"] for r in pairs.values())),
                    "dimensions": {n: dict(Counter(r[n] for r in pairs.values())) for n in dims},
                    "previous_ai_review": agreement(comparable, previous), "uncompared": dict(unavailable)}

    ek = index(key["evidence"], "blind_id")
    evidence = worksheet(wb["Evidence_Marking"], "Blind ID")
    exact_keys({r["Blind ID"] for r in evidence}, ek, "Evidence_Marking")
    texts = index(lines(a.audit / "blind_texts.jsonl"), "blind_id")
    mask_path = a.audit / "mask_key.json"
    masks = index(json.loads(mask_path.read_text(encoding="utf-8")), "blind_id")
    prior_evidence = json.loads((a.audit / "gold_annotations.json").read_text(encoding="utf-8"))["spans"]
    roles = Counter()
    by_text = {r["source_blind_id"]: [] for r in ek.values()}
    seen = set()
    for row in evidence:
        src = ek[row["Blind ID"]]["source_blind_id"]
        text = texts[src]["text"]
        start, stop = row["Start (0-based)"], row["End (exclusive)"]
        role = ROLES[row["Role"]]
        ident = (src, start, stop, role)
        if (type(start) is not int or type(stop) is not int or not 0 <= start < stop <= len(text)
                or text != row["Text"] or text[start:stop] != row["Evidence Span (exact quote)"]
                or ident in seen or row["Human verification"] != "Pending"):
            raise ValueError("Evidence ID, offset, quote or verification mismatch")
        seen.add(ident)
        roles[role] += 1
        by_text[src].append((start, stop, role))
    if len(evidence) != 94 or len(by_text) != 30 or len(pairs) != 40:
        raise ValueError("Unexpected workbook size")
    total = Counter()
    per_role = {role: Counter() for role in ROLES.values()}
    current_roles, old_roles = [], []
    for src, spans in by_text.items():
        text = texts[src]["text"]
        tokens = tokenize(text)
        pred, unresolved = mark_spans(text, masks[src]["cue_spans"], tokens)
        current = {role: offset_mask(tokens, [(lo, hi) for lo, hi, r in spans if role == r])
                   for role in per_role}
        prior = {role: mark_spans(text, [s["text"] for s in prior_evidence[src] if s["cat"] == role], tokens)[0]
                 for role in per_role}
        covered = np.logical_or.reduce(list(current.values()))
        total.update(tokens=len(tokens), protected=int(pred.sum()), protected_unmarked=int((pred & ~covered).sum()),
                     unresolved_mask_cues=unresolved)
        for role in per_role:
            gold, previous_mask = current[role], prior[role]
            per_role[role].update(marked_tokens=int(gold.sum()), protected_marked_tokens=int((gold & pred).sum()),
                                  prior_marked_tokens=int(previous_mask.sum()),
                                  intersection_prior=int((gold & previous_mask).sum()))
        for i in range(len(tokens)):
            new = [r for r, m in current.items() if m[i]]
            old = [r for r, m in prior.items() if m[i]]
            if len(new) == len(old) == 1:
                current_roles.extend(new)
                old_roles.extend(old)
        for start, end, role in spans:
            hit = bool((offset_mask(tokens, [(start, end)]) & pred).any())
            per_role[role].update(spans=1, spans_with_mask_hit=int(hit))
    for panel in per_role.values():
        panel["marked_token_protection"] = (panel["protected_marked_tokens"] / panel["marked_tokens"]
                                              if panel["marked_tokens"] else None)
    report = {"experiment_id": "EXP-LBL-WORKBOOK-003", "annotation": reported_ai, "human_verification": "Pending",
              "inputs_sha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                  for p in (workbook, key_path, en, batch, suggestions, verdicts, a.cohort, a.corpus,
                            a.preservation_prior, a.semantic / "preservation_key.jsonl",
                            a.semantic / "preservation_blind.jsonl", a.audit / "blind_texts.jsonl",
                            mask_path, a.audit / "gold_annotations.json")},
              "narrative": label_result, "preservation": preservation,
              "evidence": {"n_spans": len(evidence), "texts": len(by_text), "roles": dict(roles),
                           "coverage_counts": dict(total), "by_role": per_role,
                           "agreement_on_joint_single_role_tokens": agreement(current_roles, old_roles)},
              "limits": "Evidence coverage is incomplete. Unmarked tokens are unknown. Role agreement conditions on both reviews marking one role."}
    a.out.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("local", "semantic", "noise", "cohort", "corpus", "audit", "preservation-prior", "out"):
        parser.add_argument("--" + name, required=True, type=Path)
    main(parser.parse_args())
