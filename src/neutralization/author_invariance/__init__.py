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
