"""Exact synthetic comparison of reversible and irreversible representation channels."""

from __future__ import annotations

import argparse
import json
import math
import platform
from collections import Counter
from dataclasses import replace
from pathlib import Path

import numpy as np

from experiments.selective_neutralization.conditional_information_synthetic import (
    SCENARIOS,
    Distribution,
    State,
    bayes_narrative_accuracy,
    distribution,
    information,
)
from neutralization.noise_detection.contextual_noise import signal_noise_weights

EXPERIMENT_ID = "EXP-INFO-CHANNEL-SYNTH-001"
CHANNELS = (
    "original",
    "positive_scale",
    "delete_second",
    "project_first",
    "delete_first",
    "mask_second",
    "quantize_original",
    "quantize_scaled",
    "flip_second",
    "random_delete_one",
    "adaptive_positive",
    "weight_quant_protected",
    "weight_quant_unknown",
    "weight_quant_bad_carrier",
    "constant",
)
TOLERANCE = 1e-12


def original_distribution(scenario: str) -> Distribution:
    """Keep the original two-feature code in u, without exposing it in the channel output."""
    source = distribution("style" if scenario == "external_context" else scenario)
    original: Counter[State] = Counter()
    for state, probability in source.items():
        if scenario == "external_context":
            state = replace(state, z1=1)
        code = 2 * int(state.z0) + int(state.z1)
        original[replace(state, u=code)] += probability
    return dict(original)


def existing_weight(scenario: str, mode: str) -> float:
    """Obtain the second coordinate's weight from the existing guarded implementation."""
    role = 1.0 if scenario == "carrier" else 0.0
    if mode == "weight_quant_bad_carrier":
        role = 0.0
    elif mode == "weight_quant_unknown":
        role = np.nan
    return float(signal_noise_weights(
        np.array([[0.0, 1.0]]),
        np.array([[1.0, 0.0]]),
        alpha=0.8,
        beta=0.0,
        carrier=np.array([[0.0, role]]),
    )[0, 1])


def apply_channel(source: Distribution, scenario: str, mode: str) -> Distribution:
    """Apply a specified finite channel exactly, integrating over independent randomness."""
    if mode not in CHANNELS and mode not in ("ib_signal", "external_weight"):
        raise ValueError(f"Unknown channel: {mode}")
    if mode == "ib_signal" and scenario not in ("style", "carrier"):
        raise ValueError("IB signal channel is defined only for style and carrier")
    if mode == "external_weight" and scenario != "external_context":
        raise ValueError("External weight is defined only for the external-context control")
    weight = existing_weight(scenario, mode) if mode.startswith("weight_quant_") else None
    result: Counter[State] = Counter()
    for state, probability in source.items():
        x, y = state.z0, state.z1
        if mode == "original":
            outcomes = ((1.0, x, y),)
        elif mode == "positive_scale":
            outcomes = ((1.0, x, 0.2 * y),)
        elif mode in ("delete_second", "project_first"):
            outcomes = ((1.0, x, 0.0),)
        elif mode == "delete_first":
            outcomes = ((1.0, 0.0, y),)
        elif mode == "mask_second":
            outcomes = ((0.5, x, y), (0.5, x, 2.0))
        elif mode == "quantize_original":
            outcomes = ((1.0, x, float(y >= 0.5)),)
        elif mode == "quantize_scaled":
            outcomes = ((1.0, x, float(0.2 * y >= 0.5)),)
        elif mode == "flip_second":
            outcomes = ((0.8, x, y), (0.2, x, 1.0 - y))
        elif mode == "random_delete_one":
            outcomes = ((0.5, 0.0, y), (0.5, x, 0.0))
        elif mode == "adaptive_positive":
            outcomes = ((1.0, x * (0.5 if x == 2 else 1.0), y),)
        elif mode.startswith("weight_quant_"):
            assert weight is not None
            outcomes = ((1.0, x, float(weight * y >= 0.5)),)
        elif mode == "constant":
            outcomes = ((1.0, 0.0, 0.0),)
        elif mode == "ib_signal":
            signal = int(x) ^ int(y) if scenario == "carrier" else int(x)
            outcomes = ((1.0, float(signal), 0.0),)
        else:
            outcomes = ((1.0, x, 1.0 + 0.5 * state.a),)
        for chance, z0, z1 in outcomes:
            result[replace(state, z0=z0, z1=z1)] += probability * chance
    return dict(result)


def threshold_accuracy(dist: Distribution, threshold: float) -> float:
    """Exact accuracy of the fixed-orientation rule 1[V2 >= threshold] for the author."""
    return sum(p for state, p in dist.items() if int(state.z1 >= threshold) == state.a)


def best_threshold_accuracy(dist: Distribution) -> float:
    """Oracle best accuracy within the same one-dimensional threshold family."""
    thresholds = {state.z1 for state in dist}
    thresholds.add(math.inf)
    return max(threshold_accuracy(dist, threshold) for threshold in thresholds)


def carrier_accuracy(dist: Distribution) -> float:
    """Oracle recovery of the original carrier bit from the released representation."""
    counts: Counter[tuple[float, float, int]] = Counter()
    for state, probability in dist.items():
        counts[(state.z0, state.z1, state.u % 2)] += probability
    representations = {(z0, z1) for z0, z1, _ in counts}
    return sum(max(counts[(z0, z1, 0)], counts[(z0, z1, 1)]) for z0, z1 in representations)


def measure(dist: Distribution, scenario: str) -> dict[str, float]:
    """Compute population information, Bayes preservation, and restricted-probe accuracy."""
    result = {
        "author_conditional_bits": information(dist, ("a",), ("z0", "z1"), ("e", "t")),
        "author_marginal_bits": information(dist, ("a",), ("z0", "z1")),
        "narrative_information_bits": information(dist, ("y",), ("z0", "z1")),
        "input_information_bits": information(dist, ("u",), ("z0", "z1")),
        "narrative_bayes_accuracy": bayes_narrative_accuracy(dist),
        "author_fixed_threshold_accuracy": threshold_accuracy(dist, 0.5),
        "author_oracle_threshold_accuracy": best_threshold_accuracy(dist),
    }
    if scenario == "carrier":
        result["carrier_bayes_accuracy"] = carrier_accuracy(dist)
    return result


def run() -> dict:
    """Enumerate the prespecified channels and evaluate the frozen synthetic gates."""
    result: dict = {
        "experiment_id": EXPERIMENT_ID,
        "base_experiment": "EXP-CMI-SYNTH-001",
        "method": "exact finite population probabilities; no sampling",
        "unit": "bits",
        "versions": {"python": platform.python_version(), "numpy": np.__version__},
        "scenarios": {},
    }
    for scenario in SCENARIOS:
        source = original_distribution(scenario)
        modes = list(CHANNELS)
        if scenario in ("style", "carrier"):
            modes.append("ib_signal")
        channels = {mode: measure(apply_channel(source, scenario, mode), scenario) for mode in modes}
        if scenario in ("style", "carrier"):
            channels["ib_candidate_objectives"] = {
                str(lam): {
                    mode: channels[mode]["input_information_bits"] - lam * channels[mode]["narrative_information_bits"]
                    for mode in ("original", "constant", "ib_signal")
                }
                for lam in (0.5, 2.0)
            }
        channels["existing_weights"] = {
            mode: existing_weight(scenario, mode)
            for mode in ("weight_quant_protected", "weight_quant_unknown", "weight_quant_bad_carrier")
        }
        result["scenarios"][scenario] = channels

    source = original_distribution("external_context")
    result["external_context"] = {
        mode: measure(apply_channel(source, "external_context", mode), "external_context")
        for mode in ("original", "external_weight")
    }
    gates: dict[str, bool] = {}
    for scenario, channels in result["scenarios"].items():
        baseline = channels["original"]["author_conditional_bits"]
        processed_modes = (*CHANNELS, "ib_signal") if "ib_signal" in channels else CHANNELS
        gates[f"{scenario}_scale_invariant"] = (
            abs(channels["positive_scale"]["author_conditional_bits"] - baseline) <= TOLERANCE
        )
        gates[f"{scenario}_data_processing"] = all(
            channels[mode]["author_conditional_bits"] <= baseline + TOLERANCE
            for mode in processed_modes
        )
    style = result["scenarios"]["style"]
    gates["style_weight_quant_preserves_narrative"] = (
        style["original"]["author_conditional_bits"]
        - style["weight_quant_protected"]["author_conditional_bits"] >= 0.5
        and abs(style["weight_quant_protected"]["narrative_bayes_accuracy"] - 1.0) <= TOLERANCE
    )
    gates["style_fixed_probe_vs_information"] = (
        abs(style["positive_scale"]["author_conditional_bits"] - 1.0) <= TOLERANCE
        and abs(style["positive_scale"]["author_fixed_threshold_accuracy"] - 0.5) <= TOLERANCE
        and abs(style["positive_scale"]["author_oracle_threshold_accuracy"] - 1.0) <= TOLERANCE
    )
    carrier = result["scenarios"]["carrier"]
    gates["carrier_floor_and_bad_label"] = (
        carrier["existing_weights"]["weight_quant_protected"] == 1.0
        and abs(carrier["weight_quant_protected"]["carrier_bayes_accuracy"] - 1.0) <= TOLERANCE
        and carrier["original"]["narrative_bayes_accuracy"]
        - carrier["weight_quant_bad_carrier"]["narrative_bayes_accuracy"] >= 0.2
    )
    result["prespecified_gates"] = gates
    result["all_gates_pass"] = all(gates.values())
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="New aggregate JSON path; never overwritten")
    args = parser.parse_args()
    result = run()
    with args.out.open("x", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print(f"Wrote {EXPERIMENT_ID} aggregate to {args.out}; all gates pass: {result['all_gates_pass']}")


if __name__ == "__main__":
    main()
