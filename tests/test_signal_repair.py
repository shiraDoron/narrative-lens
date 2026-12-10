"""Focused checks for score normalization and conservative signal repair."""

from types import SimpleNamespace

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

from experiments.algorithm_selection.run_signal_repair import (
    Candidate,
    fast_structural_association,
    factors,
    fractional_signal,
    learned_weights,
    make_partition,
    normalized_components,
)
from neutralization.noise_detection.contextual_noise import (
    COMPONENTS,
    span_feature_importance,
    structural_association,
)
from neutralization.semantic_protection.selective import Span


def test_normalization_defines_ties_and_constant_components():
    components = {name: np.array([0.0, 0.0, 1.0, 2.0]) for name in COMPONENTS}
    components["structure"] = np.ones(4) * 0.2
    rank, _ = normalized_components(components, "rank")
    minmax, constant = normalized_components(components, "minmax")
    np.testing.assert_allclose(rank["pair"], [0.375, 0.375, 0.75, 1.0])
    np.testing.assert_allclose(rank["structure"], [0.625] * 4)
    np.testing.assert_allclose(minmax["pair"], [0, 0, 0.5, 1])
    np.testing.assert_array_equal(minmax["structure"], np.zeros(4))
    assert constant == ["structure"]


def test_cached_structure_matches_existing_formula_and_tied_ranks():
    rng = np.random.default_rng(42)
    presence = rng.integers(0, 2, size=(31, 120))
    presence[:, 0] = 1
    presence[:, 1] = 0
    presence[:, 2] = presence[:, 3]
    fields = rng.integers(0, 2, size=(31, 8))
    fields[:, 0] = 0
    old = structural_association(presence, fields)
    new = fast_structural_association(presence, fields)
    np.testing.assert_array_equal(new, old)
    np.testing.assert_array_equal(
        normalized_components({name: new for name in COMPONENTS}, "rank")[0]["structure"],
        normalized_components({name: old for name in COMPONENTS}, "rank")[0]["structure"],
    )


def test_fractional_signal_keeps_binary_protection_and_unknown():
    texts = ["alpha beta alpha beta", "alpha beta"]
    vectorizer = TfidfVectorizer(ngram_range=(1, 2), min_df=1).fit(texts)
    signal = span_feature_importance(
        vectorizer, texts, [[Span(0, 5, "alpha")], None]
    )
    soft = fractional_signal(vectorizer, signal)
    assert soft[0, vectorizer.vocabulary_["alpha beta"]] == 0.5
    assert np.isnan(soft[1]).all()
    importance = np.nan_to_num(signal, nan=1.0)
    shape = signal.shape
    components = {name: np.full(shape[1], 0.5) for name in COMPONENTS}
    part = {
        "state": SimpleNamespace(X=np.ones(shape), reliability=np.ones(shape[1])),
        "held_x": np.ones(shape), "components": {"raw": components},
        "importance_fit": importance, "importance_held": importance,
        "fractional_fit": soft, "fractional_held": soft,
        "carrier_fit": np.zeros(shape), "carrier_held": np.zeros(shape),
    }
    fit, held = factors(part, Candidate("fractional_signal", "balanced", 1, 1))
    assert fit[0, vectorizer.vocabulary_["alpha beta"]] == 1.5
    assert np.all(fit[0, importance[0] == 1] >= 1)
    np.testing.assert_array_equal(held[1], np.ones(shape[1]))


def test_learned_weights_use_fit_only_harm_and_account_for_constant_components(monkeypatch):
    state = SimpleNamespace(X=np.ones((4, 4)), y=np.array([0, 0, 1, 1]))
    coefficients = np.array([[1, 2, 3, 4]] * 2 + [[-1, -2, -3, -4]] * 2)
    monkeypatch.setattr(
        "experiments.algorithm_selection.run_signal_repair._leave_one_author_out",
        lambda X, y, authors, seed: (np.zeros(len(y)), coefficients, np.ones((1, 4))),
    )
    components = {name: np.arange(4, dtype=float) / 3 for name in COMPONENTS}
    components["structure"] = np.ones(4)
    weights, undefined = learned_weights(state, components, np.zeros_like(state.X), np.arange(4), 7)
    assert undefined == 1
    assert weights["pair"] > weights["structure"]
    assert np.isclose(sum(weights.values()), 1)
    assert all(value > 0 for value in weights.values())


def test_held_labels_do_not_change_learned_scores_or_weights(monkeypatch):
    module = "experiments.algorithm_selection.run_signal_repair."
    fit = [SimpleNamespace(pair=SimpleNamespace(author="fit", row_id="fit"), mask=np.array([1]))]
    held = [SimpleNamespace(pair=SimpleNamespace(author="held", row_id="held"), mask=np.array([0]))]
    fit_set = SimpleNamespace(original=["fit text"], authors=np.array(["fit"]))
    held_set = SimpleNamespace(original=["held text"], y=np.array([0]))
    x = np.ones((4, 4))
    vectorizer = SimpleNamespace(vocabulary_={"aa": 0, "bb": 1, "cc": 2, "dd": 3},
                                 transform=lambda _: SimpleNamespace(toarray=lambda: np.ones((1, 4))))
    components = {name: np.arange(4, dtype=float) / 3 for name in COMPONENTS}
    state = SimpleNamespace(X=x, y=np.array([0, 0, 1, 1]), vectorizer=vectorizer,
                            reliability=np.ones(4), components=components)
    monkeypatch.setattr(module + "_text_set", lambda rows: fit_set if rows is fit else held_set)
    monkeypatch.setattr(module + "build_state", lambda rows, seed: state)
    monkeypatch.setattr(module + "fast_structural_association", lambda x, masks: components["structure"])
    monkeypatch.setattr(module + "evidence_importance",
                        lambda vectorizer, texts, annotations: np.zeros((len(texts), 4)))
    monkeypatch.setattr(module + "role_matrices",
                        lambda vectorizer, rows, annotations, roles:
                        (np.zeros((len(rows), 4)), np.zeros((len(rows), 4))))
    monkeypatch.setattr(module + "_leave_one_author_out",
                        lambda X, y, authors, seed:
                        (np.zeros(4), np.array([[1, 2, 3, 4]] * 2 + [[-1, -2, -3, -4]] * 2),
                         np.ones((1, 4))))
    before = make_partition(fit, held, {"fit": {}, "held": {}}, {}, 7)
    held_set.y = np.array([1])
    after = make_partition(fit, held, {"fit": {}, "held": {}}, {}, 7)
    assert before["weights_raw"] == after["weights_raw"]
    assert before["weights_rank"] == after["weights_rank"]
    for mode in before["components"]:
        for name in COMPONENTS:
            np.testing.assert_array_equal(before["components"][mode][name],
                                          after["components"][mode][name])
