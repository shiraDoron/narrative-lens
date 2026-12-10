"""Independent checks for information-channel controls on known synthetic distributions."""

import math
from collections import Counter, defaultdict

import pytest

from experiments.selective_neutralization.conditional_information_synthetic import SCENARIOS
from experiments.selective_neutralization.information_channels_synthetic import (
    CHANNELS,
    apply_channel,
    existing_weight,
    measure,
    original_distribution,
)


def binary_entropy(p: float) -> float:
    return -p * math.log2(p) - (1 - p) * math.log2(1 - p)


def measured(scenario: str, mode: str) -> dict[str, float]:
    return measure(apply_channel(original_distribution(scenario), scenario, mode), scenario)


def test_closed_form_erasure_and_noise_channels() -> None:
    assert measured("style", "mask_second")["author_conditional_bits"] == pytest.approx(0.5)
    assert measured("style", "flip_second")["author_conditional_bits"] == pytest.approx(
        1 - binary_entropy(0.2)
    )
    assert measured("style", "delete_second")["author_conditional_bits"] == pytest.approx(0, abs=1e-12)
    assert measured("style", "project_first") == measured("style", "delete_second")


def test_fixed_scale_retains_information_but_changes_fixed_probe() -> None:
    original = measured("style", "original")
    scaled = measured("style", "positive_scale")
    quantized = measured("style", "quantize_scaled")
    assert scaled["author_conditional_bits"] == pytest.approx(original["author_conditional_bits"])
    assert scaled["author_fixed_threshold_accuracy"] == pytest.approx(0.5)
    assert scaled["author_oracle_threshold_accuracy"] == pytest.approx(1.0)
    assert quantized["author_conditional_bits"] == pytest.approx(0, abs=1e-12)
    assert quantized["narrative_bayes_accuracy"] == pytest.approx(1.0)


def test_positive_input_dependent_weights_can_merge_and_lose_signal() -> None:
    original = measured("mixed", "original")
    collapsed = measured("mixed", "adaptive_positive")
    assert original["author_conditional_bits"] == pytest.approx(1)
    assert collapsed["author_conditional_bits"] == pytest.approx(0.5)
    assert original["narrative_information_bits"] == pytest.approx(0.5)
    assert collapsed["narrative_information_bits"] == pytest.approx(binary_entropy(0.25) - 0.5)


def test_carrier_protection_survives_this_quantizer_but_bad_annotation_does_not() -> None:
    assert existing_weight("carrier", "weight_quant_protected") == 1
    assert existing_weight("carrier", "weight_quant_unknown") == 1
    assert existing_weight("carrier", "weight_quant_bad_carrier") == pytest.approx(0.2)
    assert measured("carrier", "weight_quant_protected")["narrative_bayes_accuracy"] == pytest.approx(1)
    assert measured("carrier", "weight_quant_bad_carrier")["narrative_bayes_accuracy"] == pytest.approx(0.5)


def test_ib_candidate_can_preserve_label_and_lose_carrier() -> None:
    signal = measured("carrier", "ib_signal")
    assert signal["narrative_bayes_accuracy"] == pytest.approx(1)
    assert signal["carrier_bayes_accuracy"] == pytest.approx(0.5)
    assert signal["input_information_bits"] == pytest.approx(1)


def test_external_author_context_invalidates_data_processing_chain() -> None:
    original = measured("external_context", "original")
    changed = measured("external_context", "external_weight")
    assert original["author_conditional_bits"] == pytest.approx(0, abs=1e-12)
    assert changed["author_conditional_bits"] == pytest.approx(1)


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_channel_distributions_satisfy_conditional_markov_assumption(scenario: str) -> None:
    source = original_distribution(scenario)
    modes = (*CHANNELS, "ib_signal") if scenario in ("style", "carrier") else CHANNELS
    for mode in modes:
        conditional = defaultdict(Counter)
        for state, probability in apply_channel(source, scenario, mode).items():
            conditional[(state.u, state.e, state.t, state.a)][(state.z0, state.z1)] += probability
        by_context = defaultdict(list)
        for (original, evidence, topic, _), outcomes in conditional.items():
            total = sum(outcomes.values())
            by_context[(original, evidence, topic)].append({v: p / total for v, p in outcomes.items()})
        for kernels in by_context.values():
            for other in kernels[1:]:
                assert other == pytest.approx(kernels[0]), (scenario, mode)
