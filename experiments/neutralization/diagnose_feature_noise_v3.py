"""Diagnose why Feature Noise V3 does not beat Original, using Train pairs only.

The script never reads Development rows for decisions. It reports descriptive statistics of the
noise components, their relation to out-of-fold (OOF) errors, stability across leave-one-author-out
fits, a permutation null for author dependence, semantic protection coverage and the top features
per component. Text snippets from Train are written only under local/ (git-ignored); the committed
JSON holds feature names and numbers.

Usage (from the repository root, with PYTHONPATH=src):
    python experiments/neutralization/diagnose_feature_noise_v3.py
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

import numpy as np
from scipy.stats import mannwhitneyu, spearmanr
from sklearn.metrics import f1_score, roc_auc_score

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from neutralization.data.loader import load_train_dev_pairs  # noqa: E402
from neutralization.evaluation.protocol import load_grid, to_text_set  # noqa: E402
from neutralization.noise_detection import feature_noise_v3 as v3  # noqa: E402
from neutralization.semantic_decomposition.semantic_mask import load_representations  # noqa: E402

TOP_K = 100
SHOW_K = 20
PERMUTATIONS = 20
SNIPPETS_PER_FEATURE = 2
SNIPPET_CHARS = 90


def _spearman(a: np.ndarray, b: np.ndarray) -> float:
    return float(spearmanr(a, b).statistic)


def _top(values: np.ndarray, mask: np.ndarray, k: int) -> np.ndarray:
    candidates = np.flatnonzero(mask)
    return candidates[np.argsort(-values[candidates], kind="stable")][:k]


def _snippets(name: str, texts: list[str], present: np.ndarray) -> list[str]:
    pattern = re.compile(r"\b" + re.escape(name) + r"\b", re.IGNORECASE)
    out: list[str] = []
    for i in np.flatnonzero(present):
        match = pattern.search(texts[i])
        if match is None:
            continue
        start = max(0, match.start() - SNIPPET_CHARS // 2)
        out.append(texts[i][start : match.end() + SNIPPET_CHARS // 2].replace("\n", " "))
        if len(out) >= SNIPPETS_PER_FEATURE:
            break
    return out


def _safe_mwu(a: np.ndarray, b: np.ndarray) -> float | None:
    if len(a) == 0 or len(b) == 0:
        return None
    return float(mannwhitneyu(a, b, alternative="two-sided").pvalue)


def stability_across_folds(ts: v3.TextSet, seed: int) -> dict[str, Any]:
    """Noise ranking recomputed with each author left out. Features are matched by name."""
    maps: list[dict[str, float]] = []
    for author in np.unique(ts.authors):
        keep = np.flatnonzero(ts.authors != author)
        state = v3.build_state(ts.subset(keep), seed=seed)
        noise = v3.noise_score(state)
        maps.append(dict(zip(state.vectorizer.get_feature_names_out(), noise)))
    common = sorted(set.intersection(*(set(m) for m in maps)))
    if len(common) < 2:
        return {"common_features": len(common)}
    matrix = np.array([[m[f] for f in common] for m in maps])
    rhos = [_spearman(matrix[i], matrix[j]) for i in range(len(maps)) for j in range(i + 1, len(maps))]
    tops = []
    for i in range(len(maps)):
        for j in range(i + 1, len(maps)):
            ti = set(np.argsort(-matrix[i])[:TOP_K])
            tj = set(np.argsort(-matrix[j])[:TOP_K])
            tops.append(len(ti & tj) / len(ti | tj))
    return {
        "folds": len(maps),
        "common_features": len(common),
        "pairwise_spearman_median": float(np.median(rhos)),
        "pairwise_spearman_min": float(np.min(rhos)),
        "pairwise_top100_jaccard_median": float(np.median(tops)),
    }


def permutation_author_null(state: v3.FitState, ts: v3.TextSet, rng: np.random.Generator) -> dict[str, Any]:
    """Author mutual information against a null in which author labels are shuffled across rows."""
    B = (state.X > 0).astype(float)
    codes = np.unique(ts.authors, return_inverse=True)[1]
    observed = v3._mutual_info(B, codes)
    null = np.array([v3._mutual_info(B, rng.permutation(codes)) for _ in range(PERMUTATIONS)])
    p_values = (np.sum(null >= observed[None, :], axis=0) + 1) / (PERMUTATIONS + 1)
    return {
        "permutations": PERMUTATIONS,
        "features": int(len(observed)),
        "mean_observed_mi": float(observed.mean()),
        "mean_null_mi": float(null.mean()),
        "share_p_below_0_05": float(np.mean(p_values < 0.05)),
        "share_p_below_0_05_expected_by_chance": 0.05,
        "p_values": p_values,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--grid", type=Path, default=ROOT / "configs" / "feature_noise_v3.json")
    parser.add_argument("--derived", type=Path, default=ROOT / "local" / "neutralization")
    parser.add_argument("--out", type=Path, default=ROOT / "results" / "feature_noise_v3_diagnosis")
    args = parser.parse_args()

    seed, _ = load_grid(args.grid)
    reps = load_representations(args.derived / "representations.jsonl")
    pairs, _ = load_train_dev_pairs(args.derived / "cohort_train_dev.csv", args.derived / "corpus_train_dev.jsonl")
    train = [p for p in pairs if p.split == "train"]
    ts, missing = to_text_set(train, reps)
    state = v3.build_state(ts, seed=seed)
    names = state.vectorizer.get_feature_names_out()
    F = len(names)

    B = (state.X > 0).astype(float)
    df = B.sum(axis=0)
    noise = v3.noise_score(state)
    protected = v3.protected_features(state)

    oof, row_coef, _ = v3._leave_one_author_out(state.X, state.y, ts.authors, seed)
    predicted = (oof >= 0.5).astype(int)
    wrong = predicted != state.y
    direction = np.where(predicted == 1, 1.0, -1.0)[:, None]
    push = np.clip(state.X * row_coef * direction, 0, None)
    raw_error = push[wrong].sum(axis=0) / max(int(wrong.sum()), 1)
    raw_helpful = push[~wrong].sum(axis=0) / max(int((~wrong).sum()), 1)
    net_error = raw_error - raw_helpful

    present_counts = B.sum(axis=0)
    sem_rate = np.where(present_counts > 0, (state.sem * B).sum(axis=0) / np.maximum(present_counts, 1), 0.0)

    rng = np.random.default_rng(seed)
    random_rank = rng.uniform(size=F)
    top_noise = _top(noise, ~protected, TOP_K)
    random_top = _top(random_rank, ~protected, TOP_K)
    expected_overlap = TOP_K * TOP_K / max(int((~protected).sum()), 1)

    # 1. Does the noise score point at features that drive OOF errors?
    error_group = net_error > 0
    error_analysis = {
        "spearman_noise_vs_raw_error": _spearman(noise, raw_error),
        "spearman_noise_vs_net_error": _spearman(noise, net_error),
        "spearman_noise_vs_raw_helpful": _spearman(noise, raw_helpful),
        "spearman_random_vs_net_error": _spearman(random_rank, net_error),
        "mean_noise_error_features": float(noise[error_group].mean()),
        "mean_noise_other_features": float(noise[~error_group].mean()),
        "mannwhitney_p_noise_error_vs_other": _safe_mwu(noise[error_group], noise[~error_group]),
        "top100_mean_net_error": float(net_error[top_noise].mean()),
        "top100_share_net_error_positive": float(np.mean(net_error[top_noise] > 0)),
        "random100_mean_net_error": float(net_error[random_top].mean()),
        "random100_share_net_error_positive": float(np.mean(net_error[random_top] > 0)),
    }

    # 1b. Non-circular check: the noise score without the OOF-based components.
    no_oof_noise = v3.noise_score(state, {"error": 0.0, "helpful": 0.0})
    error_analysis["spearman_noise_without_oof_components_vs_net_error"] = _spearman(no_oof_noise, net_error)
    error_analysis["mean_noise_without_oof_error_features"] = float(no_oof_noise[error_group].mean())
    error_analysis["mean_noise_without_oof_other_features"] = float(no_oof_noise[~error_group].mean())

    # 2. Lift of the noisy set on error push versus on correct-row push, relative to presence.
    noisy_set = np.zeros(F, dtype=bool)
    noisy_set[top_noise[:50]] = True
    lift: dict[str, Any] = {}
    for label, rows in (("wrong_rows", wrong), ("correct_rows", ~wrong)):
        total_push = push[rows].sum(axis=1)
        noisy_push = push[rows][:, noisy_set].sum(axis=1)
        present = B[rows].sum(axis=1)
        present_noisy = B[rows][:, noisy_set].sum(axis=1)
        valid = (total_push > 0) & (present > 0)
        lift[label] = {
            "rows": int(rows.sum()),
            "noisy_push_share": float(np.mean(noisy_push[valid] / total_push[valid])),
            "noisy_presence_share": float(np.mean(present_noisy[valid] / present[valid])),
        }
        lift[label]["lift"] = lift[label]["noisy_push_share"] / max(lift[label]["noisy_presence_share"], 1e-12)

    # 3. Are noisy features also present in correct predictions? (Top-50 unprotected by noise.)
    # 4. Stability of the noise ranking across leave-one-author-out fits.
    stability = stability_across_folds(ts, seed)

    # 5. Statistical reliability of author dependence.
    null = permutation_author_null(state, ts, np.random.default_rng(seed + 1))
    p_values = null.pop("p_values")

    # 6. Rare versus common features.
    frequency_bands = {"df_2": (df <= 2), "df_3_4": (df >= 3) & (df <= 4), "df_5_9": (df >= 5) & (df <= 9), "df_10_plus": df >= 10}
    by_frequency: dict[str, Any] = {}
    for band, m in frequency_bands.items():
        if not m.any():
            by_frequency[band] = {"features": 0}
            continue
        by_frequency[band] = {
            "features": int(m.sum()),
            "mean_noise": float(noise[m].mean()),
            "mean_net_error": float(net_error[m].mean()),
            "protected_share": float(protected[m].mean()),
        }
    rare = df <= 2
    top_rare_share = float(np.mean(rare[top_noise]))

    # 7. Semantic protector: coverage and effect on the top noisy features.
    text_coverage = []
    for i in range(len(ts.original)):
        present = B[i] > 0
        text_coverage.append(float(state.sem[i][present].mean()) if present.any() else 0.0)
    semantic = {
        "mean_text_protected_share": float(np.mean(text_coverage)),
        "median_text_protected_share": float(np.median(text_coverage)),
        "features_with_any_semantic_protection": int(np.sum(sem_rate > 0)),
        "features_mostly_protected_when_present": int(np.sum(sem_rate > 0.5)),
        "rule_protected_features": int(protected.sum()),
        "top100_noisy_with_semantic_rate_gt_0": int(np.sum(sem_rate[top_noise] > 0)),
        "top100_noisy_with_semantic_rate_gt_0_5": int(np.sum(sem_rate[top_noise] > 0.5)),
    }

    # 8. Decision threshold versus ranking quality on Train OOF (diagnostic, not used for selection).
    thresholds = np.linspace(0.2, 0.8, 61)
    best_f1 = max(thresholds, key=lambda t: f1_score(state.y, (oof >= t).astype(int), average="macro"))
    threshold = {
        "oof_roc_auc": float(roc_auc_score(state.y, oof)),
        "oof_macro_f1_at_0_5": float(f1_score(state.y, predicted, average="macro")),
        "oof_macro_f1_best_threshold": float(f1_score(state.y, (oof >= best_f1).astype(int), average="macro")),
        "best_threshold_train_oof": float(best_f1),
        "predicted_right_share_at_0_5": float(predicted.mean()),
        "true_right_share": float(state.y.mean()),
    }

    # Top-20 per component (ranked by component score), plus overall noise.
    components_top: dict[str, list[dict[str, Any]]] = {}
    snippet_lines: list[str] = []
    component_names = list(state.components)
    for name in component_names + ["noise"]:
        values = noise if name == "noise" else state.components[name]
        order = _top(values, np.ones(F, dtype=bool), SHOW_K)
        rows = []
        for j in order:
            feat = str(names[j])
            snips = _snippets(feat, ts.original, B[:, j] > 0)
            rows.append(
                {
                    "feature": feat,
                    "score": round(float(values[j]), 4),
                    "doc_freq": int(df[j]),
                    "noise": round(float(noise[j]), 4),
                    "protected_rule": bool(protected[j]),
                    "semantic_rate": round(float(sem_rate[j]), 3),
                    "net_error": round(float(net_error[j]), 6),
                }
            )
            snippet_lines.append(f"## {name} :: {feat} (df={int(df[j])})")
            snippet_lines.extend(f"- {s}" for s in snips)
        components_top[name] = rows

    summary = {
        "train_pairs": len(train),
        "authors": int(len(np.unique(ts.authors))),
        "features": F,
        "missing_representations": missing,
        "protected_features_rule": int(protected.sum()),
        "reliability_mean": float(state.reliability.mean()),
        "stability_values_distinct": int(len(np.unique(np.round(state.stability, 6)))),
        "error_analysis": error_analysis,
        "lift_on_noisy_top50": lift,
        "stability_across_author_folds": stability,
        "author_dependence_permutation": null,
        "author_mi_vs_doc_freq_spearman": _spearman(state.components["author_marg"], df),
        "by_frequency_quartile": by_frequency,
        "share_top100_noise_in_rarest_quartile": top_rare_share,
        "semantic_protector": semantic,
        "threshold_diagnostic_train_oof": threshold,
        "top_features_per_component": {k: [r["feature"] for r in v] for k, v in components_top.items()},
    }

    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "diagnosis.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    local_dir = args.derived / "results"
    local_dir.mkdir(parents=True, exist_ok=True)
    detail = {k: v for k, v in components_top.items()}
    (local_dir / "diagnosis_top_features.json").write_text(
        json.dumps(detail, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (local_dir / "diagnosis_snippets.md").write_text("\n".join(snippet_lines) + "\n", encoding="utf-8")
    print(f"Wrote {args.out / 'diagnosis.json'}")
    print(json.dumps({k: summary[k] for k in ("error_analysis", "lift_on_noisy_top50", "stability_across_author_folds")}, indent=2))


if __name__ == "__main__":
    main()
