"""Feature-level narrative noise neutralization, v2.

Changes relative to v1 (feature_noise_neutralization.py):
- error component uses the coefficients of the inner-fold model that predicted each row (v1 used full-fit coefficients);
- stability uses the majority sign across inner folds (v1 used the full-fit sign, which saw the inner held-out author);
- the author component exists in a marginal form and a label-conditional form (author MI given label);
- score functions, protection rules and intervention families are explicit configuration choices, selected only inside Train.

Every statistic is computed from the rows passed to fit_state. Callers pass only fit rows.
"""
from dataclasses import dataclass

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit
from scipy.stats import rankdata
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.feature_selection import mutual_info_classif
from sklearn.linear_model import LogisticRegression

RIGHT = 'Right-wing'
PROTECT_LABEL_RANK = 0.75
PROTECT_STABILITY = 0.6
THRESHOLD_GRID = np.arange(0.20, 0.801, 0.01)
EPS = 1e-6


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


def logit(p):
    p = np.clip(p, EPS, 1 - EPS)
    return np.log(p / (1 - p))


def macro_f1_at(y, p, thr):
    from sklearn.metrics import f1_score
    return f1_score(y, (p >= thr).astype(int), average='macro', zero_division=0)


def best_threshold(oof, y):
    scores = [macro_f1_at(y, oof, t) for t in THRESHOLD_GRID]
    best = max(scores)
    candidates = [t for t, s in zip(THRESHOLD_GRID, scores) if s >= best - 1e-12]
    return float(min(candidates, key=lambda t: abs(t - 0.5)))


def fit_consistency(X, Xf, y, mu, C=1.0):
    """Logistic regression on original and rewritten texts, with a penalty on the logit gap of each pair.

    Objective: 0.5*||w||^2 + C * sum_i cw_i [l(z_i, y_i) + l(zf_i, y_i)] + mu * sum_i (z_i - zf_i)^2,
    where z = Xw + b for originals and zf = Xf w + b for rewrites. Solved with L-BFGS-B and an analytic gradient.
    """
    n, n_feat = X.shape
    counts = np.bincount(y, minlength=2)
    cw = n / (2.0 * counts[y])
    D = X - Xf

    def objective(theta):
        w, b = theta[:n_feat], theta[n_feat]
        z = X @ w + b
        zf = Xf @ w + b
        d = z - zf
        loss = np.sum(cw * (np.logaddexp(0, z) - y * z + np.logaddexp(0, zf) - y * zf))
        value = 0.5 * w @ w + C * loss + mu * np.sum(d * d)
        gz = C * cw * (expit(z) - y)
        gzf = C * cw * (expit(zf) - y)
        gw = w + X.T @ gz + Xf.T @ gzf + 2.0 * mu * (D.T @ d)
        gb = gz.sum() + gzf.sum()
        return value, np.append(gw, gb)

    res = minimize(objective, np.zeros(n_feat + 1), jac=True, method='L-BFGS-B', options={'maxiter': 1000})
    return res.x[:n_feat], res.x[n_feat]


@dataclass
class FitState:
    vec: TfidfVectorizer
    vec2: TfidfVectorizer
    X: np.ndarray
    Xfs: np.ndarray
    Xfs2: np.ndarray
    y: np.ndarray
    authors: np.ndarray
    seed: int
    coef: np.ndarray
    oof: np.ndarray
    thr: float
    components: dict
    protected: np.ndarray
    prior: float


def fit_state(rows, seed=7):
    """Compute vocabulary, components, inner out-of-fold predictions and protection from fit rows only."""
    y = y_of(rows)
    authors = np.array([r['author'] for r in rows])
    originals = [r['text']['Original'] for r in rows]
    rewrites = [r['text']['FewShot'] for r in rows]
    vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=2)
    X = vec.fit_transform(originals).toarray()
    Xfs = vec.transform(rewrites).toarray()
    vec2 = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=2)
    Xfs2 = vec2.fit_transform(rewrites).toarray()
    B = (X > 0).astype(float)
    Bfs = (Xfs > 0).astype(float)
    codes = np.unique(authors, return_inverse=True)[1]

    author_marginal = mutual_info_classif(B, codes, discrete_features=True, random_state=0)
    author_conditional = np.zeros(X.shape[1])
    for label in (0, 1):
        mask = y == label
        if len(np.unique(codes[mask])) > 1:
            author_conditional += mask.mean() * mutual_info_classif(
                B[mask], codes[mask], discrete_features=True, random_state=0)
    label_mi = mutual_info_classif(B, y, discrete_features=True, random_state=0)
    pair_sensitivity = np.abs(B - Bfs).mean(axis=0)

    full = fit_lr(X, y, 1.0, seed)
    coef = full.coef_[0] if full is not None else np.zeros(X.shape[1])
    unique_authors = np.unique(authors)
    oof = np.zeros(len(rows))
    row_coef = np.zeros_like(X)
    sign_votes = []
    for held_out in unique_authors:
        train = authors != held_out
        test = ~train
        model = fit_lr(X[train], y[train], 1.0, seed)
        oof[test] = p_right(model, X[test], y[train].mean())
        if model is not None:
            row_coef[test] = model.coef_[0]
            sign_votes.append(np.sign(model.coef_[0]))
    votes = np.array(sign_votes)
    majority = np.sign(votes.sum(axis=0))
    stability = (votes == majority).mean(axis=0) if len(votes) else np.zeros(X.shape[1])

    predicted_right = oof >= 0.5
    wrong = predicted_right.astype(int) != y
    direction = np.where(predicted_right, 1.0, -1.0)[:, None]
    push = X * row_coef * direction
    error = np.clip(push[wrong], 0, None).sum(axis=0) / max(int(wrong.sum()), 1)

    components = {
        'author_marg': rank01(author_marginal),
        'author_cond': rank01(author_conditional),
        'pair': rank01(pair_sensitivity),
        'unstable': rank01(1 - stability),
        'error': rank01(error),
        'label_mi': rank01(label_mi),
        'stability': stability,
    }
    protected = (components['label_mi'] >= PROTECT_LABEL_RANK) & (stability >= PROTECT_STABILITY)
    return FitState(vec, vec2, X, Xfs, Xfs2, y, authors, seed, coef, oof, best_threshold(oof, y),
                    components, protected, float(y.mean()))


def protect_mask(state, protect):
    if protect == 'none':
        return np.zeros(state.X.shape[1], dtype=bool)
    if protect == 'label_stab':
        return state.protected
    raise ValueError(protect)


def noise_score(state, score='mean', weights=None):
    c = state.components
    wt = {'author': 1.0, 'pair': 1.0, 'unstable': 1.0, 'error': 1.0}
    if weights:
        wt.update(weights)
    if score == 'error_only':
        return c['error']
    author = c['author_marg'] if score == 'mean' else c['author_cond']
    parts = {'author': author, 'pair': c['pair'], 'unstable': c['unstable'], 'error': c['error']}
    total = sum(wt.values())
    if score in ('mean', 'cond_mean'):
        return sum(wt[k] * parts[k] for k in parts) / total
    if score == 'geo':
        return np.exp(sum(wt[k] * np.log(parts[k] + 1e-3) for k in parts) / total)
    raise ValueError(score)


def final_score(state, score='mean', protect='label_stab', weights=None):
    s = noise_score(state, score, weights)
    return np.where(protect_mask(state, protect), 0.0, s)


def predict(state, rows, cfg):
    """Return p(Right-wing) for rows. Only uses the fit state built from fit rows."""
    m, p = cfg['method'], cfg.get('param')
    prior = state.prior
    X, y, seed = state.X, state.y, state.seed
    Xt = state.vec.transform([r['text']['Original'] for r in rows]).toarray()
    F = X.shape[1]

    def scores():
        return final_score(state, cfg.get('score', 'mean'), cfg.get('protect', 'label_stab'), cfg.get('weights'))

    def fit_predict(Xtrain, ytrain, Xtest, C=1.0):
        return p_right(fit_lr(Xtrain, ytrain, C, seed), Xtest, prior)

    if m == 'original':
        return fit_predict(X, y, Xt)
    if m == 'calibrated_original':
        model = fit_lr(X, y, 1.0, seed)
        platt = LogisticRegression(C=1e6).fit(logit(state.oof)[:, None], y)
        return platt.predict_proba(logit(p_right(model, Xt, prior))[:, None])[:, 1]
    if m == 'original_thr':
        base = p_right(fit_lr(X, y, 1.0, seed), Xt, prior)
        return expit(logit(base) - logit(np.array(state.thr)))
    if m == 'few_shot_pipeline':
        Xft = state.vec.transform([r['text']['FewShot'] for r in rows]).toarray()
        return fit_predict(X, y, Xft)
    if m == 'few_shot_trained':
        return fit_predict(state.Xfs, y, Xt)
    if m == 'few_shot_separate_vec':
        Xt2 = state.vec2.transform([r['text']['Original'] for r in rows]).toarray()
        return fit_predict(state.Xfs2, y, Xt2)
    if m == 'minimal_pair':
        return fit_predict(np.vstack([X, state.Xfs]), np.concatenate([y, y]), Xt)
    if m == 'counterfactual':
        w, b = fit_consistency(X, state.Xfs, y, mu=p)
        return expit(Xt @ w + b)
    if m == 'standard_reg':
        return fit_predict(X, y, Xt, C=p)
    if m == 'hard_remove':
        s = scores()
        order = np.argsort(-s, kind='stable')
        order = order[~protect_mask(state, cfg.get('protect', 'label_stab'))[order]]
        drop = order[:int(round(p * F))]
        keep = np.setdiff1d(np.arange(F), drop)
        return fit_predict(X[:, keep], y, Xt[:, keep])
    if m == 'soft_weight':
        scale = np.clip(1 - p * scores(), 0, 1)
        return fit_predict(X * scale, y, Xt * scale)
    if m == 'adaptive_reg':
        scale = 1 / (1 + p * scores())
        return fit_predict(X * scale, y, Xt * scale)
    if m == 'error_penalty':
        scale = 1 / (1 + p * final_score(state, 'error_only', cfg.get('protect', 'label_stab')))
        return fit_predict(X * scale, y, Xt * scale)
    if m == 'pair_stability':
        pair = np.where(protect_mask(state, cfg.get('protect', 'label_stab')), 0.0, state.components['pair'])
        scale = 1 / (1 + p * pair)
        return fit_predict(np.vstack([X, state.Xfs]) * scale, np.concatenate([y, y]), Xt * scale)
    if m == 'random_removal':
        q, rng_seed = p
        drop = np.random.default_rng(rng_seed).choice(F, size=int(q * F), replace=False)
        keep = np.setdiff1d(np.arange(F), drop)
        return fit_predict(X[:, keep], y, Xt[:, keep])
    if m == 'random_reweight':
        s, rng_seed = p
        scale = 1 - s * np.random.default_rng(rng_seed).uniform(size=F)
        return fit_predict(X * scale, y, Xt * scale)
    if m == 'top_weight_removal':
        order = np.argsort(-np.abs(state.coef), kind='stable')
        keep = np.setdiff1d(np.arange(F), order[:int(round(p * F))])
        return fit_predict(X[:, keep], y, Xt[:, keep])
    raise ValueError(m)
