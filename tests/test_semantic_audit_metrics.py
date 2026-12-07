"""Unit tests for the semantic-protector audit metrics (synthetic inputs only)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
EXP_DIR = ROOT / "experiments" / "neutralization"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, EXP_DIR / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


audit = _load("semantic_audit_evaluate")


def test_mark_spans_covers_only_tokens_inside_span():
    text = "The state failed the workers today"
    tokens = audit.tokenize(text)
    mask, missing = audit.mark_spans(text, ["failed the workers"], tokens)
    assert [t for (t, _, _), m in zip(tokens, mask) if m] == ["failed", "the", "workers"]
    assert missing == 0


def test_mark_spans_counts_unlocated_spans():
    text = "A short text"
    _, missing = audit.mark_spans(text, ["not present"], audit.tokenize(text))
    assert missing == 1


def test_gold_mask_uses_only_requested_categories():
    text = "Stance here. Style there."
    tokens = audit.tokenize(text)
    spans = [{"text": "Stance here", "cat": "N"}, {"text": "Style there", "cat": "S"}]
    narrative = audit.gold_mask(spans, text, tokens, {"N"})
    assert narrative.sum() == 2
    assert not np.any(narrative[2:])


def test_prf_handles_empty_denominators():
    assert audit.prf({"tp": 0, "fp": 0, "fn": 0}) == {"precision": 0.0, "recall": 0.0, "f1": 0.0}


def test_protector_perfect_match_scores_one_and_random_is_lower():
    text = "Alpha beta gamma delta"
    gold = {"spans": {"X": [{"text": "beta gamma", "cat": "N"}]}}
    keys = [{"blind_id": "X", "has_representation": True, "cue_spans": ["beta gamma"]}]
    result = audit.evaluate({"X": text}, gold, keys, reps=20, seed=1)
    assert result["protector"]["f1"] == 1.0
    assert result["coverage_matched_random"]["f1"]["mean"] < 1.0
