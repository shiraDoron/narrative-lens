"""Evaluate comparable historical baselines on verified Train when reviewed evidence is unavailable."""

from __future__ import annotations

import argparse
import json
import platform
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

import numpy as np
import scipy
import sklearn
from scipy.sparse import csr_matrix
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import accuracy_score, f1_score, roc_auc_score
from sklearn.model_selection import StratifiedKFold

from artifacts.experiments.independent_evaluation.feature_noise_neutralization import (
    feature_noise_neutralization as v1,
    feature_noise_v2 as v2,
)
from experiments.algorithm_selection.run_contextual import SEED, STRENGTHS, _rows, _source_folds, load_verified_sources
from experiments.algorithm_selection.run_nested import Source, _author_classifier, _mask_predictions, _text_set, digest
from neutralization.evaluation.metrics import classification_metrics, fixed_broken
from neutralization.models.linear import fit_lr, p_right
from neutralization.noise_detection.feature_noise_v3 import build_state, noise_score, predict_proba, protected_features

BASE_FAMILIES = ("Original", "Few-Shot", "Fixed Template Soft", "V1", "V2", "V3")


def _family(candidate: str) -> str:
    return candidate.split(":", 1)[0]


class BaselineEvaluator:
    """Cache states by fit IDs; caches are process-local and never published."""

    def __init__(self, sources: list[Source]) -> None:
        self.by_id = {source.pair.row_id: source for source in sources}
        if len(self.by_id) != len(sources):
            raise ValueError("Duplicate source IDs")

    @lru_cache(maxsize=160)
    def fit(self, fit_ids: tuple[str, ...]) -> tuple:
        """Fit each historical algorithm and the Soft vectorizer on fit rows alone."""
        fit = [self.by_id[rid] for rid in fit_ids]
        text_set = _text_set(fit)
        state = build_state(text_set, seed=SEED)
        soft_vectorizer = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=2)
        soft_x = soft_vectorizer.fit_transform([source.soft for source in fit])
        return (state, v1.fit_state(_rows(fit), seed=SEED), v2.fit_state(_rows(fit), seed=SEED),
                soft_vectorizer, soft_x)

    def score(self, fit: list[Source], held: list[Source], *, shared_author_probe: bool = False,
              matrices: dict[str, tuple[np.ndarray | csr_matrix, np.ndarray | csr_matrix]] | None = None,
              probe_names: set[str] | None = None) -> dict[str, np.ndarray]:
        """Predict all candidates; no held labels are used for fitting or feature construction."""
        if not shared_author_probe and {s.pair.author for s in fit} & {s.pair.author for s in held}:
            raise ValueError("Classification folds must be author-disjoint")
        fit_ids = tuple(sorted(s.pair.row_id for s in fit))
        state, old1, old2, soft_vectorizer, soft_x = self.fit(fit_ids)
        test = _text_set(held)
        original_held = state.vectorizer.transform(test.original).toarray()
        few_held = state.vectorizer.transform(test.rewrite).toarray()
        soft_held = soft_vectorizer.transform([source.soft for source in held])
        result = {
            "Original": predict_proba(state, {"method": "original"}, test),
            "Few-Shot": predict_proba(state, {"method": "few_shot"}, test),
            "Fixed Template Soft": p_right(fit_lr(soft_x, state.y, seed=SEED), soft_held, state.prior),
        }
        for strength in STRENGTHS:
            result[f"V1:{strength}"] = v1.predict("shrink", old1, _rows(held), param=strength)
            result[f"V2:{strength}"] = v2.predict(old2, _rows(held),
                                                 {"method": "soft_weight", "param": strength})
            result[f"V3:{strength}"] = predict_proba(state, {"method": "soft_weight", "param": strength}, test)
            effective = np.where(protected_features(state), 0.0, noise_score(state))
            eligible = np.flatnonzero(~protected_features(state))
            random_noise = np.zeros_like(effective)
            random_noise[eligible] = np.random.default_rng(SEED).permutation(effective[eligible])
            scale = 1.0 - strength * random_noise
            random_fit, random_held = state.X * scale, original_held * scale
            result[f"Random V3:{strength}"] = p_right(fit_lr(random_fit, state.y, seed=SEED),
                                                      random_held, state.prior)
        if matrices is not None and probe_names is not None:
            fixed = {"Original": (state.X, original_held), "Few-Shot": (state.X, few_held),
                     "Fixed Template Soft": (soft_x, soft_held)}
            for name in probe_names:
                if name in fixed:
                    matrices[name] = fixed[name]
                elif name.startswith(("V2:", "V3:", "Random V3:")):
                    family, value = name.rsplit(":", 1)
                    strength = float(value)
                    if family == "V2":
                        scale = np.clip(1 - strength * v2.final_score(old2), 0, 1)
                    else:
                        effective = np.where(protected_features(state), 0.0, noise_score(state))
                        if family == "Random V3":
                            eligible = np.flatnonzero(~protected_features(state))
                            random_noise = np.zeros_like(effective)
                            random_noise[eligible] = np.random.default_rng(SEED).permutation(effective[eligible])
                            effective = random_noise
                        scale = 1 - strength * effective
                    matrices[name] = (state.X * scale, original_held * scale)
                elif name.startswith("V1:"):
                    # V1 scales the fitted coefficients, not the input representation.
                    matrices[name] = (state.X, original_held)
        return result

    def choose(self, folds: list[tuple[list[Source], list[Source]]]) -> dict[str, str]:
        labels: list[int] = []
        predictions: dict[str, list[float]] = defaultdict(list)
        for fit, held in folds:
            labels.extend(int(source.pair.label == "Right-wing") for source in held)
            for candidate, p in self.score(fit, held).items():
                if not candidate.startswith("Random V3:"):
                    predictions[candidate].extend(p)
        if not labels:
            raise ValueError("No valid inner folds")
        ranking = {}
        for candidate, p in predictions.items():
            metrics = classification_metrics(np.asarray(labels), np.asarray(p))
            strength = float(candidate.rsplit(":", 1)[1]) if ":" in candidate else 0.0
            ranking[candidate] = (round(metrics["macro_f1"], 12), -metrics["brier"], -strength)
        selected = {family: max((name for name in ranking if _family(name) == family), key=ranking.get)
                    for family in BASE_FAMILIES}
        selected["Random V3"] = selected["V3"].replace("V3:", "Random V3:", 1)
        return selected

    def author_probe(self, sources: list[Source]) -> dict:
        """Closed-set diagnostic at predeclared strength 0.5, independent of outer choices."""
        authors = np.asarray([s.pair.author for s in sources])
        _, counts = np.unique(authors, return_counts=True)
        if len(counts) < 2 or np.any(counts < 2):
            return {"status": "unavailable", "reason": "At least two sources per author are required."}
        names = ("Original", "Few-Shot", "Fixed Template Soft", "V1:0.5",
                 "V2:0.5", "V3:0.5", "Random V3:0.5")
        actual: list[str] = []
        guesses: dict[str, list[str]] = defaultdict(list)
        between: dict[str, list[float]] = defaultdict(list)
        within: dict[str, list[float]] = defaultdict(list)
        splitter = StratifiedKFold(n_splits=2, shuffle=True, random_state=SEED)
        for fit_idx, held_idx in splitter.split(np.zeros(len(sources)), authors):
            fit, held = [sources[i] for i in fit_idx], [sources[i] for i in held_idx]
            matrix: dict[str, tuple] = {}
            self.score(fit, held, shared_author_probe=True, matrices=matrix, probe_names=set(names))
            fit_authors = np.asarray([s.pair.author for s in sorted(fit, key=lambda s: s.pair.row_id)])
            held_authors = np.asarray([s.pair.author for s in held])
            actual.extend(held_authors.tolist())
            for name in names:
                x, xt = matrix[name]
                _, predicted = _author_classifier(x, xt, fit_authors, held_authors)
                guesses[name].extend(predicted.tolist())
                dense = xt.toarray() if hasattr(xt, "toarray") else xt
                grand = dense.mean(axis=0)
                groups = np.unique(held_authors)
                centres = np.stack([dense[held_authors == author].mean(axis=0) for author in groups])
                between[name].append(float(np.mean(np.sum((centres - grand) ** 2, axis=1))))
                if all(np.sum(held_authors == author) >= 2 for author in groups):
                    within[name].append(float(np.mean([
                        np.mean(np.sum((dense[held_authors == author] - centre) ** 2, axis=1))
                        for author, centre in zip(groups, centres, strict=True)
                    ])))
        return {"status": "completed", "protocol": "two closed-set stratified folds; fixed strength 0.5",
                "metrics": {name: {"accuracy": float(accuracy_score(actual, predicted)),
                                   "macro_f1": float(f1_score(actual, predicted, average="macro", zero_division=0)),
                                   "between_author_centroid_dispersion": float(np.mean(between[name])),
                                   "within_author_dispersion": float(np.mean(within[name])) if within[name] else None}
                            for name, predicted in guesses.items()},
                "limitation": "V1 modifies coefficients, so its probed representation is unchanged Original."}

    def evaluate(self, sources: list[Source]) -> dict:
        """Aggregate nested held-author metrics without writing per-source records."""
        folds = _source_folds(sources)
        pooled: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
        labels: dict[str, int] = {}
        aucs: dict[str, list[float]] = defaultdict(list)
        strengths: dict[str, list[str]] = defaultdict(list)
        mask_preds: dict[str, dict[str, list[np.ndarray]]] = defaultdict(lambda: defaultdict(list))
        masks: dict[str, np.ndarray] = {}
        for index, (fit, held) in enumerate(folds):
            selected = self.choose(_source_folds(fit))
            matrix: dict[str, tuple] = {}
            predicted = self.score(fit, held, matrices=matrix, probe_names=set(selected.values()))
            y = np.asarray([int(s.pair.label == "Right-wing") for s in held])
            fit_ids = sorted(s.pair.row_id for s in fit)
            masks_fit = np.stack([self.by_id[rid].mask for rid in fit_ids])
            for family, candidate in selected.items():
                p = predicted[candidate]
                aucs[family].append(float(roc_auc_score(y, p)))
                if ":" in candidate:
                    strengths[family].append(candidate.rsplit(":", 1)[1])
                x_fit, x_held = matrix[candidate]
                mask_p = _mask_predictions(x_fit, x_held, masks_fit, masks_fit.shape[1])
                for source, label, probability, mask in zip(held, y, p, mask_p, strict=True):
                    rid = source.pair.row_id
                    labels[rid] = int(label)
                    masks[rid] = source.mask
                    pooled[family][rid].append(float(probability))
                    mask_preds[family][rid].append(mask)
            print(f"Completed outer fold {index + 1}/{len(folds)}", flush=True)
        ids = sorted(labels)
        y = np.asarray([labels[rid] for rid in ids])
        averages = {family: np.asarray([np.mean(rows[rid]) for rid in ids]) for family, rows in pooled.items()}
        metrics, mask_recovery = {}, {}
        for family, probability in averages.items():
            metrics[family] = classification_metrics(y, probability)
            metrics[family]["mean_fold_auc"] = float(np.mean(aucs[family]))
            metrics[family].update(fixed_broken(y, probability, averages["Original"]))
            if family in strengths:
                metrics[family]["selected_strength_counts"] = dict(Counter(strengths[family]))
            truth = np.stack([masks[rid] for rid in ids])
            mask_p = np.stack([np.mean(mask_preds[family][rid], axis=0) for rid in ids])
            field_aucs = [float(roc_auc_score(truth[:, j], mask_p[:, j])) for j in range(truth.shape[1])
                          if len(np.unique(truth[:, j])) == 2]
            mask_recovery[family] = {"macro_field_auc": float(np.mean(field_aucs)) if field_aucs else None,
                                     "fields_with_auc": len(field_aucs)}
        return {"experiment_id": "EXP-RECOVERED-BASELINES-001", "scope": "verified Train only",
                "outer_folds": len(folds), "seed": SEED, "metrics": metrics,
                "mask_recovery": mask_recovery, "closed_set_author_probe": self.author_probe(sources),
                "software": {"python": platform.python_version(), "numpy": np.__version__,
                             "scipy": scipy.__version__, "scikit_learn": sklearn.__version__},
                "limitations": [
                    "Provisional historical labels; no independent preservation assessment.",
                    "The matched random control matches V3 attenuation, not contextual evidence-gated noise.",
                    "V1 uses coefficient shrinkage; author and mask probes use its unchanged input.",
                    "V1-V3 internal leave-one-author-out fits share the fit-set vocabulary and IDF.",
                    "Author probe is closed-set; dispersion is not a pure style measurement.",
                ]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    if not args.out.resolve().is_relative_to((root / "local").resolve()):
        raise ValueError("Result must be written under the ignored local directory")
    if args.out.exists():
        raise FileExistsError("Output already exists")
    sources = load_verified_sources(args.train, args.manifest)
    result = BaselineEvaluator(sources).evaluate(sources)
    result["train_sha256"] = digest(args.train)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print("Aggregate result written to the private local path.")


if __name__ == "__main__":
    main()
