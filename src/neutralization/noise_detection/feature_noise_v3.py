"""Feature Noise V3: a statistical noise score and the neutralisation families built on it.

The noise score of a feature j is the weighted mean of rank-normalised components,
multiplied by a document-frequency reliability term:

- author_marg: mutual information between feature presence and author;
- author_cond: the same, averaged within each label (author dependence given the narrative label);
- pair: sensitivity of the feature to the narrative-preserving rewrite;
- unstable: sign instability of the feature across held-out authors;
- error: push of the feature towards wrong out-of-fold predictions, using the coefficients of the fold that predicted each row;
- helpful: inverted push towards correct out-of-fold predictions.

Every statistic is computed from the fit rows passed to build_state. Callers pass only fit rows.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

import numpy as np
from scipy.special import expit
from scipy.stats import rankdata
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.feature_selection import mutual_info_classif
from sklearn.linear_model import LogisticRegression

from neutralization.models.linear import fit_lr, p_right
from neutralization.semantic_decomposition.semantic_mask import protection_matrix

PROTECT_LABEL_RANK = 0.75
PROTECT_STABILITY = 0.6
RELIABILITY_K = 3.0
DEFAULT_WEIGHTS: dict[str, float] = {
    "author_marg": 0.5,
    "author_cond": 0.5,
    "pair": 1.0,
    "unstable": 1.0,
    "error": 1.0,
    "helpful": 1.0,
}
EPS = 1e-6


@dataclass
class TextSet:
    """Aligned texts, representations, labels and authors for a set of pairs."""

    row_ids: list[str]
    original: list[str]
    rewrite: list[str]
    original_reps: list[dict[str, Any] | None]
    rewrite_reps: list[dict[str, Any] | None]
    y: np.ndarray
    authors: np.ndarray

    def subset(self, idx: Sequence[int]) -> TextSet:
        """Return the rows at the given positions, in the given order."""
        pos = [int(i) for i in idx]
        return TextSet(
            row_ids=[self.row_ids[i] for i in pos],
            original=[self.original[i] for i in pos],
            rewrite=[self.rewrite[i] for i in pos],
            original_reps=[self.original_reps[i] for i in pos],
            rewrite_reps=[self.rewrite_reps[i] for i in pos],
            y=self.y[pos],
            authors=self.authors[pos],
        )


@dataclass
class FitState:
    """Everything derived from the fit rows. Built once per fit set and reused by all candidates."""

    vectorizer: TfidfVectorizer
    X: np.ndarray
    Xfs: np.ndarray
    sem: np.ndarray
    y: np.ndarray
    seed: int
    prior: float
    oof: np.ndarray
    components: dict[str, np.ndarray]
    stability: np.ndarray
    label_rank: np.ndarray
    reliability: np.ndarray
    extra: dict[str, Any] = field(default_factory=dict)


def _rank(values: np.ndarray) -> np.ndarray:
    return rankdata(values) / len(values)


def _mutual_info(B: np.ndarray, codes: np.ndarray) -> np.ndarray:
    return mutual_info_classif(B, codes, discrete_features=True, random_state=0)


def _leave_one_author_out(
    X: np.ndarray, y: np.ndarray, authors: np.ndarray, seed: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Out-of-fold probabilities, the coefficients of the fold that predicted each row, and sign votes."""
    oof = np.zeros(X.shape[0])
    row_coef = np.zeros_like(X)
    votes: list[np.ndarray] = []
    for author in np.unique(authors):
        held = authors == author
        train = ~held
        model = fit_lr(X[train], y[train], 1.0, seed)
        oof[held] = p_right(model, X[held], float(y[train].mean()))
        if model is not None:
            row_coef[held] = model.coef_[0]
            votes.append(np.sign(model.coef_[0]))
    vote_array = np.array(votes) if votes else np.zeros((1, X.shape[1]))
    return oof, row_coef, vote_array


def build_state(fit: TextSet, seed: int = 7) -> FitState:
    """Compute vocabulary, noise components, inner out-of-fold statistics and protection from fit rows only."""
    vectorizer = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=2)
    X = vectorizer.fit_transform(fit.original).toarray()
    Xfs = vectorizer.transform(fit.rewrite).toarray()
    y = np.asarray(fit.y, dtype=int)
    authors = np.asarray(fit.authors)
    B = (X > 0).astype(float)
    Bfs = (Xfs > 0).astype(float)
    codes = np.unique(authors, return_inverse=True)[1]

    author_marg = _mutual_info(B, codes)
    author_cond = np.zeros(X.shape[1])
    for label in (0, 1):
        mask = y == label
        if len(np.unique(codes[mask])) > 1:
            author_cond += mask.mean() * _mutual_info(B[mask], codes[mask])
    label_mi = _mutual_info(B, y)
    pair = np.abs(B - Bfs).mean(axis=0)
    document_frequency = B.sum(axis=0)
    reliability = document_frequency / (document_frequency + RELIABILITY_K)

    oof, row_coef, votes = _leave_one_author_out(X, y, authors, seed)
    stability = (votes == np.sign(votes.sum(axis=0))).mean(axis=0)
    predicted = (oof >= 0.5).astype(int)
    wrong = predicted != y
    direction = np.where(predicted == 1, 1.0, -1.0)[:, None]
    push = np.clip(X * row_coef * direction, 0, None)
    error = push[wrong].sum(axis=0) / max(int(wrong.sum()), 1)
    helpful = push[~wrong].sum(axis=0) / max(int((~wrong).sum()), 1)

    components = {
        "author_marg": _rank(author_marg),
        "author_cond": _rank(author_cond),
        "pair": _rank(pair),
        "unstable": _rank(1.0 - stability),
        "error": _rank(error),
        "helpful": 1.0 - _rank(helpful),
    }
    return FitState(
        vectorizer=vectorizer,
        X=X,
        Xfs=Xfs,
        sem=protection_matrix(vectorizer, fit.original_reps),
        y=y,
        seed=seed,
        prior=float(y.mean()),
        oof=oof,
        components=components,
        stability=stability,
        label_rank=_rank(label_mi),
        reliability=reliability,
    )


def noise_score(
    state: FitState, weights: Mapping[str, float] | None = None, use_reliability: bool = True
) -> np.ndarray:
    """Per-feature noise in [0, 1]. Weights set to 0 switch a component off (used for ablation)."""
    merged = {**DEFAULT_WEIGHTS, **(weights or {})}
    total = sum(merged.values())
    if total <= 0:
        raise ValueError("At least one noise component must have a positive weight")
    mixed = sum(merged[name] * state.components[name] for name in DEFAULT_WEIGHTS) / total
    return mixed * state.reliability if use_reliability else mixed


def protected_features(state: FitState) -> np.ndarray:
    """Features that carry narrative signal and are stable across authors are never neutralised."""
    return (state.label_rank >= PROTECT_LABEL_RANK) & (state.stability >= PROTECT_STABILITY)


def semantic_factor(noise: np.ndarray, sem: np.ndarray, lam: float) -> np.ndarray:
    """Per-text, per-feature factor 1 - lam * noise(j) * (1 - semantic(i, j)); bounded in [1 - lam, 1]."""
    return 1.0 - lam * noise[None, :] * (1.0 - sem)


def _logit(p: np.ndarray) -> np.ndarray:
    clipped = np.clip(p, EPS, 1 - EPS)
    return np.log(clipped / (1 - clipped))


def _fit_predict(Xtr: np.ndarray, ytr: np.ndarray, Xte: np.ndarray, C: float, seed: int, prior: float) -> np.ndarray:
    return p_right(fit_lr(Xtr, ytr, C, seed), Xte, prior)


def _removal_keep(score: np.ndarray, protected: np.ndarray, fraction: float) -> np.ndarray:
    """Indices of features kept after removing the noisiest unprotected fraction."""
    candidates = np.flatnonzero(~protected)
    order = candidates[np.argsort(-score[candidates], kind="stable")]
    drop = order[: int(round(fraction * len(score)))]
    return np.setdiff1d(np.arange(len(score)), drop)


def _permute_rows(matrix: np.ndarray, seed: int) -> np.ndarray:
    return matrix[np.random.default_rng(seed).permutation(matrix.shape[0])]


def predict_proba(state: FitState, cfg: Mapping[str, Any], test: TextSet) -> np.ndarray:
    """Return p(Right-wing) for the test rows. Uses only the fit state and the test texts."""
    method = str(cfg["method"])
    param = cfg.get("param")
    X, y, seed, prior = state.X, state.y, state.seed, state.prior
    n_feat = X.shape[1]
    Xt = state.vectorizer.transform(test.original).toarray()
    n_test = Xt.shape[0]

    if method == "prior_only":
        return np.full(n_test, prior)
    if method == "original":
        return _fit_predict(X, y, Xt, 1.0, seed, prior)
    if method == "few_shot":
        return _fit_predict(X, y, state.vectorizer.transform(test.rewrite).toarray(), 1.0, seed, prior)
    if method == "standard_reg":
        return _fit_predict(X, y, Xt, float(param), seed, prior)
    if method == "calibrated_original":
        model = fit_lr(X, y, 1.0, seed)
        platt = LogisticRegression(C=1e6).fit(_logit(state.oof)[:, None], y)
        return platt.predict_proba(_logit(p_right(model, Xt, prior))[:, None])[:, 1]

    noise = noise_score(state, cfg.get("weights"), bool(cfg.get("reliability", True)))
    protected = protected_features(state)

    if method == "hard_remove":
        keep = _removal_keep(noise, protected, float(param))
        return _fit_predict(X[:, keep], y, Xt[:, keep], 1.0, seed, prior)
    if method in ("soft_weight", "adaptive_reg"):
        effective = np.where(protected, 0.0, noise)
        if method == "soft_weight":
            scale = np.clip(1.0 - float(param) * effective, 0.0, 1.0)
        else:
            scale = 1.0 / (1.0 + float(param) * effective)
        return _fit_predict(X * scale, y, Xt * scale, 1.0, seed, prior)
    if method == "pair_stability":
        pair = np.where(protected, 0.0, state.components["pair"])
        scale = 1.0 / (1.0 + float(param) * pair)
        stacked_y = np.concatenate([y, y])
        return _fit_predict(np.vstack([X, state.Xfs]) * scale, stacked_y, Xt * scale, 1.0, seed, prior)
    if method in ("random_removal", "random_reweight"):
        seeds = int(cfg.get("seeds", 5))
        runs = []
        for run_seed in range(seeds):
            rng = np.random.default_rng(run_seed)
            if method == "random_removal":
                drop = rng.choice(n_feat, size=int(round(float(param) * n_feat)), replace=False)
                keep = np.setdiff1d(np.arange(n_feat), drop)
                runs.append(_fit_predict(X[:, keep], y, Xt[:, keep], 1.0, seed, prior))
            else:
                scale = 1.0 - float(param) * rng.uniform(size=n_feat)
                runs.append(_fit_predict(X * scale, y, Xt * scale, 1.0, seed, prior))
        return np.mean(runs, axis=0)

    lam = float(param) if param is not None else 0.0
    sem_test = protection_matrix(state.vectorizer, test.original_reps)
    if method == "semantic_only":
        f_fit = semantic_factor(np.ones(n_feat), state.sem, lam)
        f_test = semantic_factor(np.ones(n_feat), sem_test, lam)
    elif method == "noise_only":
        f_fit = semantic_factor(noise, np.zeros_like(state.sem), lam)
        f_test = semantic_factor(noise, np.zeros_like(sem_test), lam)
    elif method == "semantic_aware":
        f_fit = semantic_factor(noise, state.sem, lam)
        f_test = semantic_factor(noise, sem_test, lam)
    elif method == "random_semantic_mask":
        f_fit = semantic_factor(noise, _permute_rows(state.sem, seed), lam)
        f_test = semantic_factor(noise, _permute_rows(sem_test, seed + 1), lam)
    elif method == "random_noise_score":
        shuffled = np.random.default_rng(seed).permutation(noise)
        f_fit = semantic_factor(shuffled, state.sem, lam)
        f_test = semantic_factor(shuffled, sem_test, lam)
    elif method == "fewshot_semantic_aware":
        f_fit = semantic_factor(noise, state.sem, lam)
        sem_fs = protection_matrix(state.vectorizer, test.rewrite_reps)
        Xfs_test = state.vectorizer.transform(test.rewrite).toarray()
        model = fit_lr(X * f_fit, y, 1.0, seed)
        return p_right(model, Xfs_test * semantic_factor(noise, sem_fs, lam), prior)
    else:
        raise ValueError(f"Unknown method: {method}")
    model = fit_lr(X * f_fit, y, 1.0, seed)
    return p_right(model, Xt * f_test, prior)
