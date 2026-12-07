import csv
import json

import pytest

from neutralization.data.loader import (
    Pair,
    leave_pair_of_authors_out_folds,
    load_train_dev_pairs,
)

COHORT_FIELDS = ["row_id", "author", "narrative_name", "split"]


def _write_inputs(tmp_path, cohort_rows, corpus_rows):
    cohort = tmp_path / "cohort.csv"
    with cohort.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COHORT_FIELDS)
        writer.writeheader()
        writer.writerows(cohort_rows)
    corpus = tmp_path / "corpus.jsonl"
    corpus.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in corpus_rows) + "\n",
        encoding="utf-8",
    )
    return cohort, corpus


def test_loader_excludes_test_rows_and_reports_missing_rewrites(tmp_path):
    cohort, corpus = _write_inputs(
        tmp_path,
        cohort_rows=[
            {"row_id": "a1", "author": "A", "narrative_name": "Left-wing", "split": "train"},
            {"row_id": "b1", "author": "B", "narrative_name": "Right-wing", "split": "train"},
            {"row_id": "c1", "author": "C", "narrative_name": "Left-wing", "split": "train"},
            {"row_id": "v1", "author": "D", "narrative_name": "Right-wing", "split": "val"},
            {"row_id": "t1", "author": "E", "narrative_name": "Left-wing", "split": "test"},
        ],
        corpus_rows=[
            {"source_id": "a1", "split": "train", "source": "s-a1", "rewrite": "r-a1"},
            {"source_id": "b1", "split": "train", "source": "s-b1", "rewrite": "r-b1"},
            {"source_id": "v1", "split": "val", "source": "s-v1", "rewrite": "r-v1"},
            {"source_id": "t1", "split": "test", "source": "s-t1", "rewrite": "r-t1"},
        ],
    )
    pairs, audit = load_train_dev_pairs(cohort, corpus)

    assert {p.row_id for p in pairs} == {"a1", "b1", "v1"}
    assert all(p.split in {"train", "val"} for p in pairs)
    assert audit.excluded_cohort_rows == [
        {"row_id": "c1", "split": "train", "reason": "no_rewrite_in_corpus"}
    ]
    assert audit.split_counts == {"train": 2, "val": 1}


def test_loader_raises_on_split_mismatch(tmp_path):
    cohort, corpus = _write_inputs(
        tmp_path,
        cohort_rows=[{"row_id": "a1", "author": "A", "narrative_name": "Left-wing", "split": "train"}],
        corpus_rows=[{"source_id": "a1", "split": "val", "source": "s", "rewrite": "r"}],
    )
    with pytest.raises(ValueError, match="Split mismatch"):
        load_train_dev_pairs(cohort, corpus)


def _pair(row_id, author, label):
    return Pair(row_id, author, label, "train", "s", "r")


def test_pair_folds_hold_out_both_labels_and_never_share_authors():
    pairs = [
        _pair("1", "A", "Left-wing"),
        _pair("2", "B", "Left-wing"),
        _pair("3", "C", "Right-wing"),
        _pair("4", "D", "Right-wing"),
        _pair("5", "E", "Right-wing"),
    ]
    folds = leave_pair_of_authors_out_folds(pairs)

    assert folds, "expected at least one fold"
    for fit, held in folds:
        fit_authors = {p.author for p in fit}
        held_authors = {p.author for p in held}
        assert not fit_authors & held_authors
        assert len(held_authors) == 2
        assert {p.label for p in held} == {"Left-wing", "Right-wing"}
        assert {p.label for p in fit} == {"Left-wing", "Right-wing"}


def test_pair_folds_accept_author_with_mixed_labels():
    pairs = [
        _pair("1", "A", "Left-wing"),
        _pair("2", "A", "Right-wing"),
        _pair("3", "B", "Left-wing"),
        _pair("4", "C", "Right-wing"),
        _pair("5", "D", "Left-wing"),
        _pair("6", "D", "Right-wing"),
    ]
    folds = leave_pair_of_authors_out_folds(pairs)
    assert folds
    for fit, held in folds:
        assert not {p.author for p in fit} & {p.author for p in held}
