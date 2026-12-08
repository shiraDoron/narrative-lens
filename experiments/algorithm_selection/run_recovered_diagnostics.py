"""Fit-only component correlations and fixed-strength normalization diagnostics on Train."""

from __future__ import annotations

import argparse
import itertools
import json
import platform
from collections import defaultdict
from pathlib import Path

import numpy as np
import scipy
import sklearn
from scipy.special import expit
from scipy.stats import rankdata
from sklearn.metrics import roc_auc_score
from sklearn.preprocessing import normalize

from experiments.algorithm_selection.run_contextual import SEED, _source_folds, load_verified_sources
from experiments.algorithm_selection.run_nested import Source, _text_set, digest
from neutralization.evaluation.metrics import classification_metrics
from neutralization.models.linear import fit_lr, p_right
from neutralization.noise_detection.contextual_noise import COMPONENTS, structural_association
from neutralization.noise_detection.feature_noise_v3 import build_state, noise_score, protected_features

STRENGTH = 0.5


def evaluate(sources: list[Source]) -> dict:
    """Measure correlations on fit authors and compare fixed V3 weighting on held authors."""
    folds = _source_folds(sources)
    correlations: dict[str, list[float]] = defaultdict(list)
    estimates: dict[str, list[float]] = {
        "relative_effective_coefficient_l2_change": [],
        "mean_probability_shift_no_refit": [],
        "mean_probability_shift_after_refit": [],
    }
    pooled: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    labels: dict[str, int] = {}
    aucs: dict[str, list[float]] = defaultdict(list)
    for index, (fit, held) in enumerate(folds):
        state = build_state(_text_set(fit), seed=SEED)
        held_x = state.vectorizer.transform([s.pair.original for s in held]).toarray()
        components = {name: state.components[name] for name in COMPONENTS if name != "structure"}
        components["structure"] = structural_association((state.X > 0).astype(int),
                                                          np.stack([s.mask for s in fit]))
        for a, b in itertools.combinations(COMPONENTS, 2):
            ra, rb = rankdata(components[a]), rankdata(components[b])
            if np.std(ra) > 0 and np.std(rb) > 0:
                correlations[f"{a}|{b}"].append(float(np.corrcoef(ra, rb)[0, 1]))
        effective = np.where(protected_features(state), 0.0, noise_score(state))
        eligible = np.flatnonzero(~protected_features(state))
        random_noise = np.zeros_like(effective)
        random_noise[eligible] = np.random.default_rng(SEED).permutation(effective[eligible])
        scale = 1.0 - STRENGTH * effective
        random_scale = 1.0 - STRENGTH * random_noise
        original_model = fit_lr(state.X, state.y, seed=SEED)
        weighted_model = fit_lr(state.X * scale, state.y, seed=SEED)
        if original_model is None or weighted_model is None:
            raise ValueError("Both classes are required in each fit partition")
        original_p = p_right(original_model, held_x, state.prior)
        weighted_p = p_right(weighted_model, held_x * scale, state.prior)
        no_refit = expit((held_x * scale) @ original_model.coef_[0] + original_model.intercept_[0])
        normalized_fit = normalize(state.X * scale, norm="l2")
        normalized_held = normalize(held_x * scale, norm="l2")
        normalized_p = p_right(fit_lr(normalized_fit, state.y, seed=SEED), normalized_held, state.prior)
        random_p = p_right(fit_lr(state.X * random_scale, state.y, seed=SEED),
                           held_x * random_scale, state.prior)
        norm = np.linalg.norm(original_model.coef_[0])
        if norm > 0:
            difference = weighted_model.coef_[0] * scale - original_model.coef_[0]
            estimates["relative_effective_coefficient_l2_change"].append(float(np.linalg.norm(difference) / norm))
        estimates["mean_probability_shift_no_refit"].append(float(np.mean(np.abs(original_p - no_refit))))
        estimates["mean_probability_shift_after_refit"].append(float(np.mean(np.abs(original_p - weighted_p))))
        y = np.asarray([int(s.pair.label == "Right-wing") for s in held])
        for name, probabilities in {"Original": original_p, "V3 fixed": weighted_p,
                                    "V3 fixed L2-renormalized": normalized_p,
                                    "Random V3 fixed": random_p}.items():
            aucs[name].append(float(roc_auc_score(y, probabilities)))
            for source, label, probability in zip(held, y, probabilities, strict=True):
                labels[source.pair.row_id] = int(label)
                pooled[name][source.pair.row_id].append(float(probability))
        print(f"Completed diagnostic fold {index + 1}/{len(folds)}", flush=True)
    ids = sorted(labels)
    y = np.asarray([labels[rid] for rid in ids])
    metrics = {}
    for name, observations in pooled.items():
        p = np.asarray([np.mean(observations[rid]) for rid in ids])
        metrics[name] = classification_metrics(y, p)
        metrics[name]["mean_fold_auc"] = float(np.mean(aucs[name]))
    return {
        "experiment_id": "EXP-RECOVERED-NOISE-DIAGNOSTICS-001", "scope": "verified Train only",
        "outer_folds": len(folds), "seed": SEED, "v3_fixed_strength": STRENGTH,
        "fit_component_spearman": {
            f"{a}|{b}": {"mean": float(np.mean(correlations[f'{a}|{b}'])) if correlations[f"{a}|{b}"] else None,
                         "valid_folds": len(correlations[f"{a}|{b}"])}
            for a, b in itertools.combinations(COMPONENTS, 2)
        },
        "coefficient_compensation": {name: {"mean": float(np.mean(values)) if values else None,
                                             "valid_folds": len(values)}
                                     for name, values in estimates.items()},
        "classification": metrics,
        "software": {"python": platform.python_version(), "numpy": np.__version__,
                     "scipy": scipy.__version__, "scikit_learn": sklearn.__version__},
        "limitations": [
            "V3 statistical protection is not reviewed narrative evidence.",
            "Component correlations use fit-only features; they do not establish causal redundancy.",
            "Fixed strength 0.5 is a diagnostic, not nested parameter selection.",
            "Refitting and no-refit probability shifts do not prove a causal mechanism or semantic preservation.",
            "V3 internal leave-one-author-out fits share the fit-set vocabulary and IDF.",
        ],
    }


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
    result = evaluate(sources)
    result["train_sha256"] = digest(args.train)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print("Aggregate result written to the private local path.")


if __name__ == "__main__":
    main()
