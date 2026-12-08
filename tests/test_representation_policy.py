import numpy as np

from experiments.algorithm_selection.run_representation_policy import _features, _metrics


def test_gate_features_use_only_probabilities_margins_and_disagreement():
    probabilities = np.asarray([[0.2, 0.4, 0.6], [0.8, 0.7, 0.3]])
    features = _features(probabilities)
    assert features.shape == (2, 9)
    np.testing.assert_allclose(features[0], [0.2, 0.4, 0.6, 0.3, 0.1, 0.1, 0.2, 0.4, 0.2])
    np.testing.assert_allclose(features[1], [0.8, 0.7, 0.3, 0.3, 0.2, 0.2, 0.1, 0.5, 0.4])


def test_single_class_selective_subset_has_no_auc():
    result = _metrics(np.asarray([1, 1]), np.asarray([0.7, 0.8]), fold_auc=[])
    assert result["pooled_source_auc"] is None
    assert result["mean_fold_auc"] is None
    assert result["balanced_accuracy"] is None
    assert result["brier"] < 0.1
