"""Oracle noise-neutralisation diagnostic (diagnostic only, never an inference method).

For every row the script orders features by a control-specific rule, removes them one at a time
with frozen logistic coefficients, and records the smallest number of removals k that flips the
decision (first-order, no refit). Label-aware controls use the true label and are therefore only
diagnostics: they bound what neutralisation could fix, not what a deployable method achieves.

Train rows use out-of-fold (leave-one-author-out) coefficients; Development rows use the
coefficients of a model fitted on all Train rows. Development is used only for this diagnosis,
and no parameter is selected on it.

Usage (from the repository root, with PYTHONPATH=src):
    python experiments/neutralization/diagnose_oracle_neutralization.py
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from neutralization.data.loader import load_train_dev_pairs  # noqa: E402
from neutralization.evaluation.protocol import load_grid, to_text_set  # noqa: E402
from neutralization.models.linear import fit_lr  # noqa: E402
from neutralization.noise_detection import feature_noise_v3 as v3  # noqa: E402
from neutralization.semantic_decomposition.semantic_mask import load_representations, protection_matrix  # noqa: E402

BUDGETS = (5, 10, 20)
RANDOM_SEEDS = 10
MAX_STEPS = 50


def _train_coefficients(state: v3.FitState, ts: v3.TextSet) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Per-row coefficients and intercepts from the leave-one-author-out fold that held the row out."""
    n, F = state.X.shape
    coef = np.zeros((n, F))
    intercept = np.zeros(n)
    valid = np.zeros(n, dtype=bool)
    for author in np.unique(ts.authors):
        held = ts.authors == author
        model = fit_lr(state.X[~held], state.y[~held], 1.0, state.seed)
        if model is None:
            continue
        coef[held] = model.coef_[0]
        intercept[held] = float(model.intercept_[0])
        valid[held] = True
    return coef, intercept, valid


def _min_removals(margin: float, order: np.ndarray, gains: np.ndarray) -> int | None:
    """Smallest k such that removing the first k features flips the decision away from its current side.

    A wrong row (margin <= 0) is fixed when the margin becomes positive; a correct row (margin > 0)
    is damaged when the margin becomes non-positive. `gains` is the change in margin per removal.
    """
    if order.size == 0:
        return None
    cumulative = margin + np.cumsum(gains[order[:MAX_STEPS]])
    hit = np.flatnonzero(cumulative > 0) if margin <= 0 else np.flatnonzero(cumulative <= 0)
    return int(hit[0]) + 1 if hit.size else None


def _evaluate(
    X: np.ndarray,
    y: np.ndarray,
    coef: np.ndarray,
    intercept: np.ndarray,
    valid: np.ndarray,
    noise: np.ndarray,
    protected: np.ndarray,
    sem: np.ndarray,
    seed: int,
) -> tuple[dict[str, Any], dict[str, np.ndarray], np.ndarray]:
    """Per-row minimal removal counts for every control, with the removed features' semantic status.

    Returns the report, the per-row removal counts (NaN = not fixed within MAX_STEPS), and the wrong-row mask.
    """
    s = 2.0 * y - 1.0
    z = intercept + np.sum(X * coef, axis=1)
    margin = s * z
    wrong = (margin <= 0) & valid
    gains = -(s[:, None] * X * coef)
    rng = np.random.default_rng(seed)

    names = (
        "noise_v3",
        "noise_v3_unprotected",
        "weight_only",
        "random",
        "random_unprotected",
        "oracle_unrestricted",
        "oracle_restricted",
    )
    kmins: dict[str, np.ndarray] = {name: np.full(X.shape[0], np.nan) for name in names}
    sem_removed: dict[str, list[float]] = {name: [] for name in names}

    for i in range(X.shape[0]):
        if not valid[i]:
            continue
        present = np.flatnonzero(X[i] > 0)
        if present.size == 0:
            continue
        mg = float(margin[i])
        unprotected = present[~protected[present]]
        orders = {
            "noise_v3": unprotected[np.argsort(-noise[unprotected], kind="stable")],
            "noise_v3_unprotected": present[np.argsort(-noise[present], kind="stable")],
            "weight_only": present[np.argsort(-np.abs(coef[i, present]), kind="stable")],
            "oracle_unrestricted": present[np.argsort(-gains[i, present], kind="stable")],
            "oracle_restricted": present[(sem[i, present] == 0) & ~protected[present]],
        }
        orders["oracle_restricted"] = orders["oracle_restricted"][np.argsort(-gains[i, orders["oracle_restricted"]], kind="stable")]
        for name, order in orders.items():
            if name.startswith("oracle") and not wrong[i]:
                continue
            k = _min_removals(mg, order, gains[i])
            kmins[name][i] = np.nan if k is None else k
            if k and wrong[i]:
                sem_removed[name].append(float(np.mean(sem[i, order[:k]] > 0)))
        for name, pool in (("random", present), ("random_unprotected", unprotected)):
            if pool.size == 0:
                continue
            random_k = [
                np.nan if (k := _min_removals(mg, rng.permutation(pool), gains[i])) is None else k
                for _ in range(RANDOM_SEEDS)
            ]
            kmins[name][i] = np.nan if np.all(np.isnan(random_k)) else float(np.nanmedian(random_k))

    n_valid = int(valid.sum())
    n_wrong = int(wrong.sum())
    n_correct = int((valid & ~wrong).sum())
    report: dict[str, Any] = {
        "rows_evaluated": n_valid,
        "wrong_rows": n_wrong,
        "correct_rows": n_correct,
        "original_accuracy": float(np.mean(((margin > 0) == (y == 1))[valid])),
    }
    for name in names:
        label_aware = name.startswith("oracle")
        rows: dict[str, Any] = {"label_aware": label_aware}
        k_all = kmins[name]
        for budget in BUDGETS:
            fixed = int(np.sum(wrong & (k_all <= budget)))
            damaged = int(np.sum(~wrong & valid & (k_all <= budget)))
            rows[f"budget_{budget}"] = {
                "wrong_fixed": fixed,
                "wrong_fixed_share": float(fixed / max(n_wrong, 1)),
                "not_fixed_within_budget": int(np.sum(wrong & ~(k_all <= budget))),
                # Oracle controls are only applied to wrong rows, so damage is not defined for them.
                "correct_damaged": None if label_aware else damaged,
                "correct_damaged_share": None if label_aware else float(damaged / max(n_correct, 1)),
                "net_rows": None if label_aware else int(fixed - damaged),
            }
        fixed_mask = wrong & np.isfinite(k_all)
        rows["median_removals_among_fixed"] = float(np.median(k_all[fixed_mask])) if fixed_mask.any() else None
        rows["share_removed_with_semantic_evidence"] = float(np.mean(sem_removed[name])) if sem_removed[name] else None
        report[name] = rows
    return report, kmins, wrong


def _row_net(k_all: np.ndarray, wrong: np.ndarray, valid: np.ndarray, budget: int) -> np.ndarray:
    """Per-row contribution to net rows at a budget: +1 for a fixed wrong row, -1 for a damaged correct row."""
    hit = k_all <= budget
    return np.where(wrong, hit.astype(float), -(hit & valid & ~wrong).astype(float))


def _author_bootstrap_diff(
    k_a: np.ndarray,
    k_b: np.ndarray,
    wrong: np.ndarray,
    valid: np.ndarray,
    authors: np.ndarray,
    budget: int,
    n_boot: int = 2000,
    seed: int = 0,
) -> dict[str, float] | None:
    """Author-clustered bootstrap of the net-row difference (A minus B) at a budget.

    Authors are resampled with replacement because rows from one author are not independent.
    """
    diff = _row_net(k_a, wrong, valid, budget) - _row_net(k_b, wrong, valid, budget)
    keep = valid
    unique = np.unique(authors[keep])
    if unique.size < 2:
        return None
    rng = np.random.default_rng(seed)
    per_author = {a: float(diff[keep & (authors == a)].sum()) for a in unique}
    totals = np.array([per_author[a] for a in unique])
    boots = np.array([rng.choice(totals, size=totals.size, replace=True).sum() for _ in range(n_boot)])
    return {
        "point": float(diff[keep].sum()),
        "ci_low_2_5": float(np.percentile(boots, 2.5)),
        "ci_high_97_5": float(np.percentile(boots, 97.5)),
        "authors": int(unique.size),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--grid", type=Path, default=ROOT / "configs" / "feature_noise_v3.json")
    parser.add_argument("--derived", type=Path, default=ROOT / "local" / "neutralization")
    parser.add_argument("--out", type=Path, default=ROOT / "results" / "feature_noise_v3_oracle")
    args = parser.parse_args()

    seed, _ = load_grid(args.grid)
    reps = load_representations(args.derived / "representations.jsonl")
    pairs, _ = load_train_dev_pairs(args.derived / "cohort_train_dev.csv", args.derived / "corpus_train_dev.jsonl")
    train = [p for p in pairs if p.split == "train"]
    dev = [p for p in pairs if p.split == "val"]

    train_ts, _ = to_text_set(train, reps)
    dev_ts, _ = to_text_set(dev, reps)
    state = v3.build_state(train_ts, seed=seed)
    noise = v3.noise_score(state)
    protected = v3.protected_features(state)

    coef_tr, icpt_tr, valid_tr = _train_coefficients(state, train_ts)
    train_report, train_k, train_wrong = _evaluate(
        state.X, state.y, coef_tr, icpt_tr, valid_tr, noise, protected, state.sem, seed
    )

    full = fit_lr(state.X, state.y, 1.0, seed)
    if full is None:
        raise RuntimeError("Full-Train model has a single class; the oracle diagnostic cannot run")
    Xd = state.vectorizer.transform(dev_ts.original).toarray()
    coef_dev = np.tile(full.coef_[0], (Xd.shape[0], 1))
    icpt_dev = np.full(Xd.shape[0], float(full.intercept_[0]))
    valid_dev = np.ones(Xd.shape[0], dtype=bool)
    sem_dev = protection_matrix(state.vectorizer, dev_ts.original_reps)
    dev_report, dev_k, dev_wrong = _evaluate(
        Xd, dev_ts.y, coef_dev, icpt_dev, valid_dev, noise, protected, sem_dev, seed
    )

    comparisons = [
        ("noise_v3", "random"),
        ("noise_v3", "random_unprotected"),
        ("noise_v3", "noise_v3_unprotected"),
        ("noise_v3", "weight_only"),
    ]
    for report, k_map, wrong_mask, valid_mask, authors in (
        (train_report, train_k, train_wrong, valid_tr, train_ts.authors),
        (dev_report, dev_k, dev_wrong, valid_dev, dev_ts.authors),
    ):
        report["author_bootstrap_net_difference_at_budget_10"] = {
            f"{a} minus {b}": _author_bootstrap_diff(k_map[a], k_map[b], wrong_mask, valid_mask, np.asarray(authors), 10, seed=seed)
            for a, b in comparisons
        }

    payload = {
        "protocol": {
            "diagnostic_only": True,
            "label_aware_controls": ["oracle_unrestricted", "oracle_restricted"],
            "oracle_damage": "not defined: oracle controls are applied only to wrong rows",
            "intervention": "zero out features in the given order; first-order with frozen coefficients, no refit",
            "budgets": list(BUDGETS),
            "random_seeds": RANDOM_SEEDS,
            "train_scoring": "leave-one-author-out coefficients",
            "dev_scoring": "coefficients of a model fitted on all Train rows",
            "restricted_definition": "feature absent from the semantic mask for the text and not rule-protected",
            "max_removals": MAX_STEPS,
            "uncertainty": "author-clustered bootstrap (2000 resamples) of net rows at budget 10",
            "vocabulary_and_protection_fit": "all Train rows (diagnostic; not a nested estimate)",
        },
        "train_oof": train_report,
        "dev": dev_report,
    }
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "oracle.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {args.out / 'oracle.json'}")
    for label, rep in (("TRAIN OOF", train_report), ("DEV", dev_report)):
        print(f"== {label}: rows={rep['rows_evaluated']} wrong={rep['wrong_rows']} original_acc={rep['original_accuracy']:.3f}")
        for name in (
            "noise_v3",
            "noise_v3_unprotected",
            "weight_only",
            "random",
            "random_unprotected",
            "oracle_restricted",
            "oracle_unrestricted",
        ):
            b = rep[name]["budget_10"]
            print(
                f"  {name:<22} K=10 fixed={b['wrong_fixed']} not_fixed={b['not_fixed_within_budget']} "
                f"damaged={b['correct_damaged']} net={b['net_rows']} "
                f"sem_removed={rep[name]['share_removed_with_semantic_evidence']}"
            )
        for key, value in rep["author_bootstrap_net_difference_at_budget_10"].items():
            print(f"  diff {key}: {value}")



if __name__ == "__main__":
    main()
