"""Safety and alignment tests for the real-Train evaluation machinery."""

import json

import numpy as np
import pytest

from experiments.algorithm_selection.run_contextual import (
    TRAIN_SHA256, author_probe, choose, evaluate, load_evidence, load_verified_sources, matched_random_noise,
    split_predictions,
)
from experiments.algorithm_selection.run_nested import Source
from neutralization.data.loader import Pair
from neutralization.semantic_protection.selective import Evidence, EvidenceStatus, Facet, Span


def sources() -> list[Source]:
    result = []
    for i in range(12):
        author = f"author{i // 2}"
        label = ("Left-wing", "Right-wing")[i % 2]
        text = f"Well the council states policy {i % 3} affects housing."
        pair = Pair(str(i), author, label, "train", text, text.replace("Well", "Indeed"))
        result.append(Source(pair, "", "", "", np.array([i % 2, (i // 2) % 2]), {}))
    return result


def annotations(items: list[Source]) -> dict[str, dict[Facet, Evidence]]:
    result = {}
    for source in items:
        evidence = {facet: Evidence(EvidenceStatus.ABSENT) for facet in Facet}
        text = source.pair.original
        evidence[Facet.FACTS] = Evidence(
            EvidenceStatus.PRESENT, (Span(5, len(text), text[5:]),)
        )
        result[source.pair.row_id] = evidence
    result[items[0].pair.row_id][Facet.IRONY] = Evidence(EvidenceStatus.UNKNOWN)
    return result


def test_manifest_rejected_before_data_file_is_opened(tmp_path) -> None:
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"split": "val", "sources": 96,
                                    "train_only_output_sha256": TRAIN_SHA256}), encoding="utf-8")
    with pytest.raises(ValueError, match="frozen Train"):
        load_verified_sources(tmp_path / "must_not_be_opened", manifest)


def test_evidence_requires_exact_alignment_and_blindness(tmp_path) -> None:
    path = tmp_path / "evidence.json"
    payload = {"train_sha256": TRAIN_SHA256, "review_type": "ai",
               "blind_to_classifier_predictions": True, "sources": []}
    path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError, match="IDs"):
        load_evidence(path, sources())
    payload["blind_to_classifier_predictions"] = False
    path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError, match="without classifier"):
        load_evidence(path, sources())


def test_evidence_rejects_bad_anchor_at_load_time(tmp_path) -> None:
    items = sources()
    facets = {facet.value: {"status": "absent"} for facet in Facet}
    facets["facts"] = {"status": "present", "spans": [{"start": 0, "end": 3, "text": "bad"}]}
    payload = {"train_sha256": TRAIN_SHA256, "review_type": "ai",
               "blind_to_classifier_predictions": True,
               "sources": [{"pair_id": items[0].pair.row_id, "facets": facets}]}
    path = tmp_path / "evidence.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError, match="Span"):
        load_evidence(path, items)


def test_random_matches_only_present_unprotected_features() -> None:
    x = np.array([[1., 1., 1., 0.], [1., 1., 0., 0.]])
    importance = np.array([[0., 0., 1., 0.], [1., 1., 1., 1.]])
    noise = np.array([[0.2, 0.7, 0., 0.5], [0., 0., 0., 0.]])
    random = matched_random_noise(noise, importance, x)
    np.testing.assert_allclose(random.sum(axis=1), (noise * (x != 0)).sum(axis=1))
    assert random[0, 2] == random[0, 3] == 0
    assert np.all(random[1] == 0)


def test_fit_and_held_authors_disjoint_and_held_labels_not_used() -> None:
    items = sources()
    evidence = annotations(items)
    fit, held = items[:8], items[8:]
    first = split_predictions(fit, held, evidence)
    changed = [
        Source(Pair(s.pair.row_id, s.pair.author,
                    "Right-wing" if s.pair.label == "Left-wing" else "Left-wing",
                    "train", s.pair.original, s.pair.few_shot),
               s.soft, s.ultra, s.values, s.mask, s.evidence)
        for s in held
    ]
    second = split_predictions(fit, changed, evidence)
    for name in first:
        np.testing.assert_allclose(first[name], second[name])
    with pytest.raises(ValueError, match="disjoint"):
        split_predictions(fit, fit[:2], evidence)


def test_random_uses_selected_full_candidate(monkeypatch) -> None:
    import experiments.algorithm_selection.run_contextual as runner

    items = sources()
    monkeypatch.setattr(runner, "split_predictions", lambda fit, held, evidence: {
        "full@balanced:0.0": np.array([0.6, 0.4]),
        "full@pair:0.5": np.array([0.1, 0.9]),
        "random@balanced:0.0": np.array([0.1, 0.9]),
        "random@pair:0.5": np.array([0.6, 0.4]),
    })
    selected = choose([(items[:4], items[4:6])], annotations(items))
    assert selected["full"] == "full@pair:0.5"
    assert selected["random"] == "random@pair:0.5"


def test_nested_result_contains_only_aggregate_data(monkeypatch) -> None:
    import experiments.algorithm_selection.run_contextual as runner

    items = sources()
    monkeypatch.setattr(runner, "choose", lambda folds, evidence: {
        "Original": "Original", "full": "full@balanced:0.0", "random": "random@balanced:0.0"
    })

    def fake_predictions(fit, held, evidence, diagnostics=None, probe_data=None, probe_candidates=None):
        assert {s.pair.author for s in fit}.isdisjoint(s.pair.author for s in held)
        train_x = np.stack([s.mask for s in fit])
        held_x = np.stack([s.mask for s in held])
        predictions = np.array([0.6 if s.pair.label == "Right-wing" else 0.4 for s in held])
        for key in probe_candidates:
            probe_data[key] = (train_x, held_x)
        return {key: predictions for key in probe_candidates}

    monkeypatch.setattr(runner, "split_predictions", fake_predictions)
    monkeypatch.setattr(runner, "author_probe", lambda sources, evidence: {"status": "unavailable"})
    result = evaluate(items, annotations(items))
    assert result["metrics"]["Original"]["n"] == len(items)
    assert result["metrics"]["Original"]["mean_fold_auc"] == 1
    assert result["mask_recovery"]["Original"]["fields_with_auc"] == 2
    serialized = json.dumps(result)
    assert "author0" not in serialized
    assert items[0].pair.original not in serialized
    assert "p_right" not in result


def test_author_probe_is_closed_set_and_has_explicit_unavailable_status(monkeypatch) -> None:
    import experiments.algorithm_selection.run_contextual as runner

    items = sources()
    monkeypatch.setattr(runner, "_source_folds", lambda fit: [])
    monkeypatch.setattr(runner, "choose", lambda folds, evidence: {
        "Original": "Original", "full": "full@balanced:0.0", "random": "random@balanced:0.0"
    })

    def fake_predictions(fit, held, evidence, *, probe_data, probe_candidates, shared_author_probe):
        assert shared_author_probe
        assert {s.pair.author for s in fit} == {s.pair.author for s in held}
        for key in probe_candidates:
            probe_data[key] = (np.ones((len(fit), 1)), np.ones((len(held), 1)))

    monkeypatch.setattr(runner, "split_predictions", fake_predictions)
    monkeypatch.setattr(runner, "_author_classifier", lambda x, xt, a, b: (b, b))
    result = author_probe(items, annotations(items))
    assert result["status"] == "completed"
    assert result["metrics"]["full"]["accuracy"] == 1
    result = author_probe(items[:3], annotations(items))
    assert result["status"] == "unavailable"
