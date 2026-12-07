"""Content and presence controls, with fit-only estimation of mask directions."""
from collections import Counter
import re

import numpy as np

from neutralization.template_structure import FIELDS, structured, ultra_value


def content_views(original, fields, rep):
    values = [ultra_value(fields[f]) if fields[f] else "" for f in FIELDS]
    claims = structured(original, rep)
    evidence = list(dict.fromkeys(c["claim_candidate"].text for c in claims))
    roles = ["field_" + key + " " + phrase for c in claims
             for key in ("claim_owner", "values", "responsibility", "state", "causal",
                         "legitimacy", "modality", "uncertainty") for phrase in c[key]]
    return {
        "values_flat": " ".join(v for v in values if v),
        "fixed_null": " ".join(f + " " + (v or "nullslot") for f, v in zip(FIELDS, values)),
        "evidence_only": " ".join(evidence),
        "structured_evidence": " ".join(evidence + roles),
    }


def suppression_basis(x, masks):
    """Find linear content directions with nonzero training cross-covariance with presence."""
    centered = masks - masks.mean(axis=0)
    directions = np.asarray(x.T @ centered)
    u, s, _ = np.linalg.svd(directions, full_matrices=False)
    return u[:, s > (s[0] * 1e-10)]


def suppress(x, basis, strength):
    """Shrink the selected directions, including for documents outside the fit partition."""
    return x.toarray() - strength * ((x @ basis) @ basis.T)


def dropout_values(fields, rng, rate):
    return " ".join(ultra_value(fields[f]) for f in FIELDS if fields[f] and rng.random() >= rate)


NUMBER = re.compile(r"(?<!\w)\d+(?:[.,]\d+)*(?:%|\b)")
NAME = re.compile(r"\b(?:[A-Z][a-z]+(?:\s+[A-Z][a-z]+)+|[A-Z]{2,})\b")
NEGATION = re.compile(r"\b(?:not|no|never|neither|nor|without|cannot|\w+n['’]t)\b", re.I)
ATTRIBUTION = re.compile(r"\b(?:according to|said|says|stated|argued|claimed|reported|attributed to)\b", re.I)
MODALITY = re.compile(r"\b(?:may|might|could|must|should|would|possibly|apparently|likely)\b", re.I)
CAUSE = re.compile(r"\b(?:because|caused|led to|due to|resulted in|therefore|thus)\b", re.I)


def preservation_flags(original, rewritten):
    """Return review cues. Word matching cannot establish scope, roles or entailment."""
    result = {}
    for key, pattern in (("numbers", NUMBER), ("name_entity_candidates", NAME),
                         ("negation", NEGATION), ("attribution", ATTRIBUTION),
                         ("modality", MODALITY), ("causal_cues", CAUSE)):
        before, after = [Counter(m.casefold() for m in pattern.findall(t)) for t in (original, rewritten)]
        result[key] = {"removed": sorted((before - after).elements()),
                       "added": sorted((after - before).elements())}
    return result

