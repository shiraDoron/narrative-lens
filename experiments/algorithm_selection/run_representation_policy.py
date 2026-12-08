"""Nested Train-only policies over Original, Few-Shot and Fixed Template Soft.

All gate targets come from inner author-disjoint OOF predictions. Row-level
predictions and manifests are written only below ignored ``local/``.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

import numpy as np
import scipy
import sklearn
from scipy.stats import spearmanr
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import Ridge
from sklearn.metrics import (balanced_accuracy_score, f1_score, log_loss,
                             roc_auc_score)
from sklearn.preprocessing import StandardScaler

from experiments.algorithm_selection.run_contextual import _source_folds, load_verified_sources
from experiments.algorithm_selection.run_nested import Source, digest
from neutralization.models.linear import fit_lr, p_right

ROOT = Path(__file__).resolve().parents[2]
ARMS = ("Original", "Few-Shot", "Fixed Template Soft")
SEED = 20261208
RIDGE_ALPHA = 10.0
ABSTENTION_MARGINS = (0.025, 0.05, 0.075, 0.10)
ABSTAIN_MARGIN = ABSTENTION_MARGINS[-1]
FEATURES = ("p_original", "p_few_shot", "p_soft", "margin_original",
            "margin_few_shot", "margin_soft", "disagree_original_few_shot",
            "disagree_original_soft", "disagree_few_shot_soft")


class Representations:
    def __init__(self, sources: list[Source]) -> None:
        self.by_id = {s.pair.row_id: s for s in sources}

    @lru_cache(maxsize=256)
    def score(self, fit_ids: tuple[str, ...], held_ids: tuple[str, ...]) -> tuple[np.ndarray, np.ndarray]:
        fit = [self.by_id[i] for i in fit_ids]
        held = [self.by_id[i] for i in held_ids]
        y = np.asarray([int(s.pair.label == "Right-wing") for s in fit])
        prior = float(y.mean())
        original_vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=2)
        x = original_vec.fit_transform([s.pair.original for s in fit])
        xt_original = original_vec.transform([s.pair.original for s in held])
        xt_few = original_vec.transform([s.pair.few_shot for s in held])
        soft_vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=2)
        x_soft = soft_vec.fit_transform([s.soft for s in fit])
        xt_soft = soft_vec.transform([s.soft for s in held])
        model = fit_lr(x, y, seed=7)
        model_soft = fit_lr(x_soft, y, seed=7)
        if model is None or model_soft is None:
            raise ValueError("Every author-held fit must contain both classes")
        probabilities = np.column_stack((
            p_right(model, xt_original, prior),
            p_right(model, xt_few, prior),
            p_right(model_soft, xt_soft, prior),
        ))
        labels = np.asarray([int(s.pair.label == "Right-wing") for s in held])
        return probabilities, labels


def _features(p: np.ndarray) -> np.ndarray:
    return np.column_stack((p, np.abs(p - 0.5), np.abs(p[:, [0]] - p[:, [1]]),
                            np.abs(p[:, [0]] - p[:, [2]]), np.abs(p[:, [1]] - p[:, [2]])))


def _metrics(y: np.ndarray, p: np.ndarray, *, fold_auc: list[float]) -> dict:
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return {
        "n": int(len(y)),
        "macro_f1": float(f1_score(y, p >= 0.5, average="macro", zero_division=0)),
        "balanced_accuracy": (float(balanced_accuracy_score(y, p >= 0.5))
                              if len(np.unique(y)) == 2 else None),
        "pooled_source_auc": float(roc_auc_score(y, p)) if len(np.unique(y)) == 2 else None,
        "mean_fold_auc": float(np.mean(fold_auc)) if fold_auc else None, "fold_auc_n": len(fold_auc),
        "brier": float(np.mean((p-y)**2)),
        "log_loss": float(log_loss(y, p, labels=[0, 1])),
        "ece_5_bins": _ece(y, p),
    }


def _ece(y: np.ndarray, p: np.ndarray) -> float:
    edges = np.linspace(0, 1, 6)
    value = 0.0
    for i in range(5):
        mask = ((p >= edges[i]) & (p < edges[i+1]) if i < 4
                else (p >= edges[i]) & (p <= edges[i+1]))
        if mask.any():
            value += float(mask.mean() * abs(y[mask].mean() - p[mask].mean()))
    return value


def _inner_oof(evaluator: Representations, fit_sources: list[Source]) -> tuple[np.ndarray, np.ndarray]:
    by_id: dict[str, list[np.ndarray]] = defaultdict(list)
    labels = {}
    for fit, held in _source_folds(fit_sources):
        probs, y = evaluator.score(tuple(sorted(s.pair.row_id for s in fit)),
                                   tuple(sorted(s.pair.row_id for s in held)))
        for source, row, label in zip(sorted(held, key=lambda s: s.pair.row_id), probs, y, strict=True):
            by_id[source.pair.row_id].append(row)
            labels[source.pair.row_id] = int(label)
    ids = sorted(by_id)
    return np.vstack([np.mean(by_id[i], axis=0) for i in ids]), np.asarray([labels[i] for i in ids])


def run(run_id: str) -> dict:
    if not run_id.replace("_", "").replace("-", "").isalnum():
        raise ValueError("run id may contain letters, digits, underscore and hyphen")
    train = ROOT / "local/recovered/20261208/converted/train_only.csv"
    manifest = ROOT / "local/recovered/20261208/converted/train_only.manifest.json"
    out_dir = ROOT / "local/recovered/20261208/converted"
    out = out_dir / f"representation_policy_{run_id}.json"
    private = out_dir / f"representation_policy_{run_id}_oof_private.jsonl"
    manifest_out = out_dir / f"representation_policy_{run_id}.manifest.json"
    if any(p.exists() for p in (out, private, manifest_out)):
        raise FileExistsError("Output already exists; use a fresh run ID")
    sources = load_verified_sources(train, manifest)
    evaluator = Representations(sources)
    names = (*ARMS, "Fixed equal blend", "Adaptive inner-OOF gate", "Random rate-matched")
    probs: dict[str, dict[str, list[float]]] = {name: defaultdict(list) for name in names}
    fold_auc: dict[str, list[float]] = defaultdict(list)
    action_counts = Counter()
    gain_pred, gain_actual = [], []
    authors = {s.pair.row_id: s.pair.author for s in sources}
    labels_all = {s.pair.row_id: int(s.pair.label == "Right-wing") for s in sources}
    fold_rows = []

    for fold_i, (fit, held) in enumerate(_source_folds(sources)):
        inner_p, inner_y = _inner_oof(evaluator, fit)
        x_inner = _features(inner_p)
        x_held, y = evaluator.score(tuple(sorted(s.pair.row_id for s in fit)),
                                    tuple(sorted(s.pair.row_id for s in held)))
        held_order = sorted(held, key=lambda s: s.pair.row_id)
        scaler = StandardScaler().fit(x_inner)
        models = []
        for arm_i in range(3):
            losses = (inner_p[:, arm_i] - inner_y) ** 2
            models.append(Ridge(alpha=RIDGE_ALPHA).fit(scaler.transform(x_inner), losses))
        predicted_losses = np.column_stack([m.predict(scaler.transform(_features(x_held))) for m in models])
        chosen = np.argmin(predicted_losses, axis=1)
        adaptive = x_held[np.arange(len(held)), chosen]
        # Fixed equal blend is specified before evaluation, with no dev/test tuning.
        blend = x_held.mean(axis=1)
        # Random control matches adaptive arm counts exactly within each outer fold.
        rng = np.random.default_rng(SEED + fold_i)
        random_actions = np.concatenate([np.full((chosen == a).sum(), a, dtype=int) for a in range(3)])
        rng.shuffle(random_actions)
        random_p = x_held[np.arange(len(held)), random_actions]
        arms = {name: x_held[:, i] for i, name in enumerate(ARMS)}
        arms["Fixed equal blend"] = blend
        arms["Adaptive inner-OOF gate"] = adaptive
        arms["Random rate-matched"] = random_p
        action_counts.update(ARMS[i] for i in chosen)
        gain_pred.extend((predicted_losses[:, 0] - np.min(predicted_losses, axis=1)).tolist())
        gain_actual.extend(((x_held[:, 0]-y)**2 - (adaptive-y)**2).tolist())
        for name, values in arms.items():
            if len(np.unique(y)) == 2:
                fold_auc[name].append(float(roc_auc_score(y, values)))
            for source, value in zip(held_order, values, strict=True):
                probs[name][source.pair.row_id].append(float(value))
        fold_rows.append({"fold": fold_i, "fit_sources": len(fit), "held_sources": len(held),
                          "inner_oof_sources": len(inner_y),
                          "adaptive_arm_counts": {ARMS[i]: int((chosen == i).sum()) for i in range(3)},
                          "abstain_count_by_margin": {
                              str(margin): int((np.abs(x_held[:, 0] - .5) < margin).sum())
                              for margin in ABSTENTION_MARGINS}})
        print(f"Completed outer fold {fold_i+1}/{len(_source_folds(sources))}", flush=True)

    ids = sorted(probs["Original"])
    y = np.asarray([labels_all[i] for i in ids])
    aggregate = {}
    per_author = {}
    source_probabilities = {}
    for name in names:
        values = []
        for rid in ids:
            samples = np.asarray(probs[name][rid], dtype=float)
            samples = samples[np.isfinite(samples)]
            values.append(float(np.mean(samples)) if len(samples) else float("nan"))
        p = np.asarray(values)
        source_probabilities[name] = p
        aggregate[name] = _metrics(y, p, fold_auc=fold_auc[name])
        per_author[name] = {}
        for author in sorted(set(authors.values())):
            mask = np.asarray([authors[rid] == author for rid in ids])
            per_author[name][f"author_group_{len(per_author[name])+1:02d}"] = {
                "n": int(mask.sum()), "mixed_label": bool(len(np.unique(y[mask])) == 2),
                "macro_f1": (float(f1_score(y[mask], p[mask] >= .5,
                    average="macro", zero_division=0)) if len(np.unique(y[mask])) == 2 else None),
                "balanced_accuracy": (float(balanced_accuracy_score(y[mask], p[mask] >= .5))
                                      if len(np.unique(y[mask])) == 2 else None),
                "classification_error": float(np.mean((p[mask] >= .5) != y[mask])),
            }
    abstention_curve = {}
    for margin in ABSTENTION_MARGINS:
        p = source_probabilities["Original"]
        covered = np.abs(p - .5) >= margin
        abstention_curve[str(margin)] = {
            "coverage": float(covered.mean()), "abstained": int((~covered).sum()),
            "selective_metrics": _metrics(y[covered], p[covered], fold_auc=[]),
        }
    # Inner-OOF predictions estimate how often actions beat Original; row-level results remain local.
    private_rows = [{"source_id": rid, "author_group": authors[rid], "label": labels_all[rid],
                     **{name: float(np.nanmean(probs[name][rid])) for name in names}}
                    for rid in ids]
    out_dir.mkdir(parents=True, exist_ok=True)
    private.write_text("".join(json.dumps(row, allow_nan=False)+"\n" for row in private_rows), encoding="utf-8")
    result = {
        "experiment_id": "EXP-REPRESENTATION-POLICY-LPAO-001",
        "scope": "Frozen Train only; 24 overlapping held-author-pair folds; no Development or Test",
        "train_sha256": digest(train), "outer_folds": len(fold_rows), "seed": SEED,
        "policy": {"gate": "three ridge loss regressors trained only on inner author-disjoint OOF predictions",
                   "ridge_alpha": RIDGE_ALPHA, "gate_features": list(FEATURES),
                   "blend": "predeclared equal probability average of three arms",
                   "random_control": "same per-fold arm counts as adaptive gate, shuffled across held rows",
                   "abstention": f"Original only; report fixed margin thresholds {ABSTENTION_MARGINS}"},
        "metrics": aggregate, "abstention_curve_original": abstention_curve,
        "adaptive_action_counts": dict(action_counts),
        "predicted_vs_actual_improvement_spearman": float(spearmanr(gain_pred, gain_actual).statistic),
        "per_author_anonymized": per_author,
        "fold_diagnostics": fold_rows,
        "software": {"python": platform.python_version(), "numpy": np.__version__,
                     "scipy": scipy.__version__, "scikit_learn": sklearn.__version__},
        "private_oof_path": str(private.relative_to(ROOT)),
        "private_oof_sha256": hashlib.sha256(private.read_bytes()).hexdigest(),
        "limitations": ["Only nine author groups and one mixed-label author; 24 folds overlap.",
                        "Adaptive loss gate has fewer than 100 meta-training sources per outer fold and is exploratory.",
                        "The gate uses classifier probabilities only; it cannot separate topic, stance or narrative damage.",
                        "Abstention threshold is a prespecified demonstration point, not a tuned optimum.",
                        "Calibration and classification metrics are descriptive on the same overlapping Train OOF cohort.",
                        "No causal interpretation; no narrative preservation result."],
    }
    out.write_text(json.dumps(result, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    manifest_data = {"experiment_id": result["experiment_id"], "run_id": run_id,
                     "train_sha256": digest(train),
                     "code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                     "configuration": result["policy"], "aggregate_sha256": digest(out),
                     "private_oof_sha256": digest(private), "scope": result["scope"]}
    manifest_out.write_text(json.dumps(manifest_data, indent=2)+"\n", encoding="utf-8")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", default="run_001")
    args = parser.parse_args()
    result = run(args.run_id)
    print(json.dumps({"experiment_id": result["experiment_id"], "metrics": result["metrics"]}, indent=2))


if __name__ == "__main__":
    main()
