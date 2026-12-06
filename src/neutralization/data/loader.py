"""Test-free loader for the Train and Development pairs of the narrative study.

The loader never keeps Test rows. The corpus is a single combined JSONL file, so
its lines are read in sequence; a record whose split is not Train or Development
is discarded at once and never stored.
"""

from __future__ import annotations

import csv
import json
from collections import Counter
from dataclasses import dataclass, field
from itertools import combinations
from pathlib import Path
from typing import Iterable

ALLOWED_SPLITS = frozenset({"train", "val"})
LABELS = ("Left-wing", "Right-wing")


@dataclass(frozen=True)
class Pair:
    """One Original/Few-Shot pair with its label and author."""

    row_id: str
    author: str
    label: str
    split: str
    original: str
    few_shot: str


@dataclass
class LoadAudit:
    """Counts and exclusions reported alongside the loaded pairs."""

    cohort_rows_tv: int = 0
    corpus_rows_tv: int = 0
    excluded_cohort_rows: list[dict[str, str]] = field(default_factory=list)
    split_counts: dict[str, int] = field(default_factory=dict)


def _read_cohort(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def _read_corpus_tv(path: Path) -> dict[str, dict[str, str]]:
    """Return Train and Development corpus records keyed by source_id."""
    records: dict[str, dict[str, str]] = {}
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            record = json.loads(line)
            if record["split"] not in ALLOWED_SPLITS:
                continue
            records[record["source_id"]] = {
                "split": record["split"],
                "source": record["source"],
                "rewrite": record["rewrite"],
            }
    return records


def load_train_dev_pairs(cohort_path: Path, corpus_path: Path) -> tuple[list[Pair], LoadAudit]:
    """Load Train and Development pairs that have both an original and a rewrite.

    Labels and authors come from the cohort table. A cohort Train or Development
    row is kept only when the corpus holds its rewrite, because the study compares
    Original and Few-Shot texts. Rows without a rewrite are reported in the audit.
    """
    audit = LoadAudit()
    cohort = [r for r in _read_cohort(cohort_path) if r["split"] in ALLOWED_SPLITS]
    audit.cohort_rows_tv = len(cohort)
    corpus = _read_corpus_tv(corpus_path)
    audit.corpus_rows_tv = len(corpus)

    pairs: list[Pair] = []
    for row in cohort:
        row_id = row["row_id"]
        label = row["narrative_name"]
        if label not in LABELS:
            raise ValueError(f"Unexpected narrative label for {row_id}: {label!r}")
        record = corpus.get(row_id)
        if record is None:
            audit.excluded_cohort_rows.append(
                {"row_id": row_id, "split": row["split"], "reason": "no_rewrite_in_corpus"}
            )
            continue
        if record["split"] != row["split"]:
            raise ValueError(f"Split mismatch for {row_id}: cohort={row['split']} corpus={record['split']}")
        pairs.append(
            Pair(
                row_id=row_id,
                author=row["author"],
                label=label,
                split=row["split"],
                original=record["source"],
                few_shot=record["rewrite"],
            )
        )
    audit.split_counts = dict(Counter(p.split for p in pairs))
    return pairs, audit


def leave_pair_of_authors_out_folds(pairs: Iterable[Pair]) -> list[tuple[list[Pair], list[Pair]]]:
    """Hold out two authors per fold, requiring both labels on each side.

    An author may carry both labels, so the held-out pair is chosen by the label
    mix of its pairs rather than by a single author label. Each fold fits on all
    other authors; no author appears on both sides of a fold.
    """
    pairs = list(pairs)
    authors = sorted({p.author for p in pairs})
    folds: list[tuple[list[Pair], list[Pair]]] = []
    for a, b in combinations(authors, 2):
        held = {a, b}
        fit = [p for p in pairs if p.author not in held]
        test = [p for p in pairs if p.author in held]
        if {p.label for p in fit} != set(LABELS) or {p.label for p in test} != set(LABELS):
            continue
        folds.append((fit, test))
    if not folds:
        raise ValueError("No author-pair folds with both labels on each side")
    return folds
