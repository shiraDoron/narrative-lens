"""Fit-only penalties for conditional author invariance."""
from collections.abc import Sequence

import numpy as np
from scipy import sparse


def conditional_author_contrasts(x: sparse.spmatrix, y: np.ndarray,
                                 authors: Sequence[str]) -> sparse.csr_matrix:
    """Compare each author centroid with its label centroid, weighted by sample count."""
    authors = np.asarray(authors)
    contrasts = []
    for label in np.unique(y):
        same_label = y == label
        centroid = np.asarray(x[same_label].mean(axis=0)).ravel()
        for author in np.unique(authors[same_label]):
            group = same_label & (authors == author)
            offset = np.asarray(x[group].mean(axis=0)).ravel() - centroid
            contrasts.append(np.sqrt(group.sum()) * offset)
    return sparse.csr_matrix(np.asarray(contrasts))


def penalized_logits(x: sparse.spmatrix, contrasts: sparse.spmatrix,
                     xt: sparse.spmatrix, y: np.ndarray, strength: float) -> np.ndarray:
    """Fit logistic regression penalizing squared fit-only logit contrasts."""
    from scipy.optimize import minimize
    from scipy.special import expit

    diff = contrasts
    weights = len(y) / (2 * np.bincount(y)[y])

    def objective(theta):
        beta, bias = theta[:-1], theta[-1]
        z, delta = x @ beta + bias, diff @ beta
        residual = weights * (expit(z) - y)
        loss = weights @ (np.logaddexp(0, z) - y * z)
        loss += 0.5 * (beta @ beta + strength * (delta @ delta) + bias * bias)
        grad = x.T @ residual + beta + strength * (diff.T @ delta)
        return loss, np.r_[grad, residual.sum() + bias]

    result = minimize(objective, np.zeros(x.shape[1] + 1), jac=True, method="L-BFGS-B")
    if not result.success:
        raise RuntimeError(result.message)
    return expit(xt @ result.x[:-1] + result.x[-1])
