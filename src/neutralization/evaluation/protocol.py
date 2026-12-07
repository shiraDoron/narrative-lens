"""Shared evaluation protocol: candidate grid, nested Leave-Pair-of-Authors-Out selection and row pooling.

Selection never sees the held-out rows. Each outer fold selects one parameter per family
with an inner Leave-Pair-of-Authors-Out loop over the fit authors only, and the selected
parameter is then scored once on the outer held-out authors.
"""

from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from neutralization.data.loader import Pair, leave_pair_of_authors_out_folds
from neutralization.evaluation.metrics import classification_metrics, fixed_broken, per_author_accuracy
from neutralization.models.linear import labels_to_binary
from neutralization.noise_detection.feature_noise_v3 import TextSet, build_state, predict_proba
from neutralization.semantic_decomposition.semantic_mask import lookup_representations

SELECTION_TIE_BREAK = "brier"


@dataclass(frozen=True)
class Candidate:
    """One method and one parameter value. The name is unique and used in all outputs."""

    family: str
    name: str
    config: dict[str, Any]


def load_grid(path: Path) -> tuple[int, list[Candidate]]:
    """Read the candidate grid. Each family lists the method and the parameter values to select from."""
    spec = json.loads(path.read_text(encoding="utf-8"))
    seed = int(spec["seed"])
    candidates: list[Candidate] = []
    for family in spec["families"]:
        base = {"method": family["method"]}
        if "weights" in family:
            base["weights"] = family["weights"]
        for extra_key in ("seeds", "reliability"):
            if extra_key in family:
                base[extra_key] = family[extra_key]
        for value in family["params"]:
            cfg = dict(base)
            cfg["param"] = value
            label = "none" if value is None else str(value)
            candidates.append(Candidate(family=family["name"], name=f"{family['name']}|{label}", config=cfg))
    names = [c.name for c in candidates]
    if len(names) != len(set(names)):
        raise ValueError("Duplicate candidate names in the grid")
    return seed, candidates


def to_text_set(pairs: Sequence[Pair], reps: Mapping[str, dict[str, Any]]) -> tuple[TextSet, int]:
    """Align pairs with their cached representations. Returns the set and the number of missing representations."""
    originals = [p.original for p in pairs]
    rewrites = [p.few_shot for p in pairs]
    original_reps, missing_o = lookup_representations(originals, reps)
    rewrite_reps, missing_r = lookup_representations(rewrites, reps)
    text_set = TextSet(
        row_ids=[p.row_id for p in pairs],
        original=originals,
        rewrite=rewrites,
        original_reps=original_reps,
        rewrite_reps=rewrite_reps,
        y=labels_to_binary([p.label for p in pairs]),
        authors=np.array([p.author for p in pairs]),
    )
    return text_set, missing_o + missing_r


def score_candidates(
    fit: TextSet, test: TextSet, candidates: Sequence[Candidate], seed: int
) -> dict[str, np.ndarray]:
    """Fit one state on the fit rows and predict the test rows for every candidate."""
    state = build_state(fit, seed=seed)
    return {c.name: predict_proba(state, c.config, test) for c in candidates}


@dataclass
class Selection:
    """Chosen candidate per family and the inner scores that justified the choice."""

    chosen: dict[str, str]
    table: list[dict[str, Any]]


def select_per_family(
    folds: Sequence[tuple[list[Pair], list[Pair]]],
    candidates: Sequence[Candidate],
    reps: Mapping[str, dict[str, Any]],
    seed: int,
) -> Selection:
    """Pick one parameter per family by pooled macro-F1 over the given folds, with Brier as tie-break."""
    pooled_y: dict[str, list[np.ndarray]] = defaultdict(list)
    pooled_p: dict[str, list[np.ndarray]] = defaultdict(list)
    for fit_pairs, test_pairs in folds:
        fit_ts, _ = to_text_set(fit_pairs, reps)
        test_ts, _ = to_text_set(test_pairs, reps)
        preds = score_candidates(fit_ts, test_ts, candidates, seed)
        for name, proba in preds.items():
            pooled_y[name].append(test_ts.y)
            pooled_p[name].append(proba)

    table: list[dict[str, Any]] = []
    for c in candidates:
        y = np.concatenate(pooled_y[c.name])
        p = np.concatenate(pooled_p[c.name])
        metrics = classification_metrics(y, p)
        table.append({"family": c.family, "candidate": c.name, **metrics})

    chosen: dict[str, str] = {}
    for family in dict.fromkeys(c.family for c in candidates):
        rows = [r for r in table if r["family"] == family]
        best = max(rows, key=lambda r: (round(r["macro_f1"], 12), -r[SELECTION_TIE_BREAK]))
        chosen[family] = best["candidate"]
    return Selection(chosen=chosen, table=table)


@dataclass
class OuterRecord:
    """Held-out predictions from one outer fold, for one candidate or for the nested choice."""

    fold: int
    method: str
    row_id: str
    author: str
    y: int
    p_right: float


def outer_evaluation(
    pairs: Sequence[Pair],
    candidates: Sequence[Candidate],
    reps: Mapping[str, dict[str, Any]],
    seed: int,
) -> tuple[list[OuterRecord], list[dict[str, Any]]]:
    """Nested Leave-Pair-of-Authors-Out over the given pairs.

    Returns row records for every candidate (fixed-candidate scores) and for the
    nested choice per family (method name ``nested|<family>``), plus per-fold selections.
    """
    records: list[OuterRecord] = []
    selections: list[dict[str, Any]] = []
    outer_folds = leave_pair_of_authors_out_folds(pairs)
    for fold_index, (fit_pairs, test_pairs) in enumerate(outer_folds):
        fit_ts, missing_fit = to_text_set(fit_pairs, reps)
        test_ts, missing_test = to_text_set(test_pairs, reps)
        inner_folds = leave_pair_of_authors_out_folds(fit_pairs)
        selection = select_per_family(inner_folds, candidates, reps, seed)
        preds = score_candidates(fit_ts, test_ts, candidates, seed)
        selections.append(
            {
                "fold": fold_index,
                "chosen": selection.chosen,
                "inner_folds": len(inner_folds),
                "missing_representations_fit": missing_fit,
                "missing_representations_test": missing_test,
            }
        )
        for c in candidates:
            records.extend(_records(fold_index, c.name, test_ts, preds[c.name]))
        for family, cand_name in selection.chosen.items():
            records.extend(_records(fold_index, f"nested|{family}", test_ts, preds[cand_name]))
    return records, selections


def _records(fold: int, method: str, test: TextSet, proba: np.ndarray) -> list[OuterRecord]:
    return [
        OuterRecord(
            fold=fold,
            method=method,
            row_id=test.row_ids[i],
            author=str(test.authors[i]),
            y=int(test.y[i]),
            p_right=float(proba[i]),
        )
        for i in range(len(test.row_ids))
    ]


def mean_over_folds(records: Sequence[OuterRecord]) -> dict[str, dict[str, Any]]:
    """Row-level score: average the held-out probability of each row across the folds that held it out.

    Each prediction is made without the row's own authors, so averaging does not use the row's label.
    Returns, per method, the row order, labels, authors and averaged probabilities.
    """
    grouped: dict[str, dict[str, list[OuterRecord]]] = defaultdict(lambda: defaultdict(list))
    for rec in records:
        grouped[rec.method][rec.row_id].append(rec)
    result: dict[str, dict[str, Any]] = {}
    for method, rows in grouped.items():
        ids = sorted(rows)
        result[method] = {
            "row_ids": ids,
            "authors": [rows[i][0].author for i in ids],
            "y": np.array([rows[i][0].y for i in ids], dtype=int),
            "p": np.array([np.mean([r.p_right for r in rows[i]]) for i in ids]),
        }
    return result


def summarise_method(entry: Mapping[str, Any], reference: Mapping[str, Any] | None) -> dict[str, Any]:
    """Metrics for one method at row level, optionally with fixed/broken counts against a reference method."""
    y, p = entry["y"], entry["p"]
    out: dict[str, Any] = classification_metrics(y, p)
    out["per_author_accuracy"] = per_author_accuracy(y, p, entry["authors"])
    if reference is not None:
        if reference["row_ids"] != entry["row_ids"]:
            raise ValueError("Reference and method rows differ")
        out.update(fixed_broken(y, p, reference["p"]))
    return out
