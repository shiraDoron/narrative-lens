"""Safeguards for verified Train conversion and nested historical baselines."""

import numpy as np
import pytest

from experiments.algorithm_selection.run_nested import Source
from experiments.algorithm_selection.run_recovered_baselines import BaselineEvaluator
from neutralization.data.loader import Pair


def sources() -> list[Source]:
    result = []
    for i in range(12):
        text = f"Well the council states policy {i % 3} affects housing."
        pair = Pair(str(i), f"author{i // 2}", ("Left-wing", "Right-wing")[i % 2],
                    "train", text, text.replace("Well", "Indeed"))
        result.append(Source(pair, text, "", "", np.array([i % 2, (i // 2) % 2]), {}))
    return result


def test_baseline_scoring_is_author_disjoint_and_held_labels_are_blind() -> None:
    items = sources()
    evaluator = BaselineEvaluator(items)
    fit, held = items[:8], items[8:]
    first = evaluator.score(fit, held)
    changed = [
        Source(Pair(s.pair.row_id, s.pair.author,
                    "Left-wing" if s.pair.label == "Right-wing" else "Right-wing",
                    "train", s.pair.original, s.pair.few_shot),
               s.soft, s.ultra, s.values, s.mask, s.evidence)
        for s in held
    ]
    second = evaluator.score(fit, changed)
    for name in first:
        np.testing.assert_allclose(first[name], second[name])
    assert {"Original", "Few-Shot", "Fixed Template Soft", "V1:0.5",
            "V2:0.5", "V3:0.5", "Random V3:0.5"} <= set(first)
    with pytest.raises(ValueError, match="disjoint"):
        evaluator.score(fit, fit[:2])


def test_random_v3_preserves_total_feature_attenuation() -> None:
    items = sources()
    evaluator = BaselineEvaluator(items)
    matrices = {}
    evaluator.score(items[:8], items[8:], matrices=matrices, probe_names={"V3:0.5", "Random V3:0.5"})
    v3_fit = matrices["V3:0.5"][0]
    random_fit = matrices["Random V3:0.5"][0]
    state = evaluator.fit(tuple(sorted(s.pair.row_id for s in items[:8])))[0]
    # The control preserves the multiset of feature scales, not TF-IDF-weighted magnitude.
    present = state.X != 0
    v3_scales = np.divide(v3_fit, state.X, out=np.ones_like(state.X), where=present)
    random_scales = np.divide(random_fit, state.X, out=np.ones_like(state.X), where=present)
    # Constant features with no occurrences are not present in the fit vocabulary.
    np.testing.assert_allclose(np.sort(np.min(v3_scales, axis=0)),
                               np.sort(np.min(random_scales, axis=0)))


def test_inner_selection_pairs_random_with_selected_v3(monkeypatch) -> None:
    items = sources()
    evaluator = BaselineEvaluator(items)
    monkeypatch.setattr(evaluator, "score", lambda fit, held: {
        "Original": np.array([0.6, 0.4]), "Few-Shot": np.array([0.6, 0.4]),
        "Fixed Template Soft": np.array([0.6, 0.4]), "V1:0.0": np.array([0.6, 0.4]),
        "V2:0.0": np.array([0.6, 0.4]), "V3:0.0": np.array([0.6, 0.4]),
        "V3:0.5": np.array([0.1, 0.9]), "Random V3:0.5": np.array([0.6, 0.4]),
    })
    selected = evaluator.choose([(items[:4], items[4:6])])
    assert selected["V3"] == "V3:0.5"
    assert selected["Random V3"] == "Random V3:0.5"


def test_author_probe_aligns_sorted_fit_matrices_with_author_labels(monkeypatch) -> None:
    import experiments.algorithm_selection.run_recovered_baselines as runner

    items = list(reversed(sources()))
    evaluator = BaselineEvaluator(items)
    author_by_id = {int(source.pair.row_id): source.pair.author for source in items}

    def fake_score(fit, held, *, shared_author_probe, matrices, probe_names):
        assert shared_author_probe
        x = np.array([[int(s.pair.row_id)] for s in sorted(fit, key=lambda s: s.pair.row_id)])
        xt = np.array([[int(s.pair.row_id)] for s in held])
        matrices.update({name: (x, xt) for name in probe_names})
        return {}

    def fake_probe(x, xt, authors, held_authors):
        assert authors.tolist() == [author_by_id[int(row[0])] for row in x]
        assert held_authors.tolist() == [author_by_id[int(row[0])] for row in xt]
        return None, held_authors

    monkeypatch.setattr(evaluator, "score", fake_score)
    monkeypatch.setattr(runner, "_author_classifier", fake_probe)
    assert evaluator.author_probe(items)["status"] == "completed"


def test_diagnostics_report_fixed_weight_and_normalization(monkeypatch) -> None:
    import experiments.algorithm_selection.run_recovered_diagnostics as runner

    items = sources()
    monkeypatch.setattr(runner, "_source_folds", lambda rows: [(items[:8], items[8:])])
    result = runner.evaluate(items)
    assert result["outer_folds"] == 1
    assert result["v3_fixed_strength"] == 0.5
    assert "V3 fixed L2-renormalized" in result["classification"]
    assert "relative_effective_coefficient_l2_change" in result["coefficient_compensation"]
    assert len(result["fit_component_spearman"]) == 10
    assert items[0].pair.original not in str(result)
