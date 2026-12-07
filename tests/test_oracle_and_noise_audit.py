"""Unit tests for the Oracle and noise-component diagnostics (synthetic inputs only)."""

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


oracle = _load("diagnose_oracle_neutralization")
components = _load("diagnose_noise_components")


def test_min_removals_fixes_wrong_row_at_first_sufficient_removal():
    gains = np.array([0.6, 0.6, 0.6])
    order = np.array([0, 1, 2])
    assert oracle._min_removals(-1.0, order, gains) == 2


def test_min_removals_returns_none_when_no_removal_flips_decision():
    gains = np.array([0.1, 0.1])
    assert oracle._min_removals(-1.0, np.array([0, 1]), gains) is None


def test_row_net_counts_fixed_wrong_rows_and_damaged_correct_rows():
    k = np.array([3.0, 3.0, 9.0, 3.0])
    wrong = np.array([True, False, True, False])
    valid = np.ones(4, dtype=bool)
    net = oracle._row_net(k, wrong, valid, budget=5)
    assert net.tolist() == [1.0, -1.0, 0.0, -1.0]


def test_author_bootstrap_needs_at_least_two_authors():
    k = np.array([1.0, 1.0, 1.0])
    wrong = np.array([True, True, True])
    valid = np.ones(3, dtype=bool)
    authors = np.array(["a", "a", "a"])
    assert oracle._author_bootstrap_diff(k, k, wrong, valid, authors, budget=5) is None


def test_author_bootstrap_point_estimate_matches_row_difference():
    k_a = np.array([1.0, np.nan, 1.0, np.nan])
    k_b = np.array([np.nan, np.nan, 1.0, np.nan])
    wrong = np.array([True, True, True, True])
    valid = np.ones(4, dtype=bool)
    authors = np.array(["a", "a", "b", "b"])
    result = oracle._author_bootstrap_diff(k_a, k_b, wrong, valid, authors, budget=5, n_boot=50)
    assert result is not None
    assert result["point"] == 1.0


def test_harm_target_is_positive_when_removal_helps_true_label():
    # Row 0 (label 1, s=+1): feature 0 pushes margin up, so removing it hurts (negative contribution).
    # Row 1 (label 0, s=-1): feature 0 pushes margin up for the wrong class, so removing it helps (positive).
    X = np.array([[1.0, 1.0], [1.0, 0.0]])
    y = np.array([1, 0])
    coef = np.array([[1.0, 1.0], [1.0, 1.0]])
    valid = np.ones(2, dtype=bool)
    target, df = components.harm_target(X, y, coef, valid)
    assert df.tolist() == [2.0, 1.0]
    assert target[0] == 0.0
    assert target[1] == -1.0
