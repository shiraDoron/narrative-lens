"""Comparable Train-only LPAO experiments. Write predictions under ignored local/."""
import argparse
import hashlib
import json
import re
import sys
from collections import defaultdict
from dataclasses import asdict
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer
from sklearn.metrics import (accuracy_score, balanced_accuracy_score, brier_score_loss,
                             f1_score, matthews_corrcoef, roc_auc_score)
from sklearn.multiclass import OneVsRestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from neutralization.author_invariance import conditional_author_contrasts
from neutralization.data.loader import leave_pair_of_authors_out_folds, load_train_dev_pairs
from neutralization.evaluation.protocol import OuterRecord, load_grid, outer_evaluation
from neutralization.models.linear import fit_lr, p_right
from neutralization.semantic_decomposition.semantic_mask import load_representations

SEED = 7
WORD = re.compile(r"[a-z]+(?:'[a-z]+)?", re.I)


def binary(rows):
    return np.array([r.label == "Right-wing" for r in rows], dtype=int)


def semantic(rep):
    return " ".join(f"sem_{group}_{value}" for group, values in rep["features"].items()
                    for value in values) or "sem_empty"


def style(text):
    tokens = WORD.findall(text.lower())
    n = max(len(tokens), 1)
    lengths = [len(WORD.findall(s)) for s in re.split(r"[.!?]+", text) if WORD.search(s)]
    lengths = lengths or [0]
    return {
        "punctuation": [text.count(c) / n for c in ",;:!?-()\""],
        "sentence_length": [np.mean(lengths), np.std(lengths), len(lengths), n],
        "lexical_diversity": [len(set(tokens)) / n, np.mean([len(w) for w in tokens] or [0])],
        "syntax_proxy": [text.count(c) / n for c in ("(", ")", ";", ":")] +
                        [len(re.findall(pattern, text, re.I)) / n for pattern in (
                         r"\b(?:because|although|unless|while|whereas|which|who)\b",
                         r"\b(?:was|were|is|are|been|be)\s+\w+(?:ed|en)\b",
                         r"\b(?:and|or|but|nor|yet)\b", r"\b\w+ly\b")],
        "function_frequency": [tokens.count(w) / n for w in sorted(ENGLISH_STOP_WORDS)],
    }


def fit_lexical(fit, held, min_df=2):
    vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=min_df)
    return vec.fit_transform(fit), vec.transform(held)


def probabilities(x, xt, y, c=1.0):
    return p_right(fit_lr(x, y, C=c, seed=SEED), xt, y.mean())


def penalized_logits(x, contrasts, xt, y, strength):
    """Fit logistic regression penalizing squared fit-only logit contrasts."""
    from scipy.optimize import minimize
    from scipy.special import expit

    diff = contrasts
    weights = len(y) / (2 * np.bincount(y)[y])

    def objective(theta):
        beta, bias = theta[:-1], theta[-1]
        z, delta = x @ beta + bias, diff @ beta
        residual = weights * (expit(z) - y)
        loss = weights @ (np.logaddexp(0, z) - y * z)
        loss += 0.5 * (beta @ beta + strength * (delta @ delta) + bias * bias)
        grad = x.T @ residual + beta + strength * (diff.T @ delta)
        return loss, np.r_[grad, residual.sum() + bias]

    result = minimize(objective, np.zeros(x.shape[1] + 1), jac=True, method="L-BFGS-B")
    if not result.success:
        raise RuntimeError(result.message)
    return expit(xt @ result.x[:-1] + result.x[-1])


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


def extra_predictions(fit, held, arms, reps):
    y = binary(fit)
    orig = [p.original for p in fit + held]
    few = [p.few_shot for p in fit + held]
    n = len(fit)
    for name, values in arms.items():
        texts = [values[p.row_id] for p in fit + held]
        yield name, probabilities(*fit_lexical(texts[:n], texts[n:]), y)
    for name, texts in (("original", orig), ("few_shot", few)):
        if all(t in reps and "features" in reps[t] for t in texts):
            semantic_texts = [semantic(reps[t]) for t in texts]
            yield name + "_semantic_features", probabilities(*fit_lexical(semantic_texts[:n], semantic_texts[n:]), y)
            joined = [t + " " + sem for t, sem in zip(texts, semantic_texts, strict=True)]
            yield name + "_plus_semantic", probabilities(*fit_lexical(joined[:n], joined[n:]), y)
        surface = [style(t) for t in texts]
        for group in (*surface[0], "all_style"):
            array = [row[group] if group != "all_style" else sum(row.values(), []) for row in surface]
            scale = StandardScaler().fit(array[:n])
            yield name + "_" + group, probabilities(scale.transform(array[:n]), scale.transform(array[n:]), y)
    for df in (1, 3, 5):
        yield f"document_frequency_{df}", probabilities(*fit_lexical(orig[:n], orig[n:], min_df=df), y)
    x, variants = fit_lexical(orig[:n], orig[n:] + few[:n])
    yield "paired_logit_penalty_1", penalized_logits(x, x - variants[len(held):], variants[:len(held)], y, 1.0)
    contrasts = conditional_author_contrasts(x, y, [p.author for p in fit])
    for strength in (1.0, 10.0):
        yield f"conditional_author_penalty_{strength:g}", penalized_logits(x, contrasts, variants[:len(held)], y, strength)
    yield "balanced_chance", np.full(len(held), 0.5)


def metrics(y, p):
    pred = p >= 0.5
    return {
        "auc": float(roc_auc_score(y, p)) if len(set(y)) == 2 else None,
        "macro_f1": float(f1_score(y, pred, average="macro", labels=[0, 1], zero_division=0)),
        "accuracy": float(accuracy_score(y, pred)),
        "balanced_accuracy": float(balanced_accuracy_score(y, pred)) if len(set(y)) == 2 else None,
        "mcc": float(matthews_corrcoef(y, pred)),
        "brier": float(brier_score_loss(y, p)),
    }


def summarize(records):
    methods = defaultdict(list)
    for r in records:
        methods[r.method].append(r)
    ref = methods["nested|original"]
    keys = {(r.fold, r.row_id, r.y, r.author) for r in ref}
    reference = {fold: metrics([r.y for r in ref if r.fold == fold],
                               np.array([r.p_right for r in ref if r.fold == fold]))
                 for fold in sorted({r.fold for r in ref})}
    summary = {}
    for name, values in methods.items():
        if len(values) != len(keys) or {(r.fold, r.row_id, r.y, r.author) for r in values} != keys:
            raise ValueError(f"Incompatible prediction coverage in {name}")
        folds, sources = defaultdict(list), defaultdict(list)
        for r in values:
            folds[r.fold].append(r)
            sources[r.row_id].append(r)
        pooled = [(group[0], np.mean([r.p_right for r in group])) for group in sources.values()]
        by_author = defaultdict(list)
        for row, p in pooled:
            by_author[row.author].append((row.y, p))
        scores = metrics([r.y for r, _ in pooled], np.array([p for _, p in pooled]))
        by_fold = {fold: metrics([r.y for r in rows], np.array([r.p_right for r in rows]))
                   for fold, rows in folds.items()}
        aucs = [m["auc"] for m in by_fold.values() if m["auc"] is not None]
        summary[name] = {
            "pooled": scores, "mean_fold_auc": float(np.mean(aucs)), "median_fold_auc": float(np.median(aucs)),
            "folds": by_fold,
            "fold_delta_vs_original": {k: {m: v - reference[k][m] for m, v in s.items() if v is not None}
                                       for k, s in by_fold.items()},
            "per_author": {a: {"n": len(group), **metrics(*[np.array(v) for v in zip(*group)])}
                           for a, group in by_author.items()},
        }
    # Rank nested family choices and fixed supplemental arms, without ranking grid variants twice.
    ranked = [name for name in summary if name.startswith("nested|") or "|" not in name]
    for name in ranked:
        cur = summary[name]
        cur["rank_pooled_auc"] = 1 + sum(summary[k]["pooled"]["auc"] > cur["pooled"]["auc"] for k in ranked)
        cur["rank_mean_fold_auc"] = 1 + sum(summary[k]["mean_fold_auc"] > cur["mean_fold_auc"] for k in ranked)
    return summary


def author_model(x, labels):
    return OneVsRestClassifier(LogisticRegression(solver="liblinear", class_weight="balanced",
                                                 random_state=SEED)).fit(x, labels)


def author_probe(train):
    """Known-author identification using stratified documents, distinct from LPAO."""
    authors = np.array([p.author for p in train])
    splitter = StratifiedKFold(n_splits=3, shuffle=True, random_state=SEED)
    out = {}
    for name in ("original", "few_shot"):
        texts = [getattr(p, name) for p in train]
        surface = [style(t) for t in texts]
        for group in ("tfidf", "punctuation", "sentence_length", "lexical_diversity", "function_frequency", "syntax_proxy", "all_style"):
            pred = np.empty(len(train), dtype=authors.dtype)
            for fit, held in splitter.split(texts, authors):
                if group == "tfidf":
                    x, xt = fit_lexical([texts[i] for i in fit], [texts[i] for i in held])
                else:
                    arr = np.array([r[group] if group != "all_style" else sum(r.values(), []) for r in surface])
                    scale = StandardScaler().fit(arr[fit])
                    x, xt = scale.transform(arr[fit]), scale.transform(arr[held])
                pred[held] = author_model(x, authors[fit]).predict(xt)
            out[f"{name}_{group}"] = {"accuracy": float(accuracy_score(authors, pred)),
                                     "macro_f1": float(f1_score(authors, pred, average="macro"))}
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--derived", type=Path, required=True)
    parser.add_argument("--historical", type=Path)
    parser.add_argument("--v3-cache", type=Path, default=ROOT / "local/evaluation/v3.json")
    parser.add_argument("--legacy-cache", type=Path)
    args = parser.parse_args()
    if not args.v3_cache.resolve().is_relative_to((ROOT / "local").resolve()):
        parser.error("V3 cache must live under the ignored local directory")
    private = ROOT / "local/evaluation"
    private.mkdir(parents=True, exist_ok=True)
    pairs, _ = load_train_dev_pairs(args.derived / "cohort_train_dev.csv", args.derived / "corpus_train_dev.jsonl")
    train = [p for p in pairs if p.split == "train"]
    reps = load_representations(args.derived / "representations.jsonl")
    if args.v3_cache.is_file():
        cached = json.loads(args.v3_cache.read_text(encoding="utf-8"))
        records = [OuterRecord(**r) for r in cached["records"]]
        choices = cached["choices"]
    else:
        seed, grid = load_grid(ROOT / "configs/feature_noise_v3.json")
        records, choices = outer_evaluation(train, grid, reps, seed)
        args.v3_cache.write_text(json.dumps({"records": [asdict(r) for r in records], "choices": choices}), encoding="utf-8")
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
        for name, scores in extra_predictions(fit, held, complete, reps):
            records.extend(OuterRecord(fold, name, p.row_id, p.author, int(y), float(score))
                           for p, y, score in zip(held, binary(held), scores, strict=True))
    if args.legacy_cache:
        records.extend(OuterRecord(**r) for r in json.loads(args.legacy_cache.read_text(encoding="utf-8")))
    summary = summarize(records)
    per_author = {name: values.pop("per_author") for name, values in summary.items()}
    (private / "per_author.json").write_text(json.dumps(per_author, indent=2), encoding="utf-8")
    (private / "predictions.json").write_text(json.dumps([asdict(r) for r in records]), encoding="utf-8")
    harrop = {name: values["froma-harrop"] for name, values in per_author.items()
              if "froma-harrop" in values and ("|" not in name or name.startswith("nested|"))}
    out = {"mixed_author_panel": harrop, "train_rows": len(train), "authors": len({p.author for p in train}), "folds": len(folds),
           "supplemental_coverage": coverage, "methods": summary, "known_author_probe": author_probe(train)}
    dest = ROOT / "results/evaluation_repro/lpao.json"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(out, indent=2, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
