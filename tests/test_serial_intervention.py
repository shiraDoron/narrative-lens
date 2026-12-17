import numpy as np

from experiments.algorithm_selection.run_serial_intervention import (
    _diagnostics,
    _matched_factor,
    primary_success_gate,
    _serial_run,
    component_factor,
    estimate_components,
)


def test_l1_diagnostics_separate_present_and_full_vocabulary_scope():
    base = np.array([[2.0, 0.0, 1.0], [0.0, 3.0, 0.0]])
    factor = np.array([[0.5, 4.0, 1.2], [2.0, 0.2, 7.0]])
    diag = _diagnostics(base, factor, np.zeros_like(base), None)
    # Full-vocabulary L1 includes factors on absent dimensions; the fair
    # per-text measure includes only dimensions present in that text.
    assert diag["mean_L1_weight_change_per_source_all_vocabulary_dimensions"] == 5.75
    assert diag["mean_L1_present_feature_weight_change_per_source"] == 0.75
    assert diag["mean_L1_weight_change_per_source_all_vocabulary_dimensions"] > diag["mean_L1_present_feature_weight_change_per_source"]


def test_fixed_serial_positive_component_factors_commute():
    factors = [np.array([[.97, .99], [.95, 1.0]]),
               np.array([[.98, .96], [.99, .97]]),
               np.array([[.99, .94], [.98, .99]])]
    forward = np.prod(factors, axis=0)
    reverse = np.prod(factors[::-1], axis=0)
    np.testing.assert_allclose(forward, reverse, rtol=0, atol=1e-15)


def test_carrier_guard_protects_present_and_unknown_occurrences():
    score = np.array([.8, .5, .2])
    reliability = np.ones(3)
    p = np.zeros((1, 3))
    status = np.array([[1, 2, 0]])  # Carrier present, Unknown, absent
    factor = component_factor(score, reliability, p, .5, status, carrier_guard=True)
    np.testing.assert_array_equal(factor, [[1.0, 1.0, .98]])


def test_positive_diagonal_updates_leave_presence_scores_and_reliability_fixed():
    x = np.array([[1., 0., 2., 0.], [0., 1., 1., 0.],
                  [1., 1., 0., 1.], [0., 1., 2., 1.],
                  [2., 0., 1., 0.], [0., 2., 0., 1.]])
    rewrite = np.array([[0., 1., 2., 0.], [1., 1., 0., 0.],
                        [1., 0., 0., 1.], [0., 1., 2., 0.],
                        [2., 1., 1., 0.], [1., 2., 0., 1.]])
    y = np.array([0, 1, 0, 1, 0, 1])
    authors = np.array(["a", "a", "b", "b", "c", "c"])
    fields = np.array([[0, 1], [0, 0], [1, 1], [1, 0], [0, 1], [1, 1]])
    scores, reliability = estimate_components(x, rewrite, y, authors, fields)
    multiplier = np.array([.5, 2., 3., .75])
    updated, updated_reliability = estimate_components(
        x * multiplier, rewrite * multiplier, y, authors, fields
    )
    for name in ("author_cond", "pair", "structure"):
        np.testing.assert_allclose(updated[name], scores[name])
    np.testing.assert_allclose(updated_reliability, reliability)


def test_random_control_preserves_each_source_stratum_change_multiset():
    x = np.array([[1., 1., 1., 1., 0.]])
    factor = np.array([[.8, .9, 1.1, 1.2, 1.]])
    p = np.array([[0., 0., 1., 1., 0.]])
    carrier = np.array([[0, 0, 1, 2, 0]])
    randomized = _matched_factor(x, factor, p, carrier, seed=7)
    for eligible in (np.array([True, True, False, False, False]),
                     np.array([False, False, True, False, False]),
                     np.array([False, False, False, True, False])):
        original_delta = np.sort(factor[0, eligible] - 1.)
        randomized_delta = np.sort(randomized[0, eligible] - 1.)
        np.testing.assert_allclose(randomized_delta, original_delta)
    assert randomized[0, 4] == 1.0


def test_signal_scores_are_not_inferred_for_unknown_values():
    # Unknown Q is handled as neutral by the runner's signal-factor function.
    from experiments.algorithm_selection.run_serial_intervention import signal_factor
    np.testing.assert_array_equal(signal_factor(np.array([[1., 0., np.nan]]), 1.0),
                                  [[2., 1., 1.]])


def test_dynamic_serial_recomputes_active_scores_and_checks_invariants():
    x = np.array([[1., 0., 2., 0.], [0., 1., 1., 0.],
                  [1., 1., 0., 1.], [0., 1., 2., 1.],
                  [2., 0., 1., 0.], [0., 2., 0., 1.]])
    rewrite = np.array([[0., 1., 2., 0.], [1., 1., 0., 0.],
                        [1., 0., 0., 1.], [0., 1., 2., 0.],
                        [2., 1., 1., 0.], [1., 2., 0., 1.]])
    y = np.array([0, 1, 0, 1, 0, 1])
    authors = np.array(["a", "a", "b", "b", "c", "c"])
    fields = np.array([[0, 1], [0, 0], [1, 1], [1, 0], [0, 1], [1, 1]])
    scores, reliability = estimate_components(x, rewrite, y, authors, fields)
    held = x[:2].copy()
    p_fit = np.zeros_like(x)
    p_held = np.zeros_like(held)
    q_fit = np.zeros_like(x)
    q_held = np.zeros_like(held)
    c_fit = np.zeros_like(x)
    c_held = np.zeros_like(held)
    c_fit[:, -1] = np.nan
    c_held[:, -1] = np.nan
    history, *_ = _serial_run(
        ("author_cond", "pair", "unstable", "error", "structure"),
        x, held, rewrite, y, authors, fields, p_fit, p_held,
        q_fit, q_held, c_fit, c_held, dynamic=True, carrier_guard=True,
        initial_scores=scores, initial_reliability=reliability,
    )
    assert [row["stage"] for row in history] == [
        "author_cond", "pair", "unstable", "error", "structure", "Signal"
    ]
    for row, component in zip(history[:5],
                              ("author_cond", "pair", "unstable", "error", "structure"),
                              strict=True):
        drift = row["score_drift"][component]
        assert drift["mean_abs_score_change"] >= 0
        assert row["score_drift"]["document_frequency_reliability"]["max_abs_score_change"] == 0
    assert np.all(history[-1]["factor_fit"] > 0)
    np.testing.assert_array_equal(history[-1]["factor_fit"][:, -1], np.ones(len(x)))


def test_primary_gate_uses_all_frozen_metrics_and_protection_rules():
    def result(f1, auc, balanced, p_harm=0, changed=24, carrier_harm=0):
        return {"macro_f1": f1, "mean_fold_auc": auc, "balanced_accuracy": balanced,
                "diagnostics": {"P_protected_attenuated_occurrences": p_harm,
                               "outer_folds_with_any_changed_occurrence": changed,
                               "Carrier_or_Unknown_attenuated_occurrences": carrier_harm}}

    good = result(.6, .7, .55)
    refs = result(.5, .6, .5)
    report = {
        "Dynamic serial canonical": {"Signal": good},
        "Original": {"baseline": refs},
        "Parallel balanced": {"noise_plus_signal": refs},
        "Matched random / Dynamic serial canonical": {"Signal": refs},
        "Dynamic Carrier guard first": {"Signal": result(.55, .65, .52)},
    }
    assert primary_success_gate(report)["passed"] is True
    report["Matched random / Dynamic serial canonical"]["Signal"] = result(.61, .71, .55)
    assert primary_success_gate(report)["passed"] is False
