"""Pre-specified surface features for style probes."""
import hashlib
import re
from collections import Counter

import numpy as np
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS

WORD = re.compile(r"[a-z]+(?:'[a-z]+)?", re.I)


def style(text: str, parsed: dict | None = None) -> dict[str, list[float]]:
    parsed_features = {} if parsed is None else parsed[hashlib.sha256(text.encode()).hexdigest()]
    tokens = WORD.findall(text.lower())
    counts = Counter(tokens)
    n = max(len(tokens), 1)
    lengths = [len(WORD.findall(s)) for s in re.split(r"[.!?]+", text) if WORD.search(s)]
    lengths = lengths or [0]
    return {
        **parsed_features,
        "punctuation": [text.count(c) / n for c in ",;:!?-()\""],
        "sentence_length": [np.mean(lengths), np.std(lengths), len(lengths), n],
        "lexical_diversity": [len(counts) / n, np.mean([len(w) for w in tokens] or [0])],
        "syntax_proxy": [text.count(c) / n for c in ("(", ")", ";", ":")] +
                        [len(re.findall(pattern, text, re.I)) / n for pattern in (
                         r"\b(?:because|although|unless|while|whereas|which|who)\b",
                         r"\b(?:was|were|is|are|been|be)\s+\w+(?:ed|en)\b",
                         r"\b(?:and|or|but|nor|yet)\b", r"\b\w+ly\b")],
        "function_frequency": [counts[w] / n for w in sorted(ENGLISH_STOP_WORDS)],
    }
