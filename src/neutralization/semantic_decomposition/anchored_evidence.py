"""Conservative, extractive evidence candidates with exact source offsets.

This is a lexical screening prototype, not a semantic parser. It never creates
content: each accepted evidence span is an unmodified sentence from the source.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any

_SPLIT = re.compile(r"(?<=[.!?])(?P<close>[\"'\u201d\u2019)]*)\s+(?=[A-Z0-9])|\n+")
_CUES: dict[str, re.Pattern[str]] = {
    "stance": re.compile(r"\b(?:support|oppose|reject|endorse|disagree|agree|argue|believe|contend|urge|demand|call for)\b", re.I),
    "attribution": re.compile(r"\b(?:according to|said|says|stated|argued|claimed|reported|wrote|warned|denied|noted)\b", re.I),
    "negation": re.compile(r"\b(?:not|no|never|neither|nor|without|cannot|n't)\b", re.I),
    "modality": re.compile(r"\b(?:may|might|could|must|should|would|possibly|perhaps|likely|allegedly)\b", re.I),
    "causality": re.compile(r"\b(?:because|therefore|thus|due to|caused?|led to|resulted? in|as a result)\b", re.I),
    "values": re.compile(r"\b(?:rights?|justice|liberty|freedom|fair(?:ness)?|equality|equal|democracy|moral|ethical)\b", re.I),
    "responsibility": re.compile(r"\b(?:responsib\w*|accountab\w*|blame|fault|duty|obligat\w*)\b", re.I),
    "legitimacy": re.compile(r"\b(?:legitimate|illegitimate|lawful|unlawful|constitutional|illegal|justified|unjustified)\b", re.I),
    "numbers": re.compile(r"(?<![\w.])\d+(?:[.,]\d+)*(?:\s*%)?(?!\w)"),
    "quotes": re.compile(r"""(?:"[^"\n]+"|\u201c[^\u201d\n]+\u201d|\u2018[^\u2019\n]+\u2019)"""),
}


def _sentences(text: str) -> Iterable[tuple[int, int]]:
    start = 0
    for match in _SPLIT.finditer(text):
        left = start
        closing_quote = match.group("close") or ""
        right = match.start() + len(closing_quote)
        while left < right and text[left].isspace():
            left += 1
        while right > left and text[right - 1].isspace():
            right -= 1
        if left < right:
            yield left, right
        start = match.end()
    left, right = start, len(text)
    while left < right and text[left].isspace():
        left += 1
    while right > left and text[right - 1].isspace():
        right -= 1
    if left < right:
        yield left, right


def extract_anchored_evidence(text: str) -> dict[str, Any]:
    """Keep exact sentences containing a narrative, attribution, polarity or numeric cue."""
    anchors: list[dict[str, Any]] = []
    claims: list[dict[str, Any]] = []
    for start, end in _sentences(text):
        sentence = text[start:end]
        matches = {name: [m.group(0) for m in pattern.finditer(sentence)]
                   for name, pattern in _CUES.items()}
        hits = [name for name, values in matches.items() if values]
        if not hits:
            continue
        anchor = {"start": start, "end": end, "text": sentence, "cues": hits}
        anchors.append(anchor)
        claims.append({
            "evidence": sentence,
            "owner_role": "attributed_voice" if matches["attribution"] else "author_voice_candidate",
            "attribution": bool(matches["attribution"]),
            "author_stance": "explicit_position_candidate" if matches["stance"] else "asserts_or_describes",
            "negated": bool(matches["negation"]),
            "uncertainty": bool(matches["modality"]),
            "quoted": bool(matches["quotes"]),
            "number_claim": bool(matches["numbers"]),
            "values": matches["values"],
            "responsibility": matches["responsibility"],
            "causal": matches["causality"],
            "legitimacy": matches["legitimacy"],
            "modality": matches["modality"],
        })
    return {"claims": claims, "anchors": anchors, "abstain": not bool(anchors)}


def evidence_text(representation: dict[str, Any]) -> str:
    """Return only source-anchored sentences, preserving their wording and order."""
    return " ".join(anchor["text"] for anchor in representation["anchors"])
