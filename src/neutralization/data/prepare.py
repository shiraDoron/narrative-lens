"""One-time preparation of a Train/Dev-only corpus file.

The combined historical corpus contains Test records. This module reads it once,
keeps only ``train`` and ``val`` records, and writes them to a separate local
directory together with a manifest. The manifest contains counts and SHA-256
digests only, never text. Downstream code loads the derived file and never
touches the combined corpus.

Note: this step itself parses every line of the combined corpus, so the Test
records are read once here. They are discarded immediately and never stored.
"""

from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

ALLOWED_SPLITS = frozenset({"train", "val"})
DERIVED_CORPUS_NAME = "corpus_train_dev.jsonl"
DERIVED_COHORT_NAME = "cohort_train_dev.csv"
MANIFEST_NAME = "manifest.json"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def prepare_train_dev_corpus(
    corpus_path: Path,
    cohort_path: Path,
    output_dir: Path,
) -> dict[str, Any]:
    """Write Train/Dev-only corpus and cohort files plus a manifest.

    Args:
        corpus_path: Combined corpus JSONL (contains Test records).
        cohort_path: Analysis cohort CSV (contains Test rows, which are dropped).
        output_dir: Destination directory, typically under ``local/``.

    Returns:
        The manifest dictionary that was written to ``manifest.json``.

    Raises:
        ValueError: If a corpus record lacks a ``split`` field.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    corpus_out = output_dir / DERIVED_CORPUS_NAME
    cohort_out = output_dir / DERIVED_COHORT_NAME

    kept_splits: Counter[str] = Counter()
    dropped_splits: Counter[str] = Counter()
    with corpus_path.open("r", encoding="utf-8") as src, corpus_out.open(
        "w", encoding="utf-8", newline="\n"
    ) as dst:
        for line in src:
            if not line.strip():
                continue
            record = json.loads(line)
            split = record.get("split")
            if split is None:
                raise ValueError("Corpus record without a split field")
            if split not in ALLOWED_SPLITS:
                dropped_splits[split] += 1
                continue
            kept_splits[split] += 1
            dst.write(json.dumps(record, ensure_ascii=False) + "\n")

    cohort_kept = 0
    cohort_dropped = 0
    with cohort_path.open("r", encoding="utf-8", newline="") as src, cohort_out.open(
        "w", encoding="utf-8", newline=""
    ) as dst:
        reader = csv.DictReader(src)
        writer = csv.DictWriter(dst, fieldnames=reader.fieldnames or [])
        writer.writeheader()
        for row in reader:
            if row.get("split") in ALLOWED_SPLITS:
                writer.writerow(row)
                cohort_kept += 1
            else:
                cohort_dropped += 1

    manifest: dict[str, Any] = {
        "corpus_records_kept": dict(kept_splits),
        "corpus_records_dropped_by_split": dict(dropped_splits),
        "cohort_rows_kept": cohort_kept,
        "cohort_rows_dropped": cohort_dropped,
        "derived_corpus_sha256": _sha256(corpus_out),
        "derived_cohort_sha256": _sha256(cohort_out),
        "source_corpus_sha256": _sha256(corpus_path),
    }
    (output_dir / MANIFEST_NAME).write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return manifest
