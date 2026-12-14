"""Synthetic safeguards for the aggregate-only historical pair audit."""

from __future__ import annotations

import pytest

from experiments.algorithm_selection.audit_formula_pair_component import summarize


def _rows(split: str = "train") -> list[dict[str, str]]:
    return [
        {"pair_id": "synthetic-1", "split": split, "original": "amber river flows", "few_shot": "amber stream flows"},
        {"pair_id": "synthetic-2", "split": split, "original": "amber river rises", "few_shot": "amber stream rises"},
        {"pair_id": "synthetic-3", "split": split, "original": "amber river bends", "few_shot": "amber stream bends"},
    ]


def test_pair_component_is_aggregate_and_bounded() -> None:
    result = summarize(_rows())

    assert result["n_train_sources"] == 3
    assert result["vocabulary_feature_count"] > 0
    assert 0 <= result["raw_pair_sensitivity_min"] <= result["raw_pair_sensitivity_max"] <= 1
    assert "pair_id" not in result
    assert "feature_values" not in result


def test_non_train_rows_are_rejected() -> None:
    with pytest.raises(ValueError, match="Train"):
        summarize(_rows("development"))


def test_duplicate_pair_ids_are_rejected() -> None:
    rows = _rows()
    rows[1]["pair_id"] = rows[0]["pair_id"]
    with pytest.raises(ValueError, match="unique"):
        summarize(rows)
