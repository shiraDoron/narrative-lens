"""Measure narrative performance and held-author mask reconstruction."""
import argparse
from collections import defaultdict
import json
from pathlib import Path

import numpy as np
from scipy.sparse import csr_matrix, hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, average_precision_score, roc_auc_score
from sklearn.svm import SVC

from common import ROOT, inputs
BASE = ROOT / "local/template_structure/predictions.json"
PUBLIC = ROOT / "results/structural_shortcut"
from neutralization.data.loader import leave_pair_of_authors_out_folds
from neutralization.evaluation.matched_metrics import summarize
from neutralization.evaluation.protocol import OuterRecord
from neutralization.models.linear import fit_lr, p_right
from neutralization.semantic_decomposition.semantic_mask import load_representations
from neutralization.structural_shortcut import content_views, dropout_values, suppress, suppression_basis
from neutralization.template_structure import FIELDS

REUSED = {"nested|original": "original", "nested|few_shot": "few_shot", "template_soft": "soft",
          "template_ultra": "ultra", "values_flat": "values_flat", "evidence_only": "evidence_only"}
SEED = 7
DROPOUT_RATE = .25
DROPOUT_COPIES = 4


def lexical(docs, fit, held, augmented=()):
    vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=2)
    tr = [docs[i] for i in fit] + list(augmented)
    try:
        x = vec.fit_transform(tr)
    except ValueError as e:
        if "empty vocabulary" not in str(e).lower() and "no terms remain" not in str(e).lower():
            raise
        return csr_matrix((len(tr), 1)), csr_matrix((len(held), 1))
    return x, vec.transform([docs[i] for i in held])


def classifier(x, xt, y):
    return LogisticRegression(C=1, max_iter=1000, random_state=SEED).fit(x, y).predict_proba(xt)[:, 1]


def mask_probe(x, xt, train_m, held_m):
    panels = {}
    for j, f in enumerate(FIELDS):
        y, actual = train_m[:, j], held_m[:, j]
        prior = float(y.mean())
        if len(set(y)) > 1:
            linear_score = classifier(x, xt, y)
            rbf_score = SVC(C=1, gamma="scale").fit(x, y).decision_function(xt)
        else:
            linear_score = np.full(len(actual), prior)
            rbf_score = np.full(len(actual), prior - .5)
        panels[f] = {"n": len(actual), "prevalence_accuracy": accuracy_score(actual, np.full(len(actual), prior >= .5)),
                     "linear_accuracy": accuracy_score(actual, linear_score >= .5),
                     "linear_auc": roc_auc_score(actual, linear_score) if len(set(actual)) > 1 else None,
                     "rbf_auc": roc_auc_score(actual, rbf_score) if len(set(actual)) > 1 else None,
                     "linear_ap": average_precision_score(actual, linear_score) if actual.any() else None}
    return panels


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--derived", type=Path, required=True)
    cli.add_argument("--templates", type=Path, required=True)
    args = cli.parse_args()
    train, _, rows = inputs(args.derived, args.templates)
    reps = load_representations(args.derived / "representations.jsonl")
    values = [rows[p.row_id]["fields"] for p in train]
    views = [content_views(p.original, f, reps.get(p.original, {})) for p, f in zip(train, values)]
    docs = {k: [d[k] for d in views] for k in views[0]}
    docs.update({"original": [p.original for p in train], "few_shot": [p.few_shot for p in train],
                 **{a.lower(): [rows[p.row_id]["templates"][a] for p in train] for a in ("Soft", "Ultra")}})
    masks = np.array([[bool(f[k]) for k in FIELDS] for f in values], dtype=int)
    y = np.array([int(p.label == "Right-wing") for p in train])
    ids = {p.row_id: i for i, p in enumerate(train)}
    records = [OuterRecord(**r) for r in json.loads(BASE.read_text(encoding="utf-8")) if r["method"] in REUSED]
    probes = defaultdict(list)
    for k, (fit, held) in enumerate(leave_pair_of_authors_out_folds(train)):
        tr, va = [np.array([ids[p.row_id] for p in part]) for part in (fit, held)]
        matrices = {name: lexical(text, tr, va) for name, text in docs.items()}
        x, xt = matrices["values_flat"]
        basis = suppression_basis(x, masks[tr])
        for strength in (.5, 1.):
            matrices[f"mask_suppression_{strength}"] = (suppress(x, basis, strength), suppress(xt, basis, strength))
        matrices["two_channels"] = (hstack((x, masks[tr]), format="csr"),
                                     hstack((xt, masks[va]), format="csr"))
        rng = np.random.default_rng(SEED + k)
        aug = [dropout_values(values[i], rng, DROPOUT_RATE) for _ in range(DROPOUT_COPIES) for i in tr]
        matrices["field_dropout"] = lexical(docs["values_flat"], tr, va, aug)
        for name, (fit_x, held_x) in matrices.items():
            # Fit probes on clean fit texts only, including in the dropout vocabulary.
            probes[name].append(mask_probe(fit_x[:len(tr)], held_x, masks[tr], masks[va]))
            if name in REUSED.values():
                continue
            fit_y = np.tile(y[tr], 1 + DROPOUT_COPIES) if name == "field_dropout" else y[tr]
            pred = p_right(fit_lr(fit_x, fit_y, C=1, seed=SEED), held_x, fit_y.mean())
            records.extend(OuterRecord(k, name, p.row_id, p.author, int(y[i]), float(prob))
                           for p, i, prob in zip(held, va, pred))
    result = summarize(records)
    for panel in result.values():
        panel.pop("per_author")
    readout = {}
    for name, folds in probes.items():
        per_field = {}
        for field in FIELDS:
            per_field[field] = {}
            for metric in ("linear_auc", "rbf_auc", "linear_accuracy", "prevalence_accuracy", "linear_ap"):
                observed = [fold[field][metric] for fold in folds if fold[field][metric] is not None]
                per_field[field][metric] = float(np.mean(observed)) if observed else None
            per_field[field]["auc_folds"] = sum(fold[field]["linear_auc"] is not None for fold in folds)
        readout[name] = {"per_field": per_field, "mean": {
            metric: float(np.mean([r[metric] for r in per_field.values() if r[metric] is not None]))
            for metric in ("linear_auc", "rbf_auc", "linear_accuracy", "prevalence_accuracy", "linear_ap")}}
    PUBLIC.mkdir(parents=True, exist_ok=True)
    (PUBLIC / "neutralization.json").write_text(json.dumps({"classification": result, "mask_recovery": readout,
                           "deterministic_recovery": {"two_channels": 1.0, "fixed_null": 1.0}},
                                                           indent=2, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
