"""Synthetic-only tests for the controlled-pair sensitivity estimator."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

MODULE_PATH = Path(__file__).parents[1] / "experiments/algorithm_selection/analyze_controlled_role_sensitivity.py"
SPEC = importlib.util.spec_from_file_location("controlled_role_sensitivity", MODULE_PATH)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def _pairs() -> tuple[list[dict], dict[str, str]]:
    conditions = ["style_only"] * 8 + ["narrative_only"] * 7 + ["carrier_only"] * 7 + ["joint_style_narrative"] * 7
    pairs = []
    source_author = {}
    for index, condition in enumerate(conditions):
        source = f"synthetic-source-{index % 4}"
        author = "author-a" if index % 4 in (0, 1, 2) else "author-b"
        source_author[source] = author
        original = {name: float(index % 3) for name in MODULE.FEATURES}
        variant = dict(original)
        if index % 2:
            variant["token_count"] += 1
        pair = {
            "blind_id": source,
            "unit_id": f"synthetic-unit-{index}",
            "condition": condition,
            "source_features": original,
            "variant_features": variant,
            "self_review": {
                "clean_control_gate": "pass" if index < 27 else "excluded_integrity",
                "dimension_findings": {"style": "preserved", "narrative_content": "preserved", "carrier": "preserved"},
            },
        }
        pairs.append(pair)
    return pairs, source_author


def test_analyze_reports_author_balanced_sensitivity_and_screen_failures() -> None:
    pairs, source_author = _pairs()
    result = MODULE.analyze(pairs, source_author)
    assert result["data_scope"]["source_count"] == 4
    assert result["provisional_screen"]["counts"] == {"pass": 27, "excluded_integrity": 2}
    assert result["conditions"]["style_only"]["n_planned_pairs"] == 8
    feature = result["conditions"]["style_only"]["features"]["token_count"]
    assert feature["n_ai_screen_pass_pairs"] == 8
    assert feature["n_ai_screen_pass_authors"] == 2
    assert feature["mean_author_balanced_absolute_delta_over_pilot_scale"] is not None
    assert result["historical_formula_score_alignment"]["N_scores_joinable_to_pilot_feature_source_pairs"] is False


def test_zero_original_variance_stays_unavailable_not_zero() -> None:
    pairs, source_author = _pairs()
    for row in pairs:
        row["source_features"]["token_count"] = 1.0
        row["variant_features"]["token_count"] = 1.0
    result = MODULE.analyze(pairs, source_author)
    metric = result["conditions"]["style_only"]["features"]["token_count"]
    assert metric["mean_author_balanced_absolute_delta_over_pilot_scale"] is None
    assert metric["normalized_values_unavailable_due_to_zero_or_missing_scale"] == 8


def test_non_train_split_is_rejected() -> None:
    pairs, source_author = _pairs()
    pairs[0]["split"] = "test"
    with pytest.raises(ValueError, match="Only Train"):
        MODULE.analyze(pairs, source_author)
