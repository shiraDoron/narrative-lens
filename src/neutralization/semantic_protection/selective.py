"""Local edit proposals gated by source evidence and independent review.

The caller supplies evidence and review judgments. Neither cue detection nor a
positive automated review establishes that narrative meaning is preserved.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from enum import Enum


class Facet(str, Enum):
    FACTS = "facts"
    STANCE = "stance"
    ENTITIES = "entities"
    ATTRIBUTION = "attribution"
    VALUES = "values"
    RESPONSIBILITY = "responsibility"
    CAUSALITY = "causality"
    NUMBERS = "numbers"
    NEGATION = "negation"
    MODALITY = "modality"
    INTENSITY = "intensity"
    IRONY = "irony"


class EvidenceStatus(str, Enum):
    PRESENT = "present"
    ABSENT = "absent"
    UNKNOWN = "unknown"
    UNREVIEWED = "unreviewed"


class Judgment(str, Enum):
    PRESERVED = "preserved"
    CHANGED = "changed"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class Span:
    start: int
    end: int
    text: str


@dataclass(frozen=True)
class Evidence:
    status: EvidenceStatus
    spans: tuple[Span, ...] = ()


@dataclass(frozen=True)
class Candidate:
    span: Span
    replacement: str
    kind: str


@dataclass(frozen=True)
class Decision:
    candidate: Candidate
    accepted: bool
    reason: str


@dataclass(frozen=True)
class Outcome:
    text: str
    decisions: tuple[Decision, ...]


Reviewer = Callable[[str, str, Mapping[Facet, Evidence]], Mapping[Facet, Judgment]]
CandidateGate = Callable[[Candidate], bool]

_OPENING = re.compile(r"^(?:well|actually|basically),[ \t]+", re.IGNORECASE)
_REPETITION = re.compile(r"!{2,}|\?{2,}")


def propose(text: str) -> list[Candidate]:
    """Find possible style markers; no match is assumed to be safe noise."""
    candidates: list[Candidate] = []
    opening = _OPENING.match(text)
    if opening:
        candidates.append(Candidate(Span(*opening.span(), opening.group()), "", "opening"))
    for match in _REPETITION.finditer(text):
        candidates.append(Candidate(Span(*match.span(), match.group()), match.group()[0], "punctuation"))
    return candidates


def _validate_span(text: str, span: Span) -> None:
    if not 0 <= span.start < span.end <= len(text) or text[span.start:span.end] != span.text:
        raise ValueError("Span must match a nonempty interval in the original text")


def protected_evidence(text: str, evidence: Mapping[Facet, Evidence]) -> tuple[Span, ...] | None:
    """Validate anchored evidence; return None if any required assessment is unknown."""
    if not text:
        raise ValueError("Original text must not be empty")
    if any(not isinstance(facet, Facet) for facet in evidence):
        raise ValueError("Unknown evidence facet")
    for item in evidence.values():
        if not isinstance(item.status, EvidenceStatus):
            raise ValueError("Unknown evidence status")
        if item.status == EvidenceStatus.PRESENT and not item.spans:
            raise ValueError("Present evidence needs an anchored span")
        if item.status == EvidenceStatus.ABSENT and item.spans:
            raise ValueError("Absent evidence cannot have spans")
        for span in item.spans:
            _validate_span(text, span)
    if (
        set(evidence) != set(Facet)
        or evidence[Facet.FACTS].status != EvidenceStatus.PRESENT
        or any(item.status in (EvidenceStatus.UNKNOWN, EvidenceStatus.UNREVIEWED)
               for item in evidence.values())
    ):
        return None
    return tuple(span for item in evidence.values() for span in item.spans)


def neutralize(
    text: str,
    evidence: Mapping[Facet, Evidence],
    candidates: Sequence[Candidate],
    review: Reviewer,
    *,
    candidate_gate: CandidateGate | None = None,
) -> Outcome:
    """Gate and review cumulative local edits against the same original; abstain on uncertainty."""
    protected = protected_evidence(text, evidence)
    for candidate in candidates:
        _validate_span(text, candidate.span)
        if candidate.span.start == 0 and candidate.span.end == len(text):
            raise ValueError("A candidate cannot replace the complete text")
        if candidate.replacement == candidate.span.text:
            raise ValueError("Candidate must actually change its span")

    accepted: list[Candidate] = []
    decisions: list[Decision] = []
    for candidate in sorted(candidates, key=lambda item: (item.span.start, item.span.end)):
        span = candidate.span
        if protected is None:
            decisions.append(Decision(candidate, False, "evidence_incomplete_or_uncertain"))
            continue
        if any(span.start < item.end and item.start < span.end for item in protected):
            decisions.append(Decision(candidate, False, "protected_evidence_overlap"))
            continue
        if any(span.start < item.span.end and item.span.start < span.end for item in accepted):
            decisions.append(Decision(candidate, False, "overlapping_accepted_edit"))
            continue
        if candidate_gate is not None:
            selected = candidate_gate(candidate)
            if not isinstance(selected, bool):
                raise ValueError("Candidate gate must return a boolean")
            if not selected:
                decisions.append(Decision(candidate, False, "candidate_not_selected"))
                continue
        trial = sorted((*accepted, candidate), key=lambda item: item.span.start)
        pieces: list[str] = []
        cursor = 0
        for edit in trial:
            pieces.extend((text[cursor:edit.span.start], edit.replacement))
            cursor = edit.span.end
        edited = "".join((*pieces, text[cursor:]))
        if not edited.strip():
            decisions.append(Decision(candidate, False, "empty_result"))
            continue
        judgments = review(text, edited, evidence)
        if any(not isinstance(key, Facet) or not isinstance(value, Judgment)
               for key, value in judgments.items()):
            raise ValueError("Invalid independent review judgment")
        if set(judgments) != set(Facet) or any(
            value != Judgment.PRESERVED for value in judgments.values()
        ):
            decisions.append(Decision(candidate, False, "review_changed_or_uncertain"))
            continue
        accepted.append(candidate)
        decisions.append(Decision(candidate, True, "independent_review_preserved"))

    pieces = []
    cursor = 0
    for edit in accepted:
        pieces.extend((text[cursor:edit.span.start], edit.replacement))
        cursor = edit.span.end
    return Outcome("".join((*pieces, text[cursor:])), tuple(decisions))
