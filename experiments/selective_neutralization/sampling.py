"""Freeze a reproducible 20-source pilot without looking at outcomes or text."""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from collections.abc import Sequence


def _rank(kind: str, *parts: str) -> str:
    payload = json.dumps(["EXP-SEL-TRAIN-020", 20261207, kind, *parts], ensure_ascii=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def select_train_pilot(records: Sequence[tuple[str, str]]) -> list[str]:
    """Return private source IDs after a stable author-balanced selection."""
    if len(records) != 96 or len({source for source, _ in records}) != 96:
        raise ValueError("Expected 96 unique Train source IDs")
    if any(not source or not author for source, author in records):
        raise ValueError("Source IDs and author groups must be nonempty")
    authors: dict[str, list[str]] = defaultdict(list)
    for source, author in records:
        authors[author].append(source)
    if len(authors) != 9 or any(len(sources) < 2 for sources in authors.values()):
        raise ValueError("Expected nine Train authors with at least two sources each")
    ordered_authors = sorted(authors, key=lambda author: (_rank("author", author), author))
    for author in ordered_authors:
        authors[author].sort(key=lambda source: (_rank("source", author, source), source))
    chosen: list[str] = []
    round_index = 0
    while len(chosen) < 20:
        for author in ordered_authors:
            if round_index < len(authors[author]):
                chosen.append(authors[author][round_index])
                if len(chosen) == 20:
                    break
        round_index += 1
    return chosen
