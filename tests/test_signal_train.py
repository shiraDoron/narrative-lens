"""Focused safeguards for the Train-only signal enhancement comparison."""

import json

import numpy as np
import pytest

from experiments.algorithm_selection.run_contextual import TRAIN_SHA256
from experiments.algorithm_selection.run_nested import Source
from experiments.algorithm_selection.run_signal import (
    _partition_predictions, author_probe, evaluate, load_blind_evidence, load_reference, load_roles,
    matched_random_weights, paired_author_bootstrap, reference_totals, representation_diagnostics, role_matrices, select,
    validate_signal_protection,
)
from neutralization.data.loader import Pair
from neutralization.semantic_protection.selective import Evidence, EvidenceStatus, Facet, Span
from sklearn.feature_extraction.text import TfidfVectorizer


def fixtures() -> tuple[list[Source], dict, dict]:
    sources, evidence, roles = [], {}, {}
    for i in range(12):
        text = f"Well the council states policy {i % 3} affects housing."
        pair = Pair(str(i), f"author{i // 2}", ("Left-wing", "Right-wing")[i % 2],
                    "train", text, text.replace("Well", "Indeed"))
        sources.append(Source(pair, text, "", "", np.array([i % 2, (i // 2) % 2]), {}))
        facets = {facet: Evidence(EvidenceStatus.ABSENT) for facet in Facet}
        facets[Facet.FACTS] = Evidence(EvidenceStatus.PRESENT, (Span(5, len(text), text[5:]),))
        evidence[pair.row_id] = facets
        start = text.index("policy")
        roles[pair.row_id] = {
            "signal": Evidence(EvidenceStatus.PRESENT, (Span(start, start + 6, "policy"),)),
            "carrier": Evidence(EvidenceStatus.PRESENT, (Span(0, 4, "Well"),)),
        }
    return sources, evidence, roles


def test_signal_can_span_multiple_facets_but_must_be_protected_at_feature_level(tmp_path) -> None:
    sources, evidence, _ = fixtures()
    text = sources[0].pair.original
    rows = []
    for source in sources:
        signal = ({"status": "present", "spans": [
            {"start": 0, "end": 4, "text": text[:4]}]}
                  if source.pair.row_id == "0" else {"status": "unknown"})
        rows.append({"pair_id": source.pair.row_id, "signal": signal,
                     "carrier": {"status": "unknown"}})
    payload = {"train_sha256": TRAIN_SHA256, "review_type": "ai",
               "blind_to_classifier_predictions": True, "blind_to_source_labels": True,
               "sources": rows}
    path = tmp_path / "roles.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    loaded, _ = load_roles(path, sources, evidence)
    assert loaded["0"]["signal"].spans[0].text == text[:4]
    with pytest.raises(ValueError, match="covered by narrative protection"):
        validate_signal_protection(np.array([[1.0, 0.0]]), np.array([[0.0, 1.0]]))
    validate_signal_protection(np.array([[1.0, 0.0]]), np.array([[1.0, 1.0]]))
    payload["sources"][0]["signal"]["spans"][0]["text"] = "bad"
    path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError, match="match"):
        load_roles(path, sources, evidence)
    payload["blind_to_source_labels"] = False
    path.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(ValueError, match="blind"):
        load_roles(path, sources, evidence)


def test_base_evidence_requires_label_blindness(tmp_path) -> None:
    sources, _, _ = fixtures()
    path = tmp_path / "evidence.json"
    path.write_text(json.dumps({"blind_to_source_labels": False}), encoding="utf-8")
    with pytest.raises(ValueError, match="blind"):
        load_blind_evidence(path, sources)


def test_reference_must_declare_independence(tmp_path) -> None:
    sources, _, _ = fixtures()
    path = tmp_path / "reference.json"
    path.write_text(json.dumps({"train_sha256": TRAIN_SHA256, "review_type": "ai",
                                "independent_of_role_annotations": False,
                                "blind_to_source_labels": True,
                                "blind_to_classifier_predictions": True}), encoding="utf-8")
    with pytest.raises(ValueError, match="Independent"):
        load_reference(path, sources)


def test_independent_energy_proxy_excludes_overlap_and_unknown() -> None:
    original = np.array([[1., 2., 3., 4., 5., 6.]])
    transformed = original * np.array([[1.5, 0.5, 0.5, 1., 1., 1.]])
    reference = {
        "signal": np.array([[1., 0., 1., np.nan, 0., 0.]]),
        "noise": np.array([[0., 1., 1., 0., 0., np.nan]]),
        "carrier": np.array([[0., 0., 1., 0., 0., 0.]]),
        "estimated_signal": np.array([[1., 1., 0., np.nan, 0., 0.]]),
        "estimated_carrier": np.zeros_like(original),
    }
    counts = reference_totals(original, transformed, reference)
    assert counts["signal_energy"] == pytest.approx(2.25)
    assert counts["noise_energy"] == pytest.approx(1.0)
    assert counts["unknown_or_overlap_features"] == 3
    assert counts["reference_signal_attenuated"] == 1
    assert counts["reference_carrier_attenuated"] == 1
    assert (counts["signal_tp"], counts["signal_fp"], counts["signal_fn"]) == (1, 1, 1)


def test_missing_signal_or_carrier_produces_unknown_not_zero() -> None:
    sources, evidence, roles = fixtures()
    vectorizer = TfidfVectorizer(ngram_range=(1, 2)).fit([s.pair.original for s in sources])
    roles["0"]["signal"] = Evidence(EvidenceStatus.UNKNOWN)
    roles["1"]["carrier"] = Evidence(EvidenceStatus.UNKNOWN)
    signal, carrier = role_matrices(vectorizer, sources[:2], evidence, roles)
    assert np.isnan(signal[0]).all()
    assert np.isnan(carrier[1]).all()
    evidence["1"][Facet.IRONY] = Evidence(EvidenceStatus.UNKNOWN)
    signal, _ = role_matrices(vectorizer, sources[:2], evidence, roles)
    assert np.isnan(signal[1]).all()


def test_random_control_matches_positive_and_negative_changes_without_touching_carrier() -> None:
    weights = np.array([[0.7, 0.9, 1.0, 1.4, 1.2, 1.0]])
    importance = np.array([[0., 0., 0., 1., 1., 1.]])
    x = np.ones_like(weights)
    carrier = np.array([[0., 0., 1., 0., 0., 0.]])
    result = matched_random_weights(weights, importance, x, carrier, seed=7)
    assert result[0, 2] == 1
    assert np.maximum(result - 1, 0).sum() == pytest.approx(np.maximum(weights - 1, 0).sum())
    assert np.maximum(1 - result, 0).sum() == pytest.approx(np.maximum(1 - weights, 0).sum())
    with pytest.raises(ValueError, match="strata"):
        matched_random_weights(np.array([[1.1, 1., 1., 1., 1., 1.]]), importance, x, carrier, 7)


def test_representation_diagnostics_count_changes_and_l2_cancellation() -> None:
    original = np.array([[0.6, 0.8, 0.0], [1.0, 0.0, 0.0]])
    factors = np.array([[2.0, 2.0, 0.5], [0.5, 1.5, 1.0]])
    result = representation_diagnostics(original, factors)
    assert result["enhanced_features"] == 2
    assert result["attenuated_features"] == 1
    assert result["unchanged_features"] == 0
    assert result["raw_distance_sum"] == pytest.approx(1.5)
    assert result["normalized_distance_sum"] == pytest.approx(0.0)
    assert result["normalization_reduced_distance_sources"] == 2


def test_paired_author_bootstrap_reports_paired_differences_without_identifiers() -> None:
    y = np.array([0, 1, 0, 1])
    authors = np.array(["a", "a", "b", "b"])
    original = np.array([0.1, 0.9, 0.1, 0.9])
    worse = np.array([0.9, 0.1, 0.9, 0.1])
    probabilities = {"Original": original}
    for family in ("noise", "signal", "combined", "carrier"):
        probabilities[family] = worse
        probabilities["random_" + family] = original
    result = paired_author_bootstrap(y, probabilities, authors, samples=20, seed=7)
    assert result["noise"]["Original"] == {"lower_95": -1.0, "upper_95": -1.0}
    assert result["carrier"]["random_carrier"] == {"lower_95": -1.0, "upper_95": -1.0}


def test_new_arms_never_use_held_labels() -> None:
    sources, evidence, roles = fixtures()
    fit, held = sources[:8], sources[8:]
    diagnostics = {}
    changed_sources = {}
    first = _partition_predictions(fit, held, evidence, roles, diagnostics=diagnostics,
                                   changed_sources=changed_sources)
    changed = [
        Source(Pair(s.pair.row_id, s.pair.author,
                    "Left-wing" if s.pair.label == "Right-wing" else "Right-wing",
                    "train", s.pair.original, s.pair.few_shot),
               s.soft, s.ultra, s.values, s.mask, s.evidence)
        for s in held
    ]
    reference = {rid: {**role, "noise": Evidence(EvidenceStatus.ABSENT)} for rid, role in roles.items()}
    reference_features = {}
    second = _partition_predictions(fit, changed, evidence, roles, reference=reference,
                                    reference_features=reference_features)
    assert set(reference_features) == {"original", "signal", "noise", "carrier",
                                       "estimated_signal", "estimated_carrier"}
    assert all(any(name.startswith(family + "@") for name in first)
               for family in ("noise", "signal", "combined", "carrier", "random_noise", "random_signal",
                              "random_combined", "random_carrier"))
    assert "Fixed Template Soft" in first
    assert diagnostics["signal@balanced:0.0:0.5"]["signal_omission_change"] > 0
    assert len(changed_sources["signal@balanced:0.0:0.5"]) == (
        diagnostics["signal@balanced:0.0:0.5"]["changed"]
    )
    assert changed_sources["carrier@balanced:0.0:0.0"] == set()
    assert diagnostics["carrier@balanced:0.5:0.5"]["carrier_omission_change"] > 0
    carrier = diagnostics["carrier@balanced:0.5:0.5"]
    assert carrier["carrier_floor_protected_features"] > 0
    assert carrier["carrier_changed_features"] >= carrier["carrier_floor_protected_features"]
    assert carrier["carrier_probability_shift"] >= 0
    unchanged = diagnostics["carrier@balanced:0.0:0.0"]
    assert unchanged["attenuated_features"] == unchanged["enhanced_features"] == 0
    assert unchanged["carrier_floor_protected_features"] == 0
    for name in first:
        np.testing.assert_allclose(first[name], second[name])
    with pytest.raises(ValueError, match="author-disjoint"):
        _partition_predictions(fit, fit[:2], evidence, roles)


def test_random_candidates_follow_corresponding_inner_selection(monkeypatch) -> None:
    import experiments.algorithm_selection.run_signal as runner

    sources, evidence, roles = fixtures()
    monkeypatch.setattr(runner, "_partition_predictions", lambda fit, held, evidence, roles: {
        "Original": np.array([0.6, 0.4]),
        "noise@balanced:0.5:0.0": np.array([0.1, 0.9]),
        "signal@balanced:0.0:0.5": np.array([0.1, 0.9]),
        "combined@pair:0.5:0.5": np.array([0.1, 0.9]),
        "combined@balanced:0.0:0.0": np.array([0.6, 0.4]),
        "carrier@error:1.0:0.5": np.array([0.1, 0.9]),
        "random_combined@pair:0.5:0.5": np.array([0.6, 0.4]),
        "random_carrier@error:1.0:0.5": np.array([0.6, 0.4]),
    })
    selected = select([(sources[:4], sources[4:6])], evidence, roles)
    assert selected["random_combined"] == "random_combined@pair:0.5:0.5"
    assert selected["random_carrier"] == "random_carrier@error:1.0:0.5"


def test_evaluation_publishes_only_aggregate_results(monkeypatch) -> None:
    import experiments.algorithm_selection.run_signal as runner

    sources, evidence, roles = fixtures()
    selected = {"Original": "Original", "noise": "noise@balanced:0.5:0.0",
                "signal": "signal@balanced:0.0:0.5", "combined": "combined@balanced:0.5:0.5",
                "carrier": "carrier@balanced:0.5:0.5",
                "random_noise": "random_noise@balanced:0.5:0.0",
                "random_signal": "random_signal@balanced:0.0:0.5",
                "random_combined": "random_combined@balanced:0.5:0.5",
                "random_carrier": "random_carrier@balanced:0.5:0.5"}
    monkeypatch.setattr(runner, "select", lambda folds, evidence, roles: selected)
    monkeypatch.setattr(runner, "author_probe", lambda sources, evidence, roles: {"status": "unavailable"})

    def fake(fit, held, evidence, roles, probes, requested, diagnostics, *,
             reference=None, reference_features=None, changed_sources=None):
        assert {s.pair.author for s in fit}.isdisjoint(s.pair.author for s in held)
        p = np.array([0.75 if s.pair.label == "Right-wing" else 0.25 for s in held])
        base = np.stack([s.mask for s in held])
        for key in requested:
            probes[key] = (np.stack([s.mask for s in fit]), base)
            if key != "Original":
                changed_sources[key] = {held[0].pair.row_id}
                n = len(held)
                diagnostics[key] = {
                    "active": 2 * n, "increase": 0, "decrease": n,
                    "sources": n, "changed": n, "signal_unknown_sources": 0,
                    "carrier_unknown_sources": 0, "attenuated_features": n,
                    "enhanced_features": 0, "unchanged_features": n,
                    "raw_distance_sum": n, "normalized_distance_sum": n / 2,
                    "normalization_reduced_distance_sources": n,
                    "probability_shift_no_refit": 0, "probability_shift_after_refit": 0,
                    "carrier_floor_protected_features": n, "carrier_changed_features": n,
                    "carrier_probability_shift": 0,
                }
        if reference is not None:
            signal = np.tile([1., 0.], (len(held), 1))
            noise = np.tile([0., 1.], (len(held), 1))
            reference_features.update({"original": base, "signal": signal, "noise": noise,
                                       "carrier": signal, "estimated_signal": signal,
                                       "estimated_carrier": signal})
        return {key: p for key in requested}

    monkeypatch.setattr(runner, "_partition_predictions", fake)
    result = evaluate(sources, evidence, roles)
    assert result["metrics"]["combined"]["n"] == len(sources)
    assert result["mask_recovery"]["combined"]["fields_with_auc"] == 2
    assert result["metrics"]["combined"]["fixed"] == 0
    assert result["metrics"]["combined"]["ece_5_bins"] == pytest.approx(0.25)
    assert result["metrics"]["combined"]["attenuated_present_features"] > 0
    assert result["metrics"]["carrier"]["carrier_floor_protected_present_features"] > 0
    assert result["metrics"]["carrier"]["mean_l2_normalized_representation_distance"] == 0.5
    assert 0 < result["metrics"]["combined"]["changed_unique_sources"] <= len(sources)
    assert result["active_subgroups"]["combined"]["n"] == result["metrics"]["combined"]["changed_unique_sources"]
    assert result["fully_protected_unique_sources"] == 0
    assert result["paired_uncertainty"]["macro_f1_difference_percentile_95"]["combined"]["Original"] == {
        "lower_95": 0.0, "upper_95": 0.0,
    }
    assert sources[0].pair.original not in json.dumps(result)
    assert sources[0].pair.author not in json.dumps(result)
    with_reference = evaluate(sources, evidence, roles, reference=roles)
    assert with_reference["metrics"] == result["metrics"]
    assert with_reference["reference_feature_audit"]["combined"]["annotation_dependent_energy_ratio"] is not None


def test_closed_set_author_probe_reports_unavailable_with_too_few_sources(monkeypatch) -> None:
    import experiments.algorithm_selection.run_signal as runner

    sources, evidence, roles = fixtures()
    selected = {"Original": "Original", "noise": "noise@balanced:0.5:0.0",
                "signal": "signal@balanced:0.0:0.5", "combined": "combined@balanced:0.5:0.5",
                "carrier": "carrier@balanced:0.5:0.5",
                "random_noise": "random_noise@balanced:0.5:0.0",
                "random_signal": "random_signal@balanced:0.0:0.5",
                "random_combined": "random_combined@balanced:0.5:0.5",
                "random_carrier": "random_carrier@balanced:0.5:0.5"}
    monkeypatch.setattr(runner, "_source_folds", lambda fit: [])
    monkeypatch.setattr(runner, "select", lambda folds, evidence, roles: selected)

    def fake(fit, held, evidence, roles, probes, requested, *, shared_author_probe):
        assert shared_author_probe
        assert {s.pair.author for s in fit} == {s.pair.author for s in held}
        for key in requested:
            probes[key] = (np.ones((len(fit), 1)), np.ones((len(held), 1)))

    monkeypatch.setattr(runner, "_partition_predictions", fake)
    monkeypatch.setattr(runner, "_author_classifier", lambda x, xt, a, b: (b, b))
    result = author_probe(sources, evidence, roles)
    assert result["status"] == "completed"
    assert result["metrics"]["combined"]["accuracy"] == 1
    assert result["metrics"]["combined"]["mean_within_author_dispersion"] is None
    assert author_probe(sources[:3], evidence, roles)["status"] == "unavailable"
