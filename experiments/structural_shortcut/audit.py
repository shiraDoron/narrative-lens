"""Audit frozen predictions and export matched, local-only Model 2 pairs."""
import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import re

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, roc_auc_score
from sklearn.model_selection import StratifiedKFold

from common import ROOT, inputs, private_dir, topic_digest
from neutralization.data.loader import leave_pair_of_authors_out_folds
from neutralization.evaluation.protocol import OuterRecord, mean_over_folds
from neutralization.structural_shortcut import preservation_flags
from neutralization.template_structure import FIELDS

PRIVATE = ROOT / "local/structural_shortcut"
PUBLIC = ROOT / "results/structural_shortcut"
BASE = ROOT / "local/template_structure/predictions.json"
TOPICS = {
    "security_conflict": r"war|military|army|gaza|hamas|hostages?|terrorism|security",
    "law_government": r"courts?|judges?|legislation|government|elections?|parliament|democracy",
    "economy_services": r"economy|tax(?:es)?|budget|housing|welfare|jobs|healthcare",
    "identity_civil_rights": r"rights|religion|religious|identity|discrimination|racism|equality",
}


def topics(original):
    return [key for key, words in TOPICS.items() if re.search(r"\b(?:" + words + r")\b", original, re.I)] or ["other"]


def outcomes(original_correct, soft_correct):
    return ("both_correct" if original_correct else "corrected") if soft_correct else (
        "harmed" if original_correct else "both_wrong")


def counts(mask, ids):
    return {"n": len(ids), "filled": int(mask[ids].sum()),
            "rate": float(mask[ids].mean()) if ids else None}


def gap(mask, score, ids):
    full, empty = [score[[i for i in ids if mask[i] == state]] for state in (1, 0)]
    return float(full.mean() - empty.mean()) if len(full) and len(empty) else None


def author_probe(m, author):
    # Closed set: each author appears in fit and held. No label or text features.
    cv = StratifiedKFold(n_splits=min(5, min(Counter(author).values())), shuffle=True, random_state=7)
    pred, majority = np.empty_like(author), np.empty_like(author)
    for fit, held in cv.split(m, author):
        pred[held] = LogisticRegression(C=1, max_iter=1000).fit(m[fit], author[fit]).predict(m[held])
        majority[held] = Counter(author[fit]).most_common(1)[0][0]
    return {name: {"accuracy": accuracy_score(author, p), "macro_f1": f1_score(author, p, average="macro")}
            for name, p in (("mask", pred), ("majority", majority))}


def audit(train, rows, records):
    expected = {(k, p.row_id, p.author, int(p.label == "Right-wing"))
                for k, (_, held) in enumerate(leave_pair_of_authors_out_folds(train)) for p in held}
    for method in ("nested|original", "template_soft", "nested|missingness_only"):
        keys = [(r.fold, r.row_id, r.author, r.y) for r in records if r.method == method]
        if len(keys) != len(expected) or set(keys) != expected:
            raise ValueError(f"Invalid frozen prediction coverage for {method}")
    scores = mean_over_folds(records)
    ref, soft = [scores[k] for k in ("nested|original", "template_soft")]
    if any(panel["row_ids"] != ref["row_ids"] for panel in scores.values()):
        raise ValueError("Expected identical source order for all frozen arms")
    order = {rid: i for i, rid in enumerate(ref["row_ids"])}
    train = sorted(train, key=lambda p: order[p.row_id])
    m = np.array([[bool(rows[p.row_id]["fields"][f]) for f in FIELDS] for p in train], dtype=int)
    author_map = {a: f"A{i:02}" for i, a in enumerate(sorted({p.author for p in train}), 1)}
    author = np.array([author_map[p.author] for p in train])
    y = np.array([int(p.label == "Right-wing") for p in train])
    transitions = [outcomes(a, b) for a, b in zip((ref["p"] >= .5) == y, (soft["p"] >= .5) == y)]
    author_groups = {a: np.flatnonzero(author == a).tolist() for a in sorted(set(author))}
    mixed = {a: ids for a, ids in author_groups.items() if len(set(y[ids])) > 1}
    by_topic = defaultdict(list)
    for i, p in enumerate(train):
        for t in topics(p.original):
            by_topic[t].append(i)
    folds = leave_pair_of_authors_out_folds(train)
    archived = {(r.fold, r.row_id): r.p_right for r in records if r.method == "template_soft"}
    drop = defaultdict(list)
    for k, (fit, held) in enumerate(folds):
        tr, va = [[order[p.row_id] for p in group] for group in (fit, held)]
        def fit_mask(features):
            model = LogisticRegression(C=1, max_iter=1000).fit(m[tr][:, features], y[tr])
            return model.predict_proba(m[va][:, features])[:, 1]
        full = fit_mask(list(range(len(FIELDS))))
        for j, f in enumerate(FIELDS):
            other = fit_mask([i for i in range(len(FIELDS)) if i != j])
            contribution = (full >= .5).astype(int) == y[va]
            ablated = (other >= .5).astype(int) == y[va]
            fold_scores = np.zeros(len(train))
            fold_scores[va] = [archived[k, p.row_id] for p in held]
            drop[f].append({"fold": k, "fill": counts(m[:, j], va),
                            "soft_score_gap_present_minus_absent": gap(m[:, j], fold_scores, va),
                            "mask_auc_full_minus_without": roc_auc_score(y[va], full) - roc_auc_score(y[va], other),
                            "mask_decisions_helped": int((contribution & ~ablated).sum()),
                            "mask_decisions_harmed": int((~contribution & ablated).sum())})
    report = {"n": len(train), "folds": len(folds), "author_probe": author_probe(m, author),
              "author_label_counts": {a: {"left": int((1-y[ix]).sum()), "right": int(y[ix].sum())}
                                      for a, ix in author_groups.items()}, "fields": {}}
    for j, f in enumerate(FIELDS):
        col = m[:, j]
        report["fields"][f] = {
            "by_narrative": {str(label): counts(col, np.flatnonzero(y == label).tolist()) for label in (0, 1)},
            "by_author": {a: {**counts(col, ix), "soft_score_gap": gap(col, soft["p"], ix)}
                          for a, ix in author_groups.items()},
            "by_topic": {t: counts(col, ix) for t, ix in sorted(by_topic.items())},
            "soft_score_gap": gap(col, soft["p"], list(range(len(m)))),
            "soft_score_gap_by_label": {str(label): gap(col, soft["p"], np.flatnonzero(y == label).tolist())
                                        for label in (0, 1)},
            "mixed_by_label": {a: {str(l): counts(col, [i for i in ix if y[i] == l]) for l in (0, 1)}
                               for a, ix in mixed.items()},
            "soft_transition": {s: counts(col, [i for i, status in enumerate(transitions) if s == status])
                                for s in sorted(set(transitions))},
            "folds": drop[f],
        }
    report["mixed_author"] = {a: {"soft_auc": roc_auc_score(y[ix], soft["p"][ix]),
                                   "original_auc": roc_auc_score(y[ix], ref["p"][ix]),
                                   "mask_auc": roc_auc_score(y[ix], scores["nested|missingness_only"]["p"][ix]),
                                   "transitions": dict(Counter(transitions[i] for i in ix))}
                              for a, ix in mixed.items()}
    cases = []
    for i, p in enumerate(train):
        row = rows[p.row_id]
        cases.append({"id": p.row_id, "status": transitions[i], "original": p.original,
                      "soft": row["templates"]["Soft"], "ultra": row["templates"]["Ultra"],
                      "soft_cues": preservation_flags(p.original, row["templates"]["Soft"]),
                      "ultra_cues": preservation_flags(p.original, row["templates"]["Ultra"])})
    report["preservation_cues"] = {s: {"n": len(group), **{
        arm: {cue: {direction: sum(bool(c[arm][cue][direction]) for c in group)
                    for direction in ("removed", "added")} for cue in group[0][arm]}
        for arm in ("soft_cues", "ultra_cues")}}
        for s in sorted(set(transitions)) if (group := [c for c in cases if c["status"] == s])}
    return report, cases


def export(pairs, rows):
    for split, alias in (("train", "train"), ("val", "dev")):
        path = PRIVATE / f"model2_original_soft_ultra_{alias}.csv"
        records = sorted((p for p in pairs if p.split == split), key=lambda p: topic_digest(p.row_id))
        with path.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(["pair_id", "original", "soft", "ultra", "soft_label", "ultra_label", "notes"])
            for p in records:
                variants = rows[p.row_id]["templates"]
                writer.writerow([p.row_id, p.original, variants["Soft"], variants["Ultra"], "", "", ""])
    return dict(Counter(p.split for p in pairs))


def public_summary(report):
    result = {k: v for k, v in report.items() if k not in ("author_label_counts", "mixed_author")}
    result["fields"] = {
        field: {k: v for k, v in values.items() if k not in ("by_author", "mixed_by_label")}
        for field, values in report["fields"].items()
    }
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--derived", type=Path, required=True)
    cli.add_argument("--templates", type=Path, required=True)
    args = cli.parse_args()
    train, pairs, rows = inputs(args.derived, args.templates)
    private_dir()
    PUBLIC.mkdir(parents=True, exist_ok=True)
    records = [OuterRecord(**r) for r in json.loads(BASE.read_text(encoding="utf-8"))
               if r["method"] in {"nested|original", "template_soft", "nested|missingness_only"}]
    report, cases = audit(train, rows, records)
    report["export_counts"] = export(pairs, rows)
    (PRIVATE / "preservation_cases.json").write_text(json.dumps(cases, ensure_ascii=False, indent=2), encoding="utf-8")
    with (PRIVATE / "audit_by_author.json").open("x", encoding="utf-8") as handle:
        json.dump(report, handle, allow_nan=False, indent=2)
    (PUBLIC / "audit.json").write_text(json.dumps(public_summary(report), allow_nan=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
