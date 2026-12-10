"""Controlled conditional-information feasibility study; never reads a research corpus."""

from __future__ import annotations

import argparse
import json
import math
import platform
from collections import Counter
from dataclasses import dataclass, replace
from itertools import product
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from neutralization.noise_detection.contextual_noise import COMPONENTS, contextual_noise, signal_noise_weights

EXPERIMENT_ID = "EXP-CMI-SYNTH-001"
SIZES = (96, 384, 1536, 6144)
SEEDS = range(20261210, 20261240)
ANNOTATIONS = ("correct", "missing", "incorrect")
SCENARIOS = ("style", "legitimate", "mixed", "topic", "carrier", "confounded")


@dataclass(frozen=True)
class State:
    """One possible outcome; u=-1 denotes an unobserved evidence annotation."""

    a: int
    e: int
    t: int
    z0: float
    z1: float
    y: int
    u: int = -1


Distribution = dict[State, float]


def distribution(scenario: str) -> Distribution:
    """Enumerate the complete prespecified distribution of a fictional scenario."""
    if scenario not in SCENARIOS:
        raise ValueError(f"Unknown scenario: {scenario}")
    b_probability = {"style": 0.5, "mixed": 0.5, "confounded": 0.02}.get(scenario, 0.2)
    probabilities: Counter[State] = Counter()
    for a, b, d, p in product((0, 1), repeat=4):
        probability = 0.25 * (b_probability if b else 1 - b_probability) * (0.2 if d else 0.8)
        if scenario == "style":
            e, t, z = b, 0, (b, a)
        elif scenario == "legitimate":
            e, t, z = a ^ b, 0, (a ^ b, 0)
        elif scenario == "mixed":
            e, t, z = b, 0, (b + a, 0)
        elif scenario == "topic":
            e, t, z = a ^ b, a ^ d, (a ^ b, a ^ d)
        elif scenario == "carrier":
            carrier = a ^ b
            e, t, z = p ^ carrier, 0, (p, carrier)
        else:
            e, t, z = a ^ b, 0, (a ^ b, a)
        probabilities[State(a, e, t, *z, e)] += probability
    return dict(probabilities)


def annotated(dist: Distribution, annotation: str) -> Distribution:
    """Add an independently corrupted or missing evidence annotation to the known distribution."""
    if annotation not in ANNOTATIONS:
        raise ValueError(f"Unknown annotation: {annotation}")
    result: Counter[State] = Counter()
    for state, probability in dist.items():
        if annotation == "correct":
            outcomes = ((state.e, 1.0),)
        elif annotation == "missing":
            outcomes = ((state.e, 0.5), (2, 0.5))
        else:
            outcomes = ((state.e, 0.8), (1 - state.e, 0.2))
        for value, chance in outcomes:
            result[replace(state, u=value)] += probability * chance
    return dict(result)


def information(dist: Distribution, left: tuple[str, ...], right: tuple[str, ...],
                given: tuple[str, ...] = ()) -> float:
    """Calculate exact conditional mutual information in bits by summing the known probability mass."""
    marginals: list[Counter[tuple]] = [Counter() for _ in range(4)]
    keys = (left + right + given, left + given, right + given, given)
    for state, probability in dist.items():
        for counts, fields in zip(marginals, keys, strict=True):
            counts[tuple(getattr(state, field) for field in fields)] += probability
    total = 0.0
    for state, probability in dist.items():
        joint, left_given, right_given, conditioning = (
            counts[tuple(getattr(state, field) for field in fields)]
            for counts, fields in zip(marginals, keys, strict=True)
        )
        total += probability * math.log2(joint * conditioning / (left_given * right_given))
    return total


def bayes_narrative_accuracy(dist: Distribution) -> float:
    """Calculate the best possible narrative accuracy using the representation only."""
    counts: Counter[tuple[float, float, int]] = Counter()
    for state, probability in dist.items():
        counts[(state.z0, state.z1, state.y)] += probability
    representations = {(z0, z1) for z0, z1, _ in counts}
    return sum(max(counts[(z0, z1, 0)], counts[(z0, z1, 1)]) for z0, z1 in representations)


def interventions(scenario: str) -> dict[str, dict[str, object]]:
    """Apply the existing weighting implementation to prespecified fictional role annotations."""
    raw_noise = np.array([1.0, 0.0] if scenario in ("legitimate", "mixed") else [0.0, 1.0])
    importance = np.array([1.0, 1.0] if scenario == "topic" else [1.0, 0.0])
    carrier = np.array([0.0, 1.0] if scenario == "carrier" else [0.0, 0.0])
    conditions = {
        "original": (np.zeros(2), np.zeros(2), np.zeros(2), 0.0, 0.0),
        "protected": (raw_noise, importance, carrier, 1.0, 0.5),
        "mislabelled": (raw_noise, np.zeros(2), np.zeros(2), 1.0, 0.5),
        "positive_attenuation": (raw_noise, np.zeros(2), np.zeros(2), 0.5, 0.0),
    }
    unknown = importance.copy()
    unknown[int(np.argmax(raw_noise))] = np.nan
    conditions["unknown"] = (raw_noise, unknown, carrier, 1.0, 0.5)
    result = {}
    for name, (noise, evidence, carriers, alpha, beta) in conditions.items():
        components = {component: noise for component in COMPONENTS}
        contextual = contextual_noise(components, np.ones(2), evidence[None, :],
                                      {component: 1.0 for component in COMPONENTS})
        weight = signal_noise_weights(contextual, evidence[None, :], alpha, beta, carriers[None, :])[0]
        transformed: Counter[State] = Counter()
        for state, probability in distribution(scenario).items():
            transformed[replace(state, z0=state.z0 * weight[0], z1=state.z1 * weight[1])] += probability
        result[name] = {
            "weights": weight.tolist(),
            "conditional_author_bits": information(dict(transformed), ("a",), ("z0", "z1"), ("e", "t")),
            "unconditional_author_bits": information(dict(transformed), ("a",), ("z0", "z1")),
            "narrative_bayes_accuracy": bayes_narrative_accuracy(dict(transformed)),
        }
    return result


def sample(dist: Distribution, n: int, seed: int) -> dict[str, NDArray]:
    """Draw independent synthetic states and three annotations, without writing individual rows."""
    rng = np.random.default_rng(seed)
    states = list(dist)
    indices = rng.choice(len(states), size=n, p=list(dist.values()))
    rows = [states[i] for i in indices]
    data = {field: np.array([getattr(state, field) for state in rows], dtype=int)
            for field in ("a", "e", "t", "z0", "z1")}
    data["correct"] = data["e"].copy()
    data["missing"] = np.where(rng.random(n) < 0.5, 2, data["e"])
    data["incorrect"] = np.where(rng.random(n) < 0.2, 1 - data["e"], data["e"])
    data["fold"] = rng.permutation(n) % 2
    return data


def probe_losses(data: dict[str, NDArray], annotation: str, quality: str) -> tuple[float, float]:
    """Cross-fit two smoothed categorical classifiers and return out-of-fold log-loss in bits."""
    if quality not in ("full", "weak"):
        raise ValueError(f"Unknown probe quality: {quality}")
    a, u, t, z0, z1, folds = (data[key] for key in ("a", annotation, "t", "z0", "z1", "fold"))
    cells0 = u * 2 + t
    cells1 = cells0 * 3 + z0
    if quality == "full":
        cells1 = cells1 * 2 + z1
    losses = []
    for cells in (cells0, cells1):
        probabilities = np.empty(len(a))
        for held_fold in (0, 1):
            train, held = folds != held_fold, folds == held_fold
            counts = np.bincount(cells[train] * 2 + a[train], minlength=(int(cells.max()) + 1) * 2)
            counts = counts.reshape(-1, 2)
            probabilities[held] = (counts[cells[held], a[held]] + 0.5) / (counts[cells[held]].sum(axis=1) + 1)
        losses.append(float(-np.log2(probabilities).mean()))
    return losses[0], losses[1]


def run() -> dict:
    """Run the frozen simulation and return aggregate results only."""
    result: dict = {
        "experiment_id": EXPERIMENT_ID,
        "sizes": list(SIZES),
        "seeds": [SEEDS.start, SEEDS.stop - 1],
        "repetitions": len(SEEDS),
        "versions": {"python": platform.python_version(), "numpy": np.__version__},
        "unit": "bits",
        "scenarios": {},
    }
    for scenario in SCENARIOS:
        dist = distribution(scenario)
        true_e = information(dist, ("a",), ("z0", "z1"), ("e", "t"))
        scenario_results: dict = {
            "target_evidence_bits": true_e,
            "target_annotation_bits": {
                name: information(annotated(dist, name), ("a",), ("z0", "z1"), ("u", "t"))
                for name in ANNOTATIONS
            },
            "interventions": interventions(scenario),
            "estimates": {},
        }
        for n in SIZES:
            values: dict[tuple[str, str], list[tuple[float, float]]] = {
                (annotation, quality): [] for annotation in ANNOTATIONS for quality in ("full", "weak")
            }
            for seed in SEEDS:
                data = sample(dist, n, seed)
                for annotation, quality in values:
                    values[(annotation, quality)].append(probe_losses(data, annotation, quality))
            size_results = {}
            for (annotation, quality), pairs in values.items():
                loss = np.asarray(pairs)
                estimates = loss[:, 0] - loss[:, 1]
                target = scenario_results["target_annotation_bits"][annotation]
                size_results[f"{annotation}_{quality}"] = {
                    "mean_bits": float(estimates.mean()),
                    "bias_bits": float(estimates.mean() - target),
                    "rmse_bits": float(np.sqrt(np.mean((estimates - target) ** 2))),
                    "negative_fraction": float(np.mean(estimates < 0)),
                    "p05_bits": float(np.quantile(estimates, 0.05)),
                    "p95_bits": float(np.quantile(estimates, 0.95)),
                    "mean_baseline_logloss_bits": float(loss[:, 0].mean()),
                    "mean_augmented_logloss_bits": float(loss[:, 1].mean()),
                }
            scenario_results["estimates"][str(n)] = size_results
        result["scenarios"][scenario] = scenario_results
    gates = {}
    for name, scenario in result["scenarios"].items():
        estimate = scenario["estimates"][str(SIZES[-1])]["correct_full"]
        gates[name] = abs(estimate["bias_bits"]) <= 0.05 and estimate["rmse_bits"] <= 0.10
    style = result["scenarios"]["style"]["interventions"]
    carrier = result["scenarios"]["carrier"]["interventions"]
    gates["style_intervention"] = (
        style["original"]["conditional_author_bits"] - style["protected"]["conditional_author_bits"] >= 0.5
        and style["protected"]["narrative_bayes_accuracy"] >= style["original"]["narrative_bayes_accuracy"]
    )
    gates["carrier_intervention"] = (
        carrier["protected"]["weights"][1] == 1.0
        and carrier["original"]["narrative_bayes_accuracy"] - carrier["mislabelled"]["narrative_bayes_accuracy"] >= 0.2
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
