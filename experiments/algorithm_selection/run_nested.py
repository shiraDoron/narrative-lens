"""Nested Train-only comparison of evidence-aware and structural-channel arms."""

from __future__ import annotations

import argparse
import csv
import hashlib
import itertools
import json
from collections import OrderedDict
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from scipy.sparse import csr_matrix, hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, roc_auc_score
from sklearn.model_selection import StratifiedKFold

from neutralization.data.loader import Pair, leave_pair_of_authors_out_folds
from neutralization.evaluation.metrics import classification_metrics
from neutralization.models.linear import fit_lr, labels_to_binary, p_right
from neutralization.noise_detection.feature_noise_v3 import (
    TextSet,
    build_state,
    noise_score,
    protected_features,
)
from neutralization.semantic_decomposition.anchored_evidence import (
    evidence_text,
    extract_anchored_evidence,
)
from neutralization.semantic_decomposition.semantic_mask import protection_matrix
from neutralization.template_structure import FIELDS, ultra_value

SEED = 7
HEADER = ["pair_id", "author", "narrative_name", "original", "few_shot", "soft", "ultra"]
GROUPS = (FIELDS[:4], FIELDS[4:9], FIELDS[9:])
TEXT_ARMS = ("Original", "Few-Shot", "Fixed Template Soft", "Evidence Only", "Field Values Only")
FAMILY_ORDER = (*TEXT_ARMS, "Content and Mask", "Combined Method")
C_FIXED = 1.0
_TRAIN_CACHE: OrderedDict[tuple[tuple[str, ...], tuple[str, ...]], dict[str, Any]] = OrderedDict()
_TRAIN_CACHE_LIMIT = 24


@dataclass(frozen=True)
class Source:
    pair: Pair
    soft: str
    ultra: str
    values: str
    mask: np.ndarray
    evidence: dict[str, Any]


@dataclass(frozen=True)
class Candidate:
    family: str
    name: str
    config: dict[str, float]


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_ultra(text: str) -> dict[str, str | None]:
    sections = text.split("\n\n")
    if len(sections) != len(GROUPS):
        raise ValueError("Unexpected fixed-template section count")
    fields: dict[str, str | None] = {}
    for section, names in zip(sections, GROUPS, strict=True):
        headers = [f"{name.capitalize()}: " for name in names]
        if not section.startswith(headers[0]) or not section.endswith("."):
            raise ValueError("Malformed fixed-template section")
        remaining = section.removeprefix(headers[0])
        for name, header in zip(names[:-1], headers[1:], strict=True):
            value, sep, remaining = remaining.partition(". " + header)
            if not sep:
                raise ValueError(f"Missing boundary for field {name}")
            fields[name] = None if value == "unspecified" else value
        value = remaining[:-1]
        fields[names[-1]] = None if value == "unspecified" else value
    return fields


def load_sources(path: Path, manifest: Path) -> list[Source]:
    meta = json.loads(manifest.read_text(encoding="utf-8"))
    checksum = digest(path)
    if meta.get("split") != "train" or meta.get("sources") != 96 or meta.get("train_only_output_sha256") != checksum:
        raise ValueError("Input is not the verified 96-source Train-only export")
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != HEADER:
            raise ValueError("Unexpected joined Train schema")
        rows = list(reader)
    if len(rows) != 96 or len({r["pair_id"] for r in rows}) != 96:
        raise ValueError("Expected 96 unique Train sources")
    output = []
    for row in rows:
        if row["narrative_name"] not in ("Left-wing", "Right-wing"):
            raise ValueError("Unexpected label")
        fields = parse_ultra(row["ultra"])
        values = " ".join(ultra_value(fields[f]) for f in FIELDS if fields[f])
        pair = Pair(row["pair_id"], row["author"], row["narrative_name"], "train",
                    row["original"], row["few_shot"])
        output.append(Source(pair, row["soft"], row["ultra"], values,
                             np.asarray([bool(fields[f]) for f in FIELDS], dtype=float),
                             extract_anchored_evidence(row["original"])))
    return output


def candidates() -> list[Candidate]:
    output = []
    for arm in TEXT_ARMS:
        output.append(Candidate(arm, f"{arm}|C={C_FIXED:g}", {"C": C_FIXED}))
    for beta in (0.25, 1.0):
        output.append(Candidate("Content and Mask", f"Content and Mask|C={C_FIXED:g}|mask={beta:g}",
                                {"C": C_FIXED, "mask_weight": beta}))
    for strength, quantile, beta in itertools.product(
            (0.0, 0.5, 1.0), (0.75, 0.90), (0.0, 0.5, 1.0)):
        cfg = {"C": C_FIXED, "strength": strength, "noise_quantile": quantile, "mask_weight": beta}
        name = (f"Combined Method|C={C_FIXED:g}|lambda={strength:g}|q={quantile:g}|mask={beta:g}")
        output.append(Candidate("Combined Method", name, cfg))
    return output


def _arm_text(source: Source, arm: str) -> str:
    if arm == "Original":
        return source.pair.original
    if arm == "Few-Shot":
        return source.pair.few_shot
    if arm == "Fixed Template Soft":
        return source.soft
    if arm == "Evidence Only":
        return evidence_text(source.evidence)
    if arm == "Field Values Only":
        return source.values
    raise KeyError(arm)


def _vectorize(train_texts: list[str], test_texts: list[str]):
    vectorizer = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=2)
    try:
        x_train = vectorizer.fit_transform(train_texts)
        return x_train, vectorizer.transform(test_texts)
    except ValueError as exc:
        if "empty vocabulary" not in str(exc).lower() and "no terms remain" not in str(exc).lower():
            raise
        return csr_matrix((len(train_texts), 1)), csr_matrix((len(test_texts), 1))


def _fit_vectorizer(train_texts: list[str]):
    vectorizer = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=2)
    try:
        return vectorizer, vectorizer.fit_transform(train_texts)
    except ValueError as exc:
        if "empty vocabulary" not in str(exc).lower() and "no terms remain" not in str(exc).lower():
            raise
        return None, csr_matrix((len(train_texts), 1))


def _transform(vectorizer, texts: list[str]):
    return vectorizer.transform(texts) if vectorizer is not None else csr_matrix((len(texts), 1))


def _text_set(sources: list[Source]) -> TextSet:
    return TextSet(
        row_ids=[s.pair.row_id for s in sources],
        original=[s.pair.original for s in sources],
        rewrite=[s.pair.few_shot for s in sources],
        original_reps=[s.evidence for s in sources],
        rewrite_reps=[extract_anchored_evidence(s.pair.few_shot) for s in sources],
        y=labels_to_binary([s.pair.label for s in sources]),
        authors=np.asarray([s.pair.author for s in sources]),
    )


def split_features(train: list[Source], test: list[Source]) -> dict[str, Any]:
    # Inner folds from different outer folds can share fit IDs while having different
    # held-out sources. Key the fitted state by both sides so cached test transforms
    # and masks can never leak across those distinct splits.
    key = (tuple(sorted(s.pair.row_id for s in train)),
           tuple(sorted(s.pair.row_id for s in test)))
    base = _TRAIN_CACHE.get(key)
    if base is None:
        fitted = {}
        for arm in TEXT_ARMS:
            train_texts = ([s.pair.original for s in train] if arm == "Few-Shot"
                           else [_arm_text(s, arm) for s in train])
            fitted[arm] = _fit_vectorizer(train_texts)
        state = build_state(_text_set(train), seed=SEED)
        base = {"fitted": fitted, "state": state, "mask_train": np.stack([s.mask for s in train]),
                "combined_content": {}}
        _TRAIN_CACHE[key] = base
        _TRAIN_CACHE.move_to_end(key)
        while len(_TRAIN_CACHE) > _TRAIN_CACHE_LIMIT:
            _TRAIN_CACHE.popitem(last=False)
    else:
        _TRAIN_CACHE.move_to_end(key)
    matrix = {}
    for arm in TEXT_ARMS:
        test_texts = ([s.pair.few_shot for s in test] if arm == "Few-Shot"
                      else [_arm_text(s, arm) for s in test])
        vectorizer, x_train = base["fitted"][arm]
        matrix[arm] = (x_train, _transform(vectorizer, test_texts))
    state = base["state"]
    mask_test = np.stack([s.mask for s in test])
    cache: dict[str, Any] = {"matrix": matrix, "combined": {}, "mask_train": base["mask_train"],
                             "mask_test": mask_test, "state": state, "base": base,
                             "orig": (state.X, state.vectorizer.transform([s.pair.original for s in test]).toarray())}
    return cache


def combined_matrix(cache: dict[str, Any], candidate: Candidate):
    cfg = candidate.config
    key = tuple(cfg[k] for k in ("strength", "noise_quantile", "mask_weight"))
    if key in cache["combined"]:
        return cache["combined"][key]
    state = cache["state"]
    content_key = (cfg["strength"], cfg["noise_quantile"])
    content = cache["base"]["combined_content"].get(content_key)
    if content is None:
        noise = noise_score(state)
        is_protected = protected_features(state)
        eligible = ~is_protected
        score_cut = float(np.quantile(noise[eligible], cfg["noise_quantile"])) if eligible.any() else 1.0
        candidate_features = eligible & (noise >= score_cut)
        effective = noise * candidate_features
        factor_train = 1.0 - cfg["strength"] * effective[None, :] * (1.0 - state.sem)
        test_texts = cache["test_texts"]
        sem_test = protection_matrix(state.vectorizer, [s.evidence for s in test_texts])
        factor_test = 1.0 - cfg["strength"] * effective[None, :] * (1.0 - sem_test)
        content_train = state.X * factor_train
        content_test = cache["orig"][1] * factor_test
        content = {"fit": content_train, "test": content_test,
                   "diagnostic": {"candidate_features": int(candidate_features.sum()),
                                  "downweighted_features": int(np.any(factor_train < 1.0, axis=0).sum()),
                                  "protection_rate": float(state.sem.mean()), "score_cut": score_cut}}
        cache["base"]["combined_content"][content_key] = content
    content_train, content_test = content["fit"], content["test"]
    beta = cfg["mask_weight"]
    x_train = np.hstack((content_train, cache["mask_train"] * beta))
    x_test = np.hstack((content_test, cache["mask_test"] * beta))
    result = {"fit": x_train, "test": x_test, "content_fit": content_train,
              "content_test": content_test, "diagnostic": content["diagnostic"]}
    cache["combined"][key] = result
    return result


def matrices_for(candidate: Candidate, cache: dict[str, Any]):
    if candidate.family in TEXT_ARMS:
        x, xt = cache["matrix"][candidate.family]
        return {"fit": x, "test": xt, "content_fit": x, "content_test": xt}
    if candidate.family == "Content and Mask":
        x, xt = cache["matrix"]["Field Values Only"]
        beta = candidate.config["mask_weight"]
        return {"fit": hstack((x, csr_matrix(cache["mask_train"] * beta)), format="csr"),
                "test": hstack((xt, csr_matrix(cache["mask_test"] * beta)), format="csr"),
                "content_fit": x, "content_test": xt}
    return combined_matrix(cache, candidate)


def score(candidate: Candidate, cache: dict[str, Any], y_fit: np.ndarray) -> np.ndarray:
    matrices = matrices_for(candidate, cache)
    model = fit_lr(matrices["fit"], y_fit, C=candidate.config["C"], seed=SEED)
    return p_right(model, matrices["test"], float(y_fit.mean()))


def select_candidates(folds: list[tuple[list[Source], list[Source]]], cand: list[Candidate]) -> dict[str, Any]:
    y_by_candidate: dict[str, list[np.ndarray]] = defaultdict(list)
    p_by_candidate: dict[str, list[np.ndarray]] = defaultdict(list)
    for fit, held in folds:
        cache = split_features(fit, held)
        cache["test_texts"] = held
        y_fit = labels_to_binary([s.pair.label for s in fit])
        y_held = labels_to_binary([s.pair.label for s in held])
        for candidate in cand:
            y_by_candidate[candidate.name].append(y_held)
            p_by_candidate[candidate.name].append(score(candidate, cache, y_fit))
    table = []
    for candidate in cand:
        y = np.concatenate(y_by_candidate[candidate.name])
        p = np.concatenate(p_by_candidate[candidate.name])
        table.append({"family": candidate.family, "candidate": candidate.name,
                      **classification_metrics(y, p)})
    chosen = {}
    for family in FAMILY_ORDER:
        rows = [row for row in table if row["family"] == family]
        chosen[family] = max(rows, key=lambda row: (round(row["macro_f1"], 12), -row["brier"]))["candidate"]
    return {"chosen": chosen, "table": table}


def _candidate_lookup(cand: list[Candidate]) -> dict[str, Candidate]:
    return {c.name: c for c in cand}


def _mask_predictions(x_train, x_test, masks_train, n_fields: int) -> np.ndarray:
    predictions = np.zeros((x_test.shape[0], n_fields))
    for j in range(n_fields):
        target = masks_train[:, j].astype(int)
        if len(np.unique(target)) < 2:
            predictions[:, j] = float(target.mean())
        else:
            model = LogisticRegression(C=1.0, max_iter=1000, random_state=SEED,
                                       solver="liblinear", class_weight="balanced")
            model.fit(x_train, target)
            predictions[:, j] = model.predict_proba(x_test)[:, 1]
    return predictions


def nested_train(sources: list[Source], output_dir: Path) -> dict[str, Any]:
    cand = candidates()
    lookup = _candidate_lookup(cand)
    fixed_names = {
        "Original": "Original|C=1",
        "Few-Shot": "Few-Shot|C=1",
        "Fixed Template Soft": "Fixed Template Soft|C=1",
        "Evidence Only": "Evidence Only|C=1",
        "Field Values Only": "Field Values Only|C=1",
        "Content and Mask": "Content and Mask|C=1|mask=1",
        "Combined Method": "Combined Method|C=1|lambda=1|q=0.9|mask=0",
    }
    prob_records: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    fold_auc: dict[str, list[float]] = defaultdict(list)
    fold_prediction_records: list[dict[str, Any]] = []
    y_by_id: dict[str, int] = {}
    author_by_id: dict[str, str] = {}
    selection_records = []
    mask_prob: dict[str, dict[str, list[list[float]]]] = defaultdict(lambda: defaultdict(list))
    combined_diagnostics = []
    pairs = [s.pair for s in sources]
    for fold_idx, (fit_pairs, held_pairs) in enumerate(leave_pair_of_authors_out_folds(pairs)):
        fit_ids = {p.row_id for p in fit_pairs}
        held_ids = {p.row_id for p in held_pairs}
        fit = [s for s in sources if s.pair.row_id in fit_ids]
        held = [s for s in sources if s.pair.row_id in held_ids]
        inner = leave_pair_of_authors_out_folds(fit_pairs)
        selected = select_candidates([
            ([next(s for s in fit if s.pair.row_id == p.row_id) for p in f],
             [next(s for s in fit if s.pair.row_id == p.row_id) for p in h])
            for f, h in inner
        ], cand)
        cache = split_features(fit, held)
        cache["test_texts"] = held
        y_fit = labels_to_binary([s.pair.label for s in fit])
        for candidate in cand:
            if candidate.name in fixed_names.values():
                pred = score(candidate, cache, y_fit)
                arm = candidate.family
                y_held = labels_to_binary([s.pair.label for s in held])
                if len(np.unique(y_held)) == 2:
                    fold_auc[arm].append(float(roc_auc_score(y_held, pred)))
                for source, probability in zip(held, pred, strict=True):
                    prob_records[arm][source.pair.row_id].append(float(probability))
                    y_by_id[source.pair.row_id] = int(source.pair.label == "Right-wing")
                    author_by_id[source.pair.row_id] = source.pair.author
                    fold_prediction_records.append({"fold": fold_idx, "method": arm,
                                                    "row_id": source.pair.row_id,
                                                    "y": int(source.pair.label == "Right-wing"),
                                                    "p_right": float(probability)})
        chosen_this_fold = {}
        for family, candidate_name in selected["chosen"].items():
            candidate = lookup[candidate_name]
            matrices = matrices_for(candidate, cache)
            pred = score(candidate, cache, y_fit)
            key = "nested|" + family
            if len(np.unique(y_held)) == 2:
                fold_auc[key].append(float(roc_auc_score(y_held, pred)))
            for source, probability in zip(held, pred, strict=True):
                prob_records[key][source.pair.row_id].append(float(probability))
                y_by_id[source.pair.row_id] = int(source.pair.label == "Right-wing")
                author_by_id[source.pair.row_id] = source.pair.author
                fold_prediction_records.append({"fold": fold_idx, "method": key,
                                                "row_id": source.pair.row_id,
                                                "y": int(source.pair.label == "Right-wing"),
                                                "p_right": float(probability)})
            mask_pred = _mask_predictions(matrices["content_fit"], matrices["content_test"],
                                          cache["mask_train"], len(FIELDS))
            for source, prediction in zip(held, mask_pred, strict=True):
                mask_prob[family][source.pair.row_id].append(prediction.tolist())
            chosen_this_fold[family] = candidate_name
            if family == "Combined Method":
                combined_diagnostics.append({"fold": fold_idx, **combined_matrix(cache, candidate)["diagnostic"]})
        selection_records.append({"fold": fold_idx, "fit_sources": len(fit), "held_sources": len(held),
                                  "inner_folds": len(inner), "chosen": chosen_this_fold})

    methods = {}
    for name, rows in prob_records.items():
        ids = sorted(rows)
        y = np.asarray([y_by_id[rid] for rid in ids], dtype=int)
        p = np.asarray([np.mean(rows[rid]) for rid in ids])
        methods[name] = classification_metrics(y, p)
        methods[name]["fixed_sources"] = len(ids)
        methods[name]["mean_fold_auc"] = (float(np.mean(fold_auc[name]))
                                           if fold_auc.get(name) else None)
        methods[name]["fold_auc_count"] = len(fold_auc.get(name, []))

    mask_recovery = {}
    for family, rows in mask_prob.items():
        ids = sorted(rows)
        actual = np.stack([next(s.mask for s in sources if s.pair.row_id == rid) for rid in ids])
        predicted = np.stack([np.mean(rows[rid], axis=0) for rid in ids])
        field_auc = {}
        for j, field in enumerate(FIELDS):
            field_auc[field] = (float(roc_auc_score(actual[:, j], predicted[:, j]))
                                if len(np.unique(actual[:, j])) == 2 else None)
        valid = [value for value in field_auc.values() if value is not None]
        mask_recovery[family] = {"macro_field_auc": float(np.mean(valid)) if valid else None,
                                 "fields_with_auc": len(valid), "field_auc": field_auc,
                                 "interpretation": "OOF field-presence recovery from the content channel; not causal evidence"}

    author_probe = author_recovery(sources)
    output_dir.mkdir(parents=True, exist_ok=True)
    private_predictions = []
    for method, rows in prob_records.items():
        for rid, probs in rows.items():
            private_predictions.append({"method": method, "row_id": rid, "author": author_by_id[rid],
                                        "y": y_by_id[rid], "p_right": float(np.mean(probs))})
    private_path = output_dir / "nested_predictions.jsonl"
    with private_path.open("x", encoding="utf-8") as handle:
        for record in private_predictions:
            handle.write(json.dumps(record) + "\n")
    fold_path = output_dir / "nested_fold_predictions.jsonl"
    with fold_path.open("x", encoding="utf-8") as handle:
        for record in fold_prediction_records:
            handle.write(json.dumps(record) + "\n")
    result = {
        "experiment_id": "EXP-ALG-COMBINED-001",
        "scope": "96 existing Train sources; 24 shared LPAO outer folds; inner Train-only LPAO selection",
        "selection": {"metric": "pooled macro-F1", "tie_break": "lower Brier", "seed": SEED,
                      "classifier_C": "fixed at 1.0 to match Model 1; not tuned",
                      "combined_strength": [0.0, 0.5, 1.0],
                      "noise_quantiles": [0.75, 0.90], "mask_weights": [0.0, 0.5, 1.0]},
        "classification": methods,
        "author_recovery": author_probe,
        "mask_recovery": mask_recovery,
        "combined_outer_diagnostics": {
            "folds": len(combined_diagnostics),
            "mean_selected_noise_features": float(np.mean([d["candidate_features"] for d in combined_diagnostics])) if combined_diagnostics else 0.0,
            "mean_downweighted_features": float(np.mean([d["downweighted_features"] for d in combined_diagnostics])) if combined_diagnostics else 0.0,
            "mean_source_protection_rate": float(np.mean([d["protection_rate"] for d in combined_diagnostics])) if combined_diagnostics else None,
        },
        "field_presence_prevalence": {field: float(np.mean([s.mask[j] for s in sources]))
                                       for j, field in enumerate(FIELDS)},
        "fold_selections": selection_records,
        "private_predictions_path": "local/algorithm_selection/nested_predictions.jsonl (local-only, ignored)",
        "private_fold_predictions_path": "local/algorithm_selection/nested_fold_predictions.jsonl (local-only, ignored)",
        "auc_estimands": {"roc_auc": "AUC of per-source probability averaged over overlapping outer folds",
                          "mean_fold_auc": "Unweighted mean AUC across outer folds; matches Model 1 reporting"},
        "limitations": [
            "Lexical evidence detection is conservative and incomplete; it is not entailment or human validation.",
            "The explicit mask channel may carry narrative, author and extractor information; no causal interpretation is claimed.",
            "Author recovery is a closed-set diagnostic with overlapping authors; it is not unseen-author generalization.",
            "Train labels are provisional and the 96-source cohort is small.",
            "No Development or Test scores were used for selection or reported.",
        ],
    }
    return result


def author_recovery(sources: list[Source]) -> dict[str, Any]:
    """Closed-set author probe on deterministic stratified folds within Train."""
    labels = labels_to_binary([s.pair.label for s in sources])
    authors = np.asarray([s.pair.author for s in sources])
    splitter = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)
    views = {arm: [_arm_text(s, arm) for s in sources] for arm in TEXT_ARMS}
    views["Combined content"] = [s.pair.original for s in sources]
    observations: dict[str, list[tuple[np.ndarray, np.ndarray]]] = defaultdict(list)
    predictions = []
    combined_cfg = {"C": 1.0, "strength": 0.5, "noise_quantile": 0.90, "mask_weight": 0.0}
    combined_candidate = Candidate("Combined Method", "author_probe", combined_cfg)
    for fold, (tr, te) in enumerate(splitter.split(np.zeros(len(sources)), labels)):
        for arm in TEXT_ARMS:
            x, xt = _vectorize([views[arm][i] for i in tr], [views[arm][i] for i in te])
            pred = _author_classifier(x, xt, authors[tr], authors[te])
            observations[arm].append(pred)
        fit, held = [sources[i] for i in tr], [sources[i] for i in te]
        cache = split_features(fit, held)
        cache["test_texts"] = held
        matrices = matrices_for(combined_candidate, cache)
        pred = _author_classifier(matrices["content_fit"], matrices["content_test"],
                                  authors[tr], authors[te])
        observations["Combined content"].append(pred)
        pred = _author_classifier(csr_matrix(cache["mask_train"]), csr_matrix(cache["mask_test"]),
                                  authors[tr], authors[te])
        observations["Mask only"].append(pred)
        for idx, source in zip(te, held, strict=True):
            predictions.append({"fold": fold, "row_id": source.pair.row_id,
                                "author": source.pair.author})
    report = {}
    for arm, folds in observations.items():
        y_true = np.concatenate([a for a, _ in folds])
        y_pred = np.concatenate([p for _, p in folds])
        report[arm] = {"accuracy": float(accuracy_score(y_true, y_pred)),
                       "macro_f1": float(f1_score(y_true, y_pred, average="macro", zero_division=0)),
                       "n": int(len(y_true)), "protocol": "5-fold stratified within Train; author classes shared"}
    return report


def _author_classifier(x_train, x_test, y_train, y_test):
    # lbfgs supports the multi-author closed-set diagnostic.
    model = LogisticRegression(C=1.0, max_iter=1000, random_state=SEED,
                               solver="lbfgs", class_weight="balanced")
    model.fit(x_train, y_train)
    return y_test, model.predict(x_test)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train-only", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--local", type=Path, required=True)
    args = parser.parse_args()
    sources = load_sources(args.train_only, args.manifest)
    result = nested_train(sources, args.local)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    # Fold details are available in the private predictions file, not printed.
    print(json.dumps({"experiment_id": result["experiment_id"],
                      "classification": result["classification"],
                      "author_recovery": result["author_recovery"],
                      "combined_outer_diagnostics": result["combined_outer_diagnostics"]}, indent=2))


if __name__ == "__main__":
    main()
