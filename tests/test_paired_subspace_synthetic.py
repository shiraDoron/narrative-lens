"""Focused checks for synthetic pairing, identification, and intervention safeguards."""

import numpy as np
import pytest

from experiments.selective_neutralization import paired_subspace_synthetic as study


def test_partitions_are_author_disjoint_and_pairs_are_training_only() -> None:
    data = study.generate(7, "separate")
    assert set(data["train_authors"]).isdisjoint(data["held_authors"])
    assert len(set(data["train_authors"])) == 16
    assert len(set(data["held_authors"])) == 8
    assert all(delta.shape == data["train_x"].shape for delta in data["deltas"])
    for delta in data["deltas"]:
        assert np.linalg.norm(delta) > 0


def test_exact_style_pairs_identify_known_direction_and_imperfect_pairs_do_not() -> None:
    clean = study.generate(7, "separate")
    imperfect = study.generate(7, "imperfect")
    true_direction = clean["oracle_direction"]
    assert abs(study.principal_direction(clean["deltas"][0]) @ true_direction) == pytest.approx(1.0)
    assert abs(study.principal_direction(imperfect["deltas"][0]) @ true_direction) < 0.9


def test_shared_direction_is_nonidentifiable_even_for_changed_factors() -> None:
    basis = np.eye(5)
    latent = np.array([[2.0, 3.0, 1.0], [4.0, 1.0, 1.0]])
    noise = np.zeros((2, 2))
    encoded = study.encode(latent, noise, basis, "nonidentifiable")
    np.testing.assert_array_equal(encoded[0], encoded[1])
    changed = latent.copy()
    changed[:, 0] += 1
    np.testing.assert_array_equal(
        study.encode(changed, noise, basis, "nonidentifiable")[0],
        study.encode(changed, noise, basis, "nonidentifiable")[1],
    )


def test_transforms_remove_one_direction_and_do_not_use_evaluation_labels() -> None:
    data = study.generate(19, "separate")
    transforms = study.fit_transforms(data["train_x"], data["deltas"], data["oracle_direction"], 19)
    for arm in ("paired", "pca", "random", "oracle"):
        matrix = transforms[arm]
        np.testing.assert_allclose(matrix @ matrix, matrix, atol=1e-12)
        assert np.linalg.matrix_rank(matrix) == 4
    signal_pair = data["deltas"][1]
    np.testing.assert_allclose(signal_pair @ transforms["paired"], signal_pair, atol=1e-12)
    np.testing.assert_allclose(data["deltas"][0] @ transforms["paired"], 0, atol=1e-12)
    weights = np.diag(transforms["weights"])
    assert np.all((weights >= 0.5) & (weights <= 1.5))


def test_invalid_scenario_and_zero_edit_are_explicit_errors() -> None:
    with pytest.raises(ValueError, match="Unknown synthetic scenario"):
        study.generate(7, "unknown")
    with pytest.raises(ValueError, match="zero-change"):
        study.formula_weights((np.zeros((4, 5)), np.ones((4, 5)), np.ones((4, 5))))


def test_success_gate_rejects_carrier_damage_and_no_intervention() -> None:
    def arm(style: float, carrier: float, energy: float) -> dict:
        factors = {"style": style, "signal": 0.9, "carrier": carrier}
        return {
            "r2": {probe: factors.copy() for probe in study.PROBES},
            "narrative_auc": 0.9,
            "frozen_signal_shift": 0.0,
            "frozen_carrier_shift": 0.0,
            "relative_energy": energy,
        }

    arms = {name: arm(0.9, 0.9, 0.2) for name in study.ARMS}
    arms["paired"] = arm(0.7, 0.9, 0.2)
    records = [{"scenario": scenario, "seed": seed, "arms": arms}
               for scenario in study.SCENARIOS for seed in study.SEEDS]
    assert study.summarize(records)["separate"]["all_gates_pass"]
    arms["paired"] = arm(0.7, 0.8, 0.2)
    assert not study.summarize(records)["separate"]["gates"]["carrier_preservation"]
    arms["paired"] = arm(0.7, 0.9, 0.0)
    assert not study.summarize(records)["separate"]["gates"]["nontrivial_energy"]
