"""Paired failure, token frequency and schema audit for the matched Train cohort."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

import numpy as np

from evaluate import ROOT, load_templates, load_train_dev_pairs, OuterRecord, BASELINES
from neutralization.evaluation.protocol import mean_over_folds
from neutralization.template_structure import TOKENS, FIELDS, POLITICAL_LABEL


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--derived", type=Path, required=True)
    cli.add_argument("--templates", type=Path, required=True)
    args = cli.parse_args()
    private = ROOT / "local/template_structure"
    pairs, _ = load_train_dev_pairs(args.derived / "cohort_train_dev.csv", args.derived / "corpus_train_dev.jsonl")
    train = [p for p in pairs if p.split == "train"]
    rows = load_templates(args.templates / "corpus.jsonl", train)
    trace = [OuterRecord(**r) for r in json.loads((private / "predictions.json").read_text(encoding="utf-8"))
             if r["method"] in BASELINES]
    scores = mean_over_folds(trace)
    ref = scores["nested|original"]
    cases = {r["id"]: r for r in json.loads((private / "cases.json").read_text(encoding="utf-8"))}
    reports = {}
    for arm in ("Soft", "Strict", "Ultra"):
        key = f"template_{arm.lower()}"
        panel = scores[key]
        if ref["row_ids"] != panel["row_ids"]:
            raise ValueError("Case analysis requires identically ordered sources")
        a, b = (ref["p"] >= .5) == ref["y"], (panel["p"] >= .5) == panel["y"]
        categories = np.select([~a & b, a & ~b, a & b], ["corrected", "harmed", "both_correct"], "both_wrong")
        summaries = {}
        for status in ("corrected", "harmed", "both_correct", "both_wrong"):
            ids = [rid for rid, label in zip(ref["row_ids"], categories, strict=True) if label == status]
            summaries[status] = {"n": len(ids),
                "numeric_omissions": sum(bool(cases[i]["numbers_dropped"]) for i in ids),
                "numeric_additions": sum(bool(cases[i]["numbers_added"]) for i in ids)}
            for i in ids:
                cases[i][key + "_transition"] = status
        reports[arm] = summaries
    frequency = {}
    for name, texts in {
        "original": [p.original for p in train],
        "soft": [r["templates"]["Soft"] for r in rows.values()],
        "ultra": [r["templates"]["Ultra"] for r in rows.values()],
        "values": [" ".join(v for v in r["fields"].values() if v) for r in rows.values()],
    }.items():
        counts = [Counter(TOKENS.findall(t.lower())) for t in texts]
        doc_frequency = Counter(w for c in counts for w in c)
        n = sum(c.total() for c in counts)
        frequency[name] = {"mean_tokens": n / len(counts), "corpus_types": len(doc_frequency),
                           "repeated_token_fraction": sum(c.total()-len(c) for c in counts) / n,
                           "mass_terms_present_in_all_sources": sum(sum(c[w] for c in counts)
                               for w, df in doc_frequency.items() if df == len(counts)) / n}
    review_file = args.templates / "quality_train18.json"
    quality = json.loads(review_file.read_text(encoding="utf-8"))
    metadata = json.loads((args.templates / "corpus.manifest.json").read_text(encoding="utf-8"))
    report = {
        "experiment_id": "fixed-template-structure-v1",
        "inputs": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (
            args.derived / "cohort_train_dev.csv", args.derived / "corpus_train_dev.jsonl",
            args.derived / "representations.jsonl", args.templates / "corpus.jsonl", review_file,
            args.templates / "corpus.manifest.json", ROOT / "local/evaluation/predictions.json")},
        "historical_extractor": {k: metadata[k] for k in (
            "repo", "revision", "filename", "weight_sha256", "seed", "temperature", "max_tokens", "prompt")},
        "historical_renderer": "artifacts/experiments/fixed_template_20261130/extract.py",
        "field_order": FIELDS,
        "literal_label": {
            "source": sum(bool(POLITICAL_LABEL.search(p.original)) for p in train),
            "fields": sum(bool(POLITICAL_LABEL.search(" ".join(v or "" for v in r["fields"].values()))) for r in rows.values()),
        },
        "frequency": frequency,
        "transitions": reports,
        "historical_ai_review": quality["summary"],
        "field_presence": {f: sum(bool(r["fields"][f]) for r in rows.values()) for f in FIELDS},
    }
    (ROOT / "results/template_structure/manifest_and_audit.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8")
    (private / "cases_with_transitions.json").write_text(json.dumps(cases), encoding="utf-8")


if __name__ == "__main__":
    main()
