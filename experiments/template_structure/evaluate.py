"""Run new ablations on the frozen Train folds and reuse saved baseline scores."""
import argparse
from collections import Counter, defaultdict
from dataclasses import asdict
from functools import lru_cache
import hashlib
import json
import re
from pathlib import Path
import sys

import numpy as np
from sklearn.metrics import roc_auc_score
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "experiments/evaluation_repro"))
from run import ROOT, OuterRecord, binary, fit_lexical, leave_pair_of_authors_out_folds
from run import load_train_dev_pairs, load_representations, probabilities, summarize
from neutralization.evaluation.matched_metrics import metrics
from neutralization.template_structure import FIELDS, TOKENS, POLITICAL_LABEL, representations, structured, ultra_value

BASELINES = {"nested|original", "nested|few_shot", "template_soft", "template_strict",
             "template_ultra", "original_semantic_features", "few_shot_to_few_shot"}
CONFIG = Path(__file__).with_name("config.json")


def load_templates(path: Path, train: list) -> dict:
    by_hash = {p.row_id: hashlib.sha256(p.original.encode()).hexdigest() for p in train}
    found = {}
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            rid = row["id"]
            if rid not in by_hash:
                continue
            if row["source_sha256"] != by_hash[rid] or set(row["fields"]) != set(FIELDS) or rid in found:
                raise ValueError("Mismatched or duplicated template source")
            found[rid] = row
    if found.keys() != by_hash.keys():
        raise ValueError("Incomplete Train template coverage")
    return found


def preservation(quality: dict, records: list[OuterRecord]) -> dict:
    methods = {"template_soft": "Soft", "template_strict": "Strict", "template_ultra": "Ultra"}
    indexed = {r["id"]: r["arms"] for r in quality["sources"]}
    by_method = {m: [r for r in records if r.method == m] for m in (*methods, "nested|original")}
    ref = {(r.fold, r.row_id): r for r in by_method["nested|original"]}
    panels = {}
    for method, arm in methods.items():
        categories = defaultdict(set)
        for r in by_method[method]:
            review = indexed.get(r.row_id, {}).get(arm)
            status = ("unreviewed" if review is None else "all_guard_pass" if review["full_pass"] else
                      "partial_ai" if review["nli_pass"] or review["narrative_pass"] else "audited_failed")
            categories[status].add(r.row_id)
            categories["all"].add(r.row_id)
        panel = {}
        for status in ("all", "all_guard_pass", "partial_ai", "audited_failed", "unreviewed"):
            ids = categories[status]
            folds = defaultdict(list)
            for r in by_method[method]:
                if r.row_id in ids:
                    folds[r.fold].append(r)
            auc, base = [], []
            for items in folds.values():
                y = [r.y for r in items]
                if len(set(y)) > 1:
                    auc.append(roc_auc_score(y, [r.p_right for r in items]))
                    base.append(roc_auc_score(y, [ref[r.fold, r.row_id].p_right for r in items]))
            panel[status] = {"sources": len(ids), "scorable_folds": len(auc),
                             "mean_auc": float(np.mean(auc)) if auc else None,
                             "original_mean_auc": float(np.mean(base)) if base else None}
        panels[arm] = panel
    return panels


FOCUSED = {"ultra_length_numeric", "original_length_numeric", "values_unigrams",
           "values_unigrams_binary", "ultra_without_political_designations", "structured_with_roles"}


def focused(source, fields, ultra, rep):
    values = " ".join(ultra_value(v) for v in fields.values() if v)
    claims = structured(source, rep)
    parts = []
    for r in claims:
        parts.append(r["claim_candidate"].text)
        for key in ("claim_owner", "values", "responsibility", "state", "causal", "legitimacy", "modality", "uncertainty"):
            parts.extend(f"{key} {v}" for v in r[key])
        stance = r["author_stance_candidate"]
        if stance and re.fullmatch(r"[a-z_]+", stance) and stance not in {"left_wing", "right_wing"}:
            parts.append(f"stance_{stance}")
        if r["negation_candidate"]:
            parts.append("candidate_negation")
    return {"ultra_length_numeric": ultra, "original_length_numeric": source,
            "values_unigrams": values, "values_unigrams_binary": values,
            "ultra_without_political_designations": POLITICAL_LABEL.sub("", ultra),
            "structured_with_roles": " ".join(parts)}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--derived", type=Path, required=True)
    cli.add_argument("--templates", type=Path, required=True)
    cli.add_argument("--baselines", type=Path, default=ROOT / "local/evaluation/predictions.json")
    cli.add_argument("--focused", action="store_true", help="Append targeted controls without refitting earlier arms")
    args = cli.parse_args()
    cfg = json.loads(CONFIG.read_text(encoding="utf-8-sig"))
    pairs, _ = load_train_dev_pairs(args.derived / "cohort_train_dev.csv", args.derived / "corpus_train_dev.jsonl")
    train = [p for p in pairs if p.split == "train"]
    by_id = {p.row_id: p for p in train}
    templates = load_templates(args.templates / "corpus.jsonl", train)
    reps = load_representations(args.derived / "representations.jsonl")
    quality = json.loads((args.templates / "quality_train18.json").read_text(encoding="utf-8"))
    baseline = [OuterRecord(**r) for r in json.loads(args.baselines.read_text(encoding="utf-8"))
                if r["method"] in BASELINES]
    folds = leave_pair_of_authors_out_folds(train)
    expected = {(i, p.row_id, p.author, int(p.label == "Right-wing")) for i, (_, held) in enumerate(folds) for p in held}
    for name in BASELINES:
        rows = [r for r in baseline if r.method == name]
        if len(rows) != len(expected) or {(r.fold, r.row_id, r.author, r.y) for r in rows} != expected:
            raise ValueError(f"Invalid baseline coverage for {name}")
    private = ROOT / "local/template_structure"
    private.mkdir(parents=True, exist_ok=True)
    # Checkpoint is invalidated by the experiment source, inputs, config and ablation code.
    if args.focused:
        baseline = [OuterRecord(**r) for r in json.loads((private / "predictions.json").read_text(encoding="utf-8"))
                    if r["method"].removeprefix("nested|") not in FOCUSED]
    identity = hashlib.sha256(str(args.focused).encode())
    for path in (Path(__file__), CONFIG, ROOT / "src/neutralization/template_structure.py",
                 args.derived / "representations.jsonl", args.templates / "corpus.jsonl"):
        identity.update(path.read_bytes())
    for p in train:
        identity.update(json.dumps(asdict(p), sort_keys=True).encode())
    checkpoint = private / identity.hexdigest()
    checkpoint.mkdir(exist_ok=True)

    @lru_cache(maxsize=256)
    def score(fit_ids, held_ids):
        fit, held = [by_id[i] for i in fit_ids], [by_id[i] for i in held_ids]
        pool = [word for p in fit for word in TOKENS.findall(p.original.lower())]
        docs = []
        for p in fit + held:
            row = templates[p.row_id]
            fields, ultra = row["fields"], row["templates"]["Ultra"]
            rep = reps.get(p.original, {})
            docs.append(focused(p.original, fields, ultra, rep) if args.focused else
                        representations(p.original, fields, ultra, rep, cfg["seed"], pool))
        y = binary(fit)
        result = {}
        for key in docs[0]:
            strings = [r[key] or "emptyrepresentation" for r in docs]
            try:
                if key.endswith("_length_numeric"):
                    lengths = [[len(TOKENS.findall(t))] for t in strings]
                    standard = StandardScaler().fit(lengths[:len(fit)])
                    x, xt = standard.transform(lengths[:len(fit)]), standard.transform(lengths[len(fit):])
                elif key.startswith("values_unigrams"):
                    vec = TfidfVectorizer(ngram_range=(1, 1), min_df=2, sublinear_tf=True,
                                          binary=key.endswith("_binary"))
                    x, xt = vec.fit_transform(strings[:len(fit)]), vec.transform(strings[len(fit):])
                else:
                    x, xt = fit_lexical(strings[:len(fit)], strings[len(fit):])
            except ValueError as e:
                if "no terms remain" not in str(e).lower() and "empty vocabulary" not in str(e).lower():
                    raise
                result[key] = {c: np.full(len(held), y.mean()) for c in cfg["c"]}
                continue
            result[key] = {c: probabilities(x, xt, y, c) for c in cfg["c"]}
        return result

    def predictions(fit, held):
        return score(tuple(p.row_id for p in fit), tuple(p.row_id for p in held))

    records = list(baseline)
    dest = ROOT / "results/template_structure/aggregate.json"
    selections = json.loads(dest.read_text(encoding="utf-8"))["nested_selection"] if args.focused else []
    for i, (fit, held) in enumerate(folds):
        path = checkpoint / f"{i:02}.json"
        if path.exists():
            saved = json.loads(path.read_text(encoding="utf-8"))
        else:
            inner = defaultdict(list)
            y = []
            for inner_fit, inner_held in leave_pair_of_authors_out_folds(fit):
                y.extend(binary(inner_held))
                for arm, panel in predictions(inner_fit, inner_held).items():
                    for c, scores in panel.items():
                        inner[arm, c].extend(scores)
            chosen = {}
            for arm, c in inner:
                m = metrics(y, inner[arm, c])
                rank = (round(m["macro_f1"], 12), -m["brier"])
                if arm not in chosen or rank > chosen[arm][1]:
                    chosen[arm] = (c, rank)
            rows = []
            for arm, panel in predictions(fit, held).items():
                for name, c in ((arm, cfg["fixed_reference_c"]), (f"nested|{arm}", chosen[arm][0])):
                    rows.extend(asdict(OuterRecord(i, name, p.row_id, p.author, int(label), float(prob)))
                                for p, label, prob in zip(held, binary(held), panel[c], strict=True))
            saved = {"chosen": {arm: c for arm, (c, _) in chosen.items()}, "rows": rows}
            temporary = path.with_suffix(".tmp")
            temporary.write_text(json.dumps(saved), encoding="utf-8")
            temporary.replace(path)
        records.extend(OuterRecord(**r) for r in saved["rows"])
        if args.focused:
            selections[i].update(saved["chosen"])
        else:
            selections.append(saved["chosen"])
        print(f"Fold {i + 1}/{len(folds)}", flush=True)
    result = summarize(records)
    for panel in result.values():
        panel.pop("per_author")
    examples = []
    num = lambda s: set(re.findall(r"\b\d+(?:[.,]\d+)*\b", s))
    audit = Counter()
    explicit = re.compile(r"\b(?:left|right)[ -]wing\b", re.I)
    for p in train:
        row = templates[p.row_id]
        text = " ".join(v or "" for v in row["fields"].values())
        audit["numeric_sources_added"] += bool(num(text) - num(p.original))
        audit["numeric_sources_dropped"] += bool(num(p.original) - num(text))
        audit["explicit_political_term_introduced"] += bool(explicit.search(text)) and not explicit.search(p.original)
        audit["claim_missing"] += not bool(row["fields"]["claim"])
        audit["original_tokens"] += len(TOKENS.findall(p.original))
        audit["ultra_tokens"] += len(TOKENS.findall(row["templates"]["Ultra"]))
        audit["soft_tokens"] += len(TOKENS.findall(row["templates"]["Soft"]))
        audit["values_tokens"] += len(TOKENS.findall(text))
        claims = structured(p.original, reps.get(p.original, {}))
        audit["evidence_sources"] += bool(claims)
        examples.append({"id": p.row_id, "original": p.original, "fields": row["fields"],
                         "structured": claims, "numbers_dropped": sorted(num(p.original) - num(text)),
                         "numbers_added": sorted(num(text) - num(p.original))})
    for method in ("template_soft", "template_strict", "template_ultra"):
        ref = {(r.fold, r.row_id): r for r in baseline if r.method == "nested|original"}
        transitions = Counter()
        for r in baseline:
            if r.method == method:
                first = int(ref[r.fold, r.row_id].p_right >= .5) == r.y
                last = int(r.p_right >= .5) == r.y
                transitions["fixed" if last and not first else "broken" if first and not last else
                            "both_correct" if last else "both_wrong"] += 1
        result[method]["fold_row_transitions"] = transitions
    (private / "cases.json").write_text(json.dumps(examples, default=asdict), encoding="utf-8")
    (private / "predictions.json").write_text(json.dumps([asdict(r) for r in records]), encoding="utf-8")
    output = {"experiment": cfg["experiment_id"], "sources": len(train), "folds": len(folds),
              "audit": dict(audit), "preservation": preservation(quality, records),
              "methods": result, "nested_selection": selections}
    dest.write_text(json.dumps(output, indent=2, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
