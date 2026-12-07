"""Context-dependent semantic protection for TF-IDF features.

A feature j in text i is protected (semantic(i, j) = 1) when it occurs in evidence
that carries a narrative cue: a value, responsibility, causal, legitimacy or modality
facet, negation, uncertainty, sarcasm, a non-neutral stance, a quotation, or an
attributed owner. Terms outside such evidence are unprotected. A text without a
cached representation abstains: all of its features are protected, so no
neutralisation is applied to it.

The representations are read from the cache of the semantic decomposition step.
They contain no labels, so using them at test time does not leak labels.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

NARRATIVE_FACETS = ("values", "responsibility", "causal", "legitimacy", "modality")
NEUTRAL_STANCE = "asserts_or_describes"
AUTHOR_VOICE = "author_voice_candidate"


def load_representations(path: Path) -> dict[str, dict[str, Any]]:
    """Map each cached text to its representation. Duplicate texts keep the first record."""
    mapping: dict[str, dict[str, Any]] = {}
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            record = json.loads(line)
            mapping.setdefault(record["text"], record["representation"])
    return mapping


def _has_cue(claim: dict[str, Any]) -> bool:
    if (claim.get("negated") or claim.get("uncertainty") or claim.get("sarcasm_candidate")
            or claim.get("quoted") or claim.get("number_claim") or claim.get("attribution")):
        return True
    if claim.get("owner_role", AUTHOR_VOICE) != AUTHOR_VOICE:
        return True
    stance = claim.get("author_stance")
    if stance not in (None, "", NEUTRAL_STANCE):
        return True
    return any(claim.get(facet) for facet in NARRATIVE_FACETS)


def protected_spans(representation: dict[str, Any] | None) -> list[str] | None:
    """Return evidence spans that carry a narrative cue, or None when the text must abstain."""
    if representation is None:
        return None
    claims = representation.get("claims")
    if not claims:
        return None
    return [str(claim.get("evidence") or "") for claim in claims if _has_cue(claim)]


def protection_matrix(vectorizer: TfidfVectorizer, representations: Sequence[dict[str, Any] | None]) -> np.ndarray:
    """Build an (n_texts x n_features) 0/1 matrix; 1 means the feature is semantically protected."""
    analyzer = vectorizer.build_analyzer()
    vocabulary = vectorizer.vocabulary_
    n_features = len(vocabulary)
    matrix = np.zeros((len(representations), n_features))
    for row, representation in enumerate(representations):
        spans = protected_spans(representation)
        if spans is None:
            matrix[row, :] = 1.0
            continue
        for span in spans:
            for term in analyzer(span):
                index = vocabulary.get(term)
                if index is not None:
                    matrix[row, index] = 1.0
    return matrix


def lookup_representations(texts: Sequence[str], mapping: dict[str, dict[str, Any]]) -> tuple[list[dict | None], int]:
    """Return representations aligned with texts and the number of texts that were not found."""
    found = [mapping.get(text) for text in texts]
    return found, sum(1 for item in found if item is None)
