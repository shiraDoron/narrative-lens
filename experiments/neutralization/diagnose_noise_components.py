"""Noise-score component audit on Train only (diagnostic, label-aware target).

For every Train feature the script defines a harm target from leave-one-author-out coefficients:
the mean change in the true-label margin when the feature is removed from the rows that contain it.
A positive mean means that removing the feature helps on average on Train. This target uses labels,
so it measures what a score could identify, not a method that works at inference time.

The audit reports, per component, the full score, ablations (one component switched off), and a
document-frequency baseline: rank correlation with the target, top-k precision, and stratified
results for rare and common features. It also checks split-half stability by author.

Development and Test are not read. The script loads only the Train split.

Usage (from the repository root, with PYTHONPATH=src):
    python experiments/neutralization/diagnose_noise_components.py --derived <local/neutralization>
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
from scipy.stats import spearmanr
from sklearn.metrics import roc_auc_score

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "experiments" / "neutralization"))

from diagnose_oracle_neutralization import _train_coefficients  # noqa: E402
from neutralization.data.loader import load_train_dev_pairs  # noqa: E402
from neutralization.evaluation.protocol import load_grid, to_text_set  # noqa: E402
from neutralization.noise_detection import feature_noise_v3 as v3  # noqa: E402
from neutralization.semantic_decomposition.semantic_mask import load_representations  # noqa: E402

COMPONENTS = ("author_marg", "author_cond", "pair", "unstable", "error", "helpful")
TOP_K = 100
RARE_MAX_DF = 5
COMMON_MIN_DF = 20


def harm_target(X: np.ndarray, y: np.ndarray, coef: np.ndarray, valid: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Mean margin change when each feature is removed (positive = harmful on Train), and per-feature document frequency."""
    s = 2.0 * y - 1.0
    gains = s[:, None] * X * coef
    gains = -gains
    present = (X > 0) & valid[:, None]
    df = present.sum(axis=0).astype(float)
    total = np.where(present, gains, 0.0).sum(axis=0)
    target = np.divide(total, np.maximum(df, 1.0))
    return target, df


def _metrics(score: np.ndarray, target: np.ndarray, df: np.ndarray) -> dict[str, Any]:
    eligible = df >= 2
    s, t, d = score[eligible], target[eligible], df[eligible]
    harmful = (t > 0).astype(int)
    rho = float(spearmanr(s, t).statistic) if np.std(s) > 0 else float("nan")
    auc = float(roc_auc_score(harmful, s)) if 0 < harmful.sum() < harmful.size else float("nan")
    top = np.argsort(-s, kind="stable")[: min(TOP_K, s.size)]
    rare = d <= RARE_MAX_DF
    common = d >= COMMON_MIN_DF
    return {
        "features_eligible": int(eligible.sum()),
        "spearman_with_harm_target": rho,
        "auc_harmful_vs_helpful": auc,
        f"top{TOP_K}_harmful_share": float(harmful[top].mean()),
        "spearman_rare_features": float(spearmanr(s[rare], t[rare]).statistic) if rare.sum() > 2 else None,
        "spearman_common_features": float(spearmanr(s[common], t[common]).statistic) if common.sum() > 2 else None,
    }


def component_scores(state: v3.FitState) -> dict[str, np.ndarray]:
    scores = {name: state.components[name] for name in COMPONENTS}
    scores["noise_full"] = v3.noise_score(state)
    scores["noise_no_reliability"] = v3.noise_score(state, use_reliability=False)
    for name in COMPONENTS:
        weights = {name: 0.0}
        scores[f"ablate_without_{name}"] = v3.noise_score(state, weights=weights)
    return scores


def split_half_stability(train_ts: v3.TextSet, seed: int) -> dict[str, Any]:
    """Build the state on two author halves and correlate component ranks on shared vocabulary."""
    authors = np.unique(train_ts.authors)
    half_a = np.isin(train_ts.authors, authors[::2])
    states = [v3.build_state(train_ts.subset(np.flatnonzero(mask)), seed=seed) for mask in (half_a, ~half_a)]
    names = [set(s.vectorizer.get_feature_names_out()) for s in states]
    shared = sorted(names[0] & names[1])
    idx = [
        [list(s.vectorizer.get_feature_names_out()).index(f) for f in shared] for s in states
    ]
    out: dict[str, Any] = {"shared_features": len(shared), "authors_per_half": [int(np.sum(np.unique(train_ts.authors[m]).size)) for m in (half_a, ~half_a)]}
    for name in (*COMPONENTS, "noise_full"):
        vals = []
        for s, ix in zip(states, idx):
            if name == "noise_full":
                vals.append(v3.noise_score(s)[ix])
            else:
                vals.append(s.components[name][ix])
        rho = spearmanr(vals[0], vals[1]).statistic
        out[name] = float(rho)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--grid", type=Path, default=ROOT / "configs" / "feature_noise_v3.json")
    parser.add_argument("--derived", type=Path, required=True, help="Local derived folder; never committed.")
    parser.add_argument("--out", type=Path, default=ROOT / "results" / "noise_component_audit")
    args = parser.parse_args()

    seed, _ = load_grid(args.grid)
    reps = load_representations(args.derived / "representations.jsonl")
    pairs, _ = load_train_dev_pairs(args.derived / "cohort_train_dev.csv", args.derived / "corpus_train_dev.jsonl")
    train = [p for p in pairs if p.split == "train"]
    train_ts, _ = to_text_set(train, reps)

    state = v3.build_state(train_ts, seed=seed)
    coef, _, valid = _train_coefficients(state, train_ts)
    target, df = harm_target(state.X, state.y, coef, valid)

    scores = component_scores(state)
    results = {name: _metrics(score, target, df) for name, score in scores.items()}
    dfs = df.copy()
    results["document_frequency_baseline"] = _metrics(dfs, target, df)

    payload = {
        "protocol": {
            "split": "train only",
            "target": "mean margin change on Train when the feature is removed (LOAO coefficients); label-aware, diagnostic",
            "baseline": "document frequency (rank of df)",
            "features_total": int(state.X.shape[1]),
            "valid_rows": int(valid.sum()),
            "top_k": TOP_K,
            "rare_max_df": RARE_MAX_DF,
            "common_min_df": COMMON_MIN_DF,
            "split_half_stability": "author halves; Spearman of component values on shared vocabulary",
        },
        "metrics": results,
        "split_half_stability": split_half_stability(train_ts, seed),
    }
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "noise_component_audit.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {args.out / 'noise_component_audit.json'}")
    for name, m in results.items():
        print(
            f"{name:<26} rho={m['spearman_with_harm_target']:+.3f} auc={m['auc_harmful_vs_helpful']:.3f} "
            f"top{TOP_K}_harm={m[f'top{TOP_K}_harmful_share']:.2f} rare_rho={m['spearman_rare_features']} common_rho={m['spearman_common_features']}"
        )
    print("split-half", payload["split_half_stability"])


if __name__ == "__main__":
    main()
