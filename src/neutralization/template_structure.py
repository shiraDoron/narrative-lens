"""Label-blind template ablations and evidence-grounded narrative records."""
from dataclasses import dataclass
import hashlib
import random
import re

FIELDS = ("topic", "claim", "position", "support", "values", "actors", "responsibility",
          "cause", "framing", "legitimacy", "qualifications", "conclusion", "priority")
POLITICAL_LABEL = re.compile(r"\b(?:left|right)[ -]wing\b", re.I)
CONTRACTIONS = {"can't": "cannot", "won't": "will not", "didn't": "did not",
                "doesn't": "does not", "don't": "do not", "isn't": "is not",
                "aren't": "are not", "wasn't": "was not", "weren't": "were not",
                "couldn't": "could not", "wouldn't": "would not"}
TOKENS = re.compile(r"\b\w\w+\b", re.UNICODE)


@dataclass(frozen=True)
class Evidence:
    start: int
    end: int
    text: str


def structured(text: str, rep: dict) -> list[dict]:
    """Use cached candidates only when their evidence resolves uniquely to the source."""
    results = []
    for claim in rep.get("claims", []):
        quote = claim.get("evidence", "")
        if not quote or text.count(quote) != 1 or POLITICAL_LABEL.search(quote):
            continue
        start = text.index(quote)
        evidence = Evidence(start, start + len(quote), quote)
        grounded = {}
        for slot in ("claim_owner", "values", "responsibility", "state", "causal",
                     "legitimacy", "modality", "uncertainty"):
            candidates = claim.get(slot) or []
            grounded[slot] = [v for v in candidates if isinstance(v, str) and v and v.casefold() in quote.casefold()]
        results.append({"claim_candidate": evidence, **grounded,
                        "author_stance_candidate": claim.get("author_stance"),
                        "negation_candidate": claim.get("negated"),
                        "target": None, "strength": None, "main_claim_status": None})
    return results


def ultra_value(value: str) -> str:
    """Match the archived renderer, including normalization outside quotations."""
    value = re.sub(r"\s+", " ", value).strip(" .;!?")
    value = value.translate(str.maketrans({chr(8217): "'", chr(8216): "'", chr(8220): '"',
                                          chr(8221): '"', chr(8212): " - ", chr(8211): " - "}))
    parts = re.split(r'("[^"]*")', value)
    for i in range(0, len(parts), 2):
        for before, after in CONTRACTIONS.items():
            parts[i] = re.sub(r"\b" + re.escape(before) + r"\b", after, parts[i])
        parts[i] = re.sub(r";+", ",", parts[i])
    return re.sub(r"\s+", " ", "".join(parts))


def representations(source: str, fields: dict, ultra: str, rep: dict, seed: int,
                    random_terms: list[str]) -> dict[str, str]:
    """Build controls using the text, its extraction and a train-fit frequency pool."""
    values = [ultra_value(fields[f]) if fields[f] else "" for f in FIELDS]
    lines = [f"{f.capitalize()}: {v if fields[f] else 'unspecified'}."
             for f, v in zip(FIELDS, values, strict=True)]
    if " ".join(lines) != ultra.replace("\n\n", " "):
        raise ValueError("Ultra renderer mismatch")
    shuffled_lines = lines.copy()
    source_words = TOKENS.findall(source.lower())
    rng = random.Random(seed ^ int(hashlib.sha256(source.encode()).hexdigest()[:16], 16))
    populated = [value for value in values if value]
    rng.shuffle(shuffled_lines)
    count = len(TOKENS.findall(ultra))
    shuffled = TOKENS.findall(" ".join(populated).lower())
    rng.shuffle(shuffled)
    spans = list(TOKENS.finditer(source))
    bounds = [0, *(spans[i * len(spans) // 13].start() if spans else 0 for i in range(1, 13)), len(source)]
    chunks = [source[a:b] for a, b in zip(bounds[:-1], bounds[1:], strict=True)]
    claims = structured(source, rep)
    evidence = [r["claim_candidate"].text for r in claims]
    facets = [v for r in claims for k in ("values", "responsibility", "state", "causal",
                                           "legitimacy", "modality", "uncertainty") for v in r[k]]
    return {
        "values_without_headers": " ".join(v or "unspecified" for v in values),
        "values_flat": " ".join(populated),
        "values_shuffled_tokens": " ".join(shuffled),
        "headers_constant": " ".join(FIELDS),
        "headers_active_only": " ".join(f for f, v in zip(FIELDS, values, strict=True) if v),
        "missingness_only": " ".join(f"{f}_{'present' if v else 'absent'}" for f, v in zip(FIELDS, values, strict=True)),
        "original_fixed_layout": " ".join(f"{f}: {v}." for f, v in zip(FIELDS, chunks, strict=True)),
        "shuffled_fields": " ".join(shuffled_lines),
        "random_matched_length": " ".join(f"{f}: " + " ".join(rng.choices(random_terms,
             k=(count - 13) * (j + 1) // 13 - (count - 13) * j // 13)) for j, f in enumerate(FIELDS)),
        "original_length_matched_head": " ".join(source_words[:count]),
        "evidence_only": " ".join(dict.fromkeys(evidence)),
        "structured_evidence_facets": " ".join([*dict.fromkeys(evidence), *facets]),
    }
