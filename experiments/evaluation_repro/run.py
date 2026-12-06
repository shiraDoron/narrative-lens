"""Comparable Train-only LPAO experiments. Write predictions under ignored local/."""
import argparse
import hashlib
import json
import sys
from collections import defaultdict
from dataclasses import asdict
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import CountVectorizer, TfidfVectorizer
from sklearn.metrics import accuracy_score, f1_score
from sklearn.multiclass import OneVsRestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from neutralization.author_invariance import conditional_author_contrasts, penalized_logits
from neutralization.data.loader import Pair, leave_pair_of_authors_out_folds, load_train_dev_pairs
from neutralization.evaluation.matched_metrics import summarize
from neutralization.evaluation.protocol import (
    OuterRecord, load_grid, mean_over_folds, score_candidates, select_per_family, to_text_set,
)
from neutralization.preprocessing.style import style
from neutralization.models.linear import fit_lr, p_right
from neutralization.semantic_decomposition.semantic_mask import load_representations

SEED = 7


def binary(rows: list[Pair]) -> np.ndarray:
    return np.array([r.label == "Right-wing" for r in rows], dtype=int)


def semantic(rep):
    return " ".join(f"sem_{group}_{value}" for group, values in rep["features"].items()
                    for value in values) or "sem_empty"


def fit_lexical(fit: list[str], held: list[str], min_df: int = 2):
    vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=min_df)
    return vec.fit_transform(fit), vec.transform(held)


def probabilities(x, xt, y, c=1.0):
    return p_right(fit_lr(x, y, C=c, seed=SEED), xt, y.mean())


def supplemental(paths, train):
    """Bind each historical variant by source ID and exact original text or hash."""
    originals = {p.row_id: p.original for p in train}
    arms = defaultdict(dict)
    if paths is None:
        return arms
    generated = paths / "style_intervention_v2_20261026/generated_rewrites.jsonl"
    templates = paths / "fixed_template_20261130/corpus.jsonl"
    for path in (generated, templates):
        if not path.is_file():
            continue
        with path.open(encoding="utf-8") as handle:
            for line in handle:
                row = json.loads(line)
                source = row.get("row_id", row.get("id"))
                if source not in originals:
                    continue
                if path == generated:
                    name = {"Paraphrase": "paraphrase", "Normalized": "uniform"}.get(row["condition"])
                    matched = row["original"] == originals[source]
                    variants = {name: row["rewrite"]} if name else {}
                else:
                    matched = row["source_sha256"] == hashlib.sha256(originals[source].encode()).hexdigest()
                    variants = {f"template_{k.lower()}": v for k, v in row["templates"].items()}
                for arm, value in variants.items():
                    if matched and value and source in arms[arm]:
                        raise ValueError(f"Duplicate source in {arm}")
                    if matched and value:
                        arms[arm][source] = value
    return arms


def extra_predictions(fit, held, arms, reps, parsed=None):
    y = binary(fit)
    orig = [p.original for p in fit + held]
    few = [p.few_shot for p in fit + held]
    n = len(fit)
    for name, values in arms.items():
        texts = [values[p.row_id] for p in fit + held]
        yield name, probabilities(*fit_lexical(texts[:n], texts[n:]), y)
    fit_rewrite, test_original_and_rewrite = fit_lexical(few[:n], orig[n:] + few[n:])
    held_count = len(held)
    yield "few_shot_to_original", probabilities(fit_rewrite, test_original_and_rewrite[:held_count], y)
    yield "few_shot_to_few_shot", probabilities(fit_rewrite, test_original_and_rewrite[held_count:], y)
    for name, texts in (("original", orig), ("few_shot", few)):
        if all(t in reps and "features" in reps[t] for t in texts):
            semantic_texts = [semantic(reps[t]) for t in texts]
            yield name + "_semantic_features", probabilities(*fit_lexical(semantic_texts[:n], semantic_texts[n:]), y)
            joined = [t + " " + sem for t, sem in zip(texts, semantic_texts, strict=True)]
            yield name + "_plus_semantic", probabilities(*fit_lexical(joined[:n], joined[n:]), y)
        surface = [style(t, parsed) for t in texts]
        for group in (*surface[0], "all_style"):
            array = [row[group] if group != "all_style" else sum(row.values(), []) for row in surface]
            scale = StandardScaler().fit(array[:n])
            yield name + "_" + group, probabilities(scale.transform(array[:n]), scale.transform(array[n:]), y)
    for df in (1, 3, 5):
        yield f"document_frequency_{df}", probabilities(*fit_lexical(orig[:n], orig[n:], min_df=df), y)
    x, variants = fit_lexical(orig[:n], orig[n:] + few[:n])
    df = np.asarray((x > 0).sum(axis=0)).ravel()
    for name, order in (("common", np.argsort(-df, kind="stable")), ("rare", np.argsort(df, kind="stable"))):
        keep = order[round(0.25 * len(order)):]
        yield f"document_frequency_remove_{name}_25pct", probabilities(x[:, keep], variants[:len(held), keep], y)
    counts = CountVectorizer(min_df=2, ngram_range=(1, 2))
    yield "word_counts", probabilities(counts.fit_transform(orig[:n]), counts.transform(orig[n:]), y)
    yield "paired_logit_penalty_1", penalized_logits(x, x - variants[len(held):], variants[:len(held)], y, 1.0)
    contrasts = conditional_author_contrasts(x, y, [p.author for p in fit])
    for strength in (1.0, 10.0):
        yield f"conditional_author_penalty_{strength:g}", penalized_logits(x, contrasts, variants[:len(held)], y, strength)
    feature_mass = np.asarray(contrasts.power(2).sum(axis=0)).ravel()
    weights = 1 / np.sqrt(1 + 10 * feature_mass)
    yield "conditional_author_feature_penalty_10", probabilities(
        x.multiply(weights), variants[:len(held)].multiply(weights), y
    )
    yield "balanced_chance", np.full(len(held), 0.5)


def author_model(x, labels):
    return OneVsRestClassifier(LogisticRegression(solver="liblinear", class_weight="balanced",
                                                 random_state=SEED)).fit(x, labels)


def author_probe(train: list[Pair], parsed: dict | None = None, reps: dict | None = None) -> dict:
    """Known-author identification using stratified documents, distinct from LPAO."""
    authors = np.array([p.author for p in train])
    splitter = StratifiedKFold(n_splits=3, shuffle=True, random_state=SEED)
    values, counts = np.unique(authors, return_counts=True)
    majority = np.full(len(authors), values[np.argmax(counts)])
    out = {"majority_author": {"accuracy": float(accuracy_score(authors, majority)),
                               "macro_f1": float(f1_score(authors, majority, average="macro"))}}
    for name in ("original", "few_shot"):
        texts = [getattr(p, name) for p in train]
        surface = [style(t, parsed) for t in texts]
        include_semantic = reps is not None and all(t in reps and "features" in reps[t] for t in texts)
        groups = ("tfidf", *surface[0], "all_style", *(("semantic",) if include_semantic else ()))
        for group in groups:
            pred = np.empty(len(train), dtype=authors.dtype)
            for fit, held in splitter.split(texts, authors):
                if group in ("tfidf", "semantic"):
                    values = texts if group == "tfidf" else [semantic(reps[t]) for t in texts]
                    x, xt = fit_lexical([values[i] for i in fit], [values[i] for i in held])
                else:
                    arr = np.array([r[group] if group != "all_style" else sum(r.values(), []) for r in surface])
                    scale = StandardScaler().fit(arr[fit])
                    x, xt = scale.transform(arr[fit]), scale.transform(arr[held])
                pred[held] = author_model(x, authors[fit]).predict(xt)
            out[f"{name}_{group}"] = {"accuracy": float(accuracy_score(authors, pred)),
                                     "macro_f1": float(f1_score(authors, pred, average="macro"))}
        # Stratify within each narrative label where at least two writers have enough sources.
        for label in (0, 1):
            eligible = [a for a in np.unique(authors) if np.sum((authors == a) & (binary(train) == label)) >= 3]
            ids = np.flatnonzero(np.isin(authors, eligible) & (binary(train) == label))
            if len(eligible) < 2:
                continue
            pred = np.empty(len(ids), dtype=authors.dtype)
            arr = np.array([sum(surface[i].values(), []) for i in ids])
            for left, right in splitter.split(arr, authors[ids]):
                scale = StandardScaler().fit(arr[left])
                pred[right] = author_model(scale.transform(arr[left]), authors[ids[left]]).predict(scale.transform(arr[right]))
            out[f"{name}_all_style_within_label_{label}"] = {
                "accuracy": float(accuracy_score(authors[ids], pred)), "n": len(ids),
                "authors": len(eligible), "majority_accuracy": max(np.unique(authors[ids], return_counts=True)[1]) / len(ids),
                "macro_f1": float(f1_score(authors[ids], pred, average="macro")),
            }

    # Probe author identifiability from the scalar narrative score itself.
    texts = [p.original for p in train]
    y = binary(train)
    for strength in (0.0, 1.0, 10.0):
        pred = np.empty(len(train), dtype=authors.dtype)
        for fit, held in splitter.split(texts, authors):
            x, xt = fit_lexical([texts[i] for i in fit], [texts[i] for i in held])
            contrasts = conditional_author_contrasts(x, y[fit], authors[fit])
            # Fit the probe on scores produced by cross-fitting within its own training partition.
            inner_scores = np.empty(len(fit))
            inner = StratifiedKFold(n_splits=2, shuffle=True, random_state=SEED)
            for left, right in inner.split(fit, authors[fit]):
                il, ir = fit[left], fit[right]
                xi, xit = fit_lexical([texts[i] for i in il], [texts[i] for i in ir])
                ci = conditional_author_contrasts(xi, y[il], authors[il])
                inner_scores[right] = penalized_logits(xi, ci, xit, y[il], strength)
            test_scores = penalized_logits(x, contrasts, xt, y[fit], strength)
            pred[held] = author_model(inner_scores[:, None], authors[fit]).predict(test_scores[:, None])
        out[f"narrative_logit_author_penalty_{strength:g}"] = {
            "accuracy": float(accuracy_score(authors, pred)),
            "macro_f1": float(f1_score(authors, pred, average="macro")),
        }
    return out


def nested_with_checkpoints(train: list[Pair], reps: dict, checkpoint_dir: Path) -> tuple[list[OuterRecord], list[dict]]:
    """Resume outer folds independently, using the shared Train-only inner selector."""
    seed, grid = load_grid(ROOT / "configs/feature_noise_v3.json")
    checkpoint_dir.mkdir(parents=True, exist_ok=True)
    records, choices = [], []
    for i, (fit, held) in enumerate(leave_pair_of_authors_out_folds(train)):
        path = checkpoint_dir / f"fold_{i:02d}.json"
        if path.is_file():
            saved = json.loads(path.read_text(encoding="utf-8"))
        else:
            sel = select_per_family(leave_pair_of_authors_out_folds(fit), grid, reps, seed)
            fit_set, _ = to_text_set(fit, reps)
            held_set, _ = to_text_set(held, reps)
            scores = score_candidates(fit_set, held_set, grid, seed)
            scores.update({f"nested|{family}": scores[name] for family, name in sel.chosen.items()})
            values = [OuterRecord(i, method, p.row_id, p.author, int(y), float(prob))
                      for method, ps in scores.items()
                      for p, y, prob in zip(held, held_set.y, ps, strict=True)]
            saved = {"chosen": sel.chosen, "records": [asdict(row) for row in values]}
            temporary = path.with_suffix(".tmp")
            temporary.write_text(json.dumps(saved), encoding="utf-8")
            temporary.replace(path)
            print(f"Computed nested outer fold {i + 1}", flush=True)
        choices.append({"fold": i, "chosen": saved["chosen"], "inner_folds": len(leave_pair_of_authors_out_folds(fit))})
        records.extend(OuterRecord(**row) for row in saved["records"])
    return records, choices


def replay_frozen_choices(train: list[Pair], reps: dict, path: Path) -> tuple[list[OuterRecord], list[dict]]:
    """Replay published inner selections, verifying all pooled AUCs against their archive."""
    archived = json.loads(path.read_text(encoding="utf-8"))
    seed, grid = load_grid(ROOT / "configs/feature_noise_v3.json")
    choices = archived["nested_selection_per_fold"]
    folds = leave_pair_of_authors_out_folds(train)
    if len(folds) != len(choices) or len(train) != archived["protocol"]["train_pairs"]:
        raise ValueError("Archived selection does not match cohort dimensions")
    if seed != archived["protocol"]["seed"] or [c.name for c in grid] != archived["protocol"]["candidates"]:
        raise ValueError("Archived selection does not match candidate grid and seed")
    result = []
    for i, ((fit, held), choice) in enumerate(zip(folds, choices, strict=True)):
        if choice["fold"] != i:
            raise ValueError("Archived selection uses unexpected fold order")
        fit_set, missing_fit = to_text_set(fit, reps)
        held_set, missing_held = to_text_set(held, reps)
        if (missing_fit, missing_held) != (
            choice["missing_representations_fit"], choice["missing_representations_test"]
        ):
            raise ValueError("Archived selection has different semantic cache coverage")
        scores = score_candidates(fit_set, held_set, grid, seed)
        for family, name in choice["chosen"].items():
            scores[f"nested|{family}"] = scores[name]
        for method, probabilities in scores.items():
            result.extend(OuterRecord(i, method, p.row_id, p.author, int(y), float(prob))
                          for p, y, prob in zip(held, held_set.y, probabilities, strict=True))
        print(f"Replayed archived choices: {i + 1}/{len(folds)}", flush=True)
    outcomes = summarize(result)
    for group in ("train_nested_outer", "train_fixed_candidates"):
        for name, metrics in archived[group].items():
            if not np.isclose(outcomes[name]["pooled"]["auc"], metrics["roc_auc"], atol=1e-9, rtol=0):
                raise ValueError(f"Archived AUC mismatch for {name}")
    return result, choices


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--derived", type=Path, required=True)
    parser.add_argument("--historical", type=Path)
    parser.add_argument("--v3-cache", type=Path, default=ROOT / "local/evaluation/v3.json")
    parser.add_argument("--legacy-cache", type=Path)
    parser.add_argument("--syntax-cache", type=Path)
    parser.add_argument("--frozen-v3-choices", type=Path)
    args = parser.parse_args()
    if not args.v3_cache.resolve().is_relative_to((ROOT / "local").resolve()):
        parser.error("V3 cache must live under the ignored local directory")
    args.v3_cache.parent.mkdir(parents=True, exist_ok=True)
    private = ROOT / "local/evaluation"
    private.mkdir(parents=True, exist_ok=True)
    pairs, _ = load_train_dev_pairs(args.derived / "cohort_train_dev.csv", args.derived / "corpus_train_dev.jsonl")
    train = [p for p in pairs if p.split == "train"]
    reps_path = args.derived / "representations.jsonl"
    reps = load_representations(reps_path)
    identity = hashlib.sha256()
    for row in train:
        identity.update(json.dumps(asdict(row), sort_keys=True).encode())
    for path in (reps_path, ROOT / "configs/feature_noise_v3.json",
                 ROOT / "src/neutralization/noise_detection/feature_noise_v3.py",
                 ROOT / "src/neutralization/evaluation/protocol.py",
                 ROOT / "src/neutralization/semantic_decomposition/semantic_mask.py"):
        identity.update(path.read_bytes())
    fingerprint = identity.hexdigest()
    if args.frozen_v3_choices:
        mode = "archived_inner_choices_verified"
        records, choices = replay_frozen_choices(train, reps, args.frozen_v3_choices)
        if not args.v3_cache.exists():
            args.v3_cache.write_text(json.dumps({"origin": mode, "fingerprint": fingerprint,
                                                "records": [asdict(r) for r in records], "choices": choices}),
                                     encoding="utf-8")
    elif args.v3_cache.is_file():
        cached = json.loads(args.v3_cache.read_text(encoding="utf-8"))
        mode = cached.get("origin", "imported_outer_prediction_checkpoint")
        if cached.get("fingerprint") not in (None, fingerprint):
            raise ValueError("V3 checkpoint does not match data and code fingerprints")
        records = [OuterRecord(**r) for r in cached["records"]]
        choices = cached["choices"]
    else:
        mode = "nested_outer_refit"
        records, choices = nested_with_checkpoints(train, reps, private / "v3_folds" / fingerprint)
        args.v3_cache.write_text(json.dumps({"records": [asdict(r) for r in records], "choices": choices, "fingerprint": fingerprint, "origin": mode}), encoding="utf-8")
    syntax = json.loads(args.syntax_cache.read_text(encoding="utf-8")) if args.syntax_cache else {}
    manifest = {}
    input_paths = [args.derived / name for name in ("cohort_train_dev.csv", "corpus_train_dev.jsonl", "representations.jsonl")]
    if args.historical:
        input_paths.extend(args.historical / path for path in (
            "style_intervention_v2_20261026/generated_rewrites.jsonl", "fixed_template_20261130/corpus.jsonl"))
    for path in input_paths:
        if path.exists():
            manifest[path.parent.name + "/" + path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    candidates = supplemental(args.historical, train)
    coverage = {name: len(values) for name, values in candidates.items()}
    complete = {name: values for name, values in candidates.items() if len(values) == len(train)}
    folds = leave_pair_of_authors_out_folds(train)
    expected = {(fold, p.row_id, p.author, int(p.label == "Right-wing"))
                for fold, (_, held) in enumerate(folds) for p in held}
    actual = {(r.fold, r.row_id, r.author, r.y) for r in records if r.method == "nested|original"}
    if actual != expected:
        raise ValueError("V3 prediction cache does not match the current Train folds")
    for fold, (fit, held) in enumerate(folds):
        for name, scores in extra_predictions(fit, held, complete, reps, syntax.get("features")):
            records.extend(OuterRecord(fold, name, p.row_id, p.author, int(y), float(score))
                           for p, y, score in zip(held, binary(held), scores, strict=True))
    if args.legacy_cache:
        records.extend(OuterRecord(**r) for r in json.loads(args.legacy_cache.read_text(encoding="utf-8")))
    summary = summarize(records)
    per_author = {name: values.pop("per_author") for name, values in summary.items()}
    (private / "per_author.json").write_text(json.dumps(per_author, indent=2), encoding="utf-8")
    pooled = mean_over_folds(records)
    pooled_rows = {name: [{"row_id": rid, "author": author, "y": int(y), "p_right": float(p)}
                          for rid, author, y, p in zip(panel["row_ids"], panel["authors"], panel["y"], panel["p"], strict=True)]
                   for name, panel in pooled.items()}
    (private / "pooled_sources.json").write_text(json.dumps(pooled_rows), encoding="utf-8")
    (private / "predictions.json").write_text(json.dumps([asdict(r) for r in records]), encoding="utf-8")
    harrop = {name: values["froma-harrop"] for name, values in per_author.items()
              if "froma-harrop" in values and ("|" not in name or name.startswith("nested|"))}
    out = {"mixed_author_panel": harrop, "train_rows": len(train), "authors": len({p.author for p in train}), "folds": len(folds),
           "input_sha256": manifest,
           "v3_checkpoint_mode": mode,
           "v3_train_fingerprint": fingerprint, "prediction_rows": len(records), "fold_rows_per_method": len(expected), "syntax_parser": {k: v for k, v in syntax.items() if k != "features"},
           "supplemental_coverage": coverage, "methods": summary, "known_author_probe": author_probe(train, syntax.get("features"), reps)}
    dest = ROOT / "results/evaluation_repro/lpao.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, indent=2, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
