from __future__ import annotations

import pytest

from experiments.algorithm_selection.build_controlled_role_pairs import (
    surface_features,
    validate_inputs,
)


def test_surface_features_are_descriptive_and_count_tokens() -> None:
    result = surface_features("We cannot agree. We disagree!")
    assert result["token_count"] == 5
    assert result["sentence_count"] == 2
    assert result["contraction_count"] == 0
    assert result["type_token_ratio"] == 0.8


def test_validate_inputs_requires_exact_29_unit_coverage() -> None:
    bundle = {"sources": [{"blind_id": "blind-1", "units": []}]}
    plan = {
        "schema_version": "controlled-pairs-ai-pilot-v1",
        "pairs": [],
        "conditions": {
            "style_only": 8,
            "narrative_only": 7,
            "carrier_only": 7,
            "joint_style_narrative": 7,
        },
    }
    with pytest.raises(ValueError, match="29 frozen pilot units"):
        validate_inputs(bundle, plan)
