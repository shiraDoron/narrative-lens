"""Feature-level narrative noise neutralization.

Every quantity that drives the intervention (noise score, strength, regularization) is computed
only from the fit rows passed in. Callers pass Train rows only, so Development and Test never
influence any choice here.
"""
from dataclasses import dataclass

import numpy as np
from scipy.stats import rankdata
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.feature_selection import mutual_info_classif
from sklearn.linear_model import LogisticRegression

RIGHT = 'Right-wing'
PROTECT_LABEL_RANK = 0.75
PROTECT_STABILITY = 0.6
COMPONENTS = ('author', 'pair_sensitivity', 'unstable', 'error')


def rank01(values):
    return rankdata(values) / len(values)


def y_of(rows):
    return np.array([1 if r['label'] == RIGHT else 0 for r in rows])


def fit_lr(X, y, C=1.0, seed=7):
    if len(np.unique(y)) < 2:
        return None
    return LogisticRegression(C=C, max_iter=2000, class_weight='balanced',
                              solver='liblinear', random_state=seed).fit(X, y)


def p_right(model, X, prior):
    if model is None:
        return np.full(X.shape[0], prior)
    return model.predict_proba(X)[:, 1]


@dataclass
class FitState:
    vec: TfidfVectorizer
    X: np.ndarray
    Xfs: np.ndarray
    y: np.ndarray
    authors: np.ndarray
    seed: int
    coef: np.ndarray
    oof: np.ndarray
    components: dict
    protected: np.ndarray


def fit_state(rows, seed=7):
    """Compute all statistics from the given fit rows only (leave-one-author-out inside)."""
    y = y_of(rows)
    authors = np.array([r['author'] for r in rows])
    vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=2)
    X = vec.fit_transform([r['text']['Original'] for r in rows]).toarray()
    Xfs = vec.transform([r['text']['FewShot'] for r in rows]).toarray()
    B = (X > 0).astype(float)
    Bfs = (Xfs > 0).astype(float)
    author_codes = np.unique(authors, return_inverse=True)[1]
    author_mi = mutual_info_classif(B, author_codes, discrete_features=True, random_state=0)
    label_mi = mutual_info_classif(B, y, discrete_features=True, random_state=0)
    pair_sens = np.abs(B - Bfs).mean(axis=0)

    full = fit_lr(X, y, 1.0, seed)
    coef = full.coef_[0]
    unique_authors = np.unique(authors)
    stable_votes = np.zeros(X.shape[1])
    oof = np.zeros(len(rows))
    for held_out in unique_authors:
        train = authors != held_out
        test = ~train
        m = fit_lr(X[train], y[train], 1.0, seed)
        oof[test] = p_right(m, X[test], y[train].mean())
        if m is not None:
            stable_votes += (np.sign(m.coef_[0]) == np.sign(coef)) & (np.sign(coef) != 0)
    stability = stable_votes / len(unique_authors)

    wrong = (oof >= 0.5).astype(int) != y
    push = (X * coef) * np.where(oof >= 0.5, 1.0, -1.0)[:, None]
    error = np.clip(push[wrong], 0, None).sum(axis=0) / max(wrong.sum(), 1)

    components = {
        'author': rank01(author_mi),
        'pair_sensitivity': rank01(pair_sens),
        'unstable': rank01(1 - stability),
        'error': rank01(error),
    }
    protected = (rank01(label_mi) >= PROTECT_LABEL_RANK) & (stability >= PROTECT_STABILITY)
    return FitState(vec, X, Xfs, y, authors, seed, coef, oof, components, protected)


def noise_score(state, weights=None, protect=True):
    weights = weights or {k: 1.0 for k in COMPONENTS}
    total = sum(weights[k] for k in COMPONENTS)
    score = sum(weights[k] * state.components[k] for k in COMPONENTS) / total
    if protect:
        score = np.where(state.protected, 0.0, score)
    return score


def _logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def predict(method, state, test_rows, param=None, weights=None, protect=True):
    """Return p(Right-wing) for test_rows. Uses only the fit state."""
    prior = state.y.mean()
    X, y, seed = state.X, state.y, state.seed
    if method == 'few_shot_pipeline':
        Xt = state.vec.transform([r['text']['FewShot'] for r in test_rows]).toarray()
        return p_right(fit_lr(X, y, 1.0, seed), Xt, prior)
    Xt = state.vec.transform([r['text']['Original'] for r in test_rows]).toarray()

    if method == 'original':
        return p_right(fit_lr(X, y, 1.0, seed), Xt, prior)
    if method == 'calibrated_original':
        m = fit_lr(X, y, 1.0, seed)
        platt = LogisticRegression(C=1e6).fit(_logit(state.oof)[:, None], y)
        return platt.predict_proba(_logit(p_right(m, Xt, prior))[:, None])[:, 1]
    if method == 'standard_reg':
        return p_right(fit_lr(X, y, param, seed), Xt, prior)
    if method == 'few_shot_trained':
        return p_right(fit_lr(state.Xfs, y, 1.0, seed), Xt, prior)
    if method == 'minimal_pair':
        return p_right(fit_lr(np.vstack([X, state.Xfs]), np.concatenate([y, y]), 1.0, seed), Xt, prior)
    if method == 'remove':
        keep = np.argsort(-noise_score(state, weights, protect), kind='stable')[param:]
        return p_right(fit_lr(X[:, keep], y, 1.0, seed), Xt[:, keep], prior)
    if method == 'random_removal':
        k, rng_seed = param
        drop = np.random.default_rng(rng_seed).choice(X.shape[1], size=k, replace=False)
        keep = np.setdiff1d(np.arange(X.shape[1]), drop)
        return p_right(fit_lr(X[:, keep], y, 1.0, seed), Xt[:, keep], prior)
    if method == 'shrink':
        m = fit_lr(X, y, 1.0, seed)
        w = m.coef_[0] * (1 - param * noise_score(state, weights, protect))
        return 1 / (1 + np.exp(-(Xt @ w + m.intercept_[0])))
    if method == 'adaptive_reg':
        scale = 1 / (1 + param * noise_score(state, weights, protect))
        return p_right(fit_lr(X * scale, y, 1.0, seed), Xt * scale, prior)
    if method == 'pair_stability':
        scale = 1 / (1 + param * state.components['pair_sensitivity'])
        Xp = np.vstack([X, state.Xfs]) * scale
        return p_right(fit_lr(Xp, np.concatenate([y, y]), 1.0, seed), Xt * scale, prior)
    raise ValueError(method)
