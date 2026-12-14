"""Paired-subspace evaluation on fictional numerical data only."""

from __future__ import annotations

import argparse
import json
import platform
from pathlib import Path

import numpy as np
import sklearn
from numpy.typing import NDArray
from sklearn.ensemble import ExtraTreesRegressor
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import r2_score, roc_auc_score

from neutralization.noise_detection.contextual_noise import COMPONENTS, contextual_noise, signal_noise_weights

EXPERIMENT_ID = "EXP-PAIR-SUBSPACE-SYNTH-001"
SEEDS = (7, 19, 31, 43, 59)
SCENARIOS = ("separate", "correlated", "overlap", "nonlinear", "imperfect", "nonidentifiable")
ARMS = ("original", "weights", "pca", "paired", "random", "oracle")
PROBES = ("ridge", "trees")
DIMENSIONS = ("style", "signal", "carrier")


def encode(latent: NDArray, noise: NDArray, basis: NDArray, scenario: str) -> NDArray:
    """Encode synthetic style, signal, and carrier, including deliberately ambiguous cases."""
    s, e, c = latent.T
    if scenario == "nonidentifiable":
        coordinates = np.column_stack((s + e + c, np.zeros(len(s)), np.zeros(len(s)), noise))
    else:
        signal_axis = 0 if scenario == "overlap" else 1
        coordinates = np.column_stack((s, np.zeros(len(s)), c, noise))
        coordinates[:, signal_axis] += e
        if scenario == "nonlinear":
            coordinates[:, 3] += 0.6 * s**2
            coordinates[:, 4] += 0.9 * s * e
    return coordinates @ basis.T


def generate(seed: int, scenario: str) -> dict:
    """Generate fictional authors and train-only paired views with no corpus inputs."""
    if scenario not in SCENARIOS:
        raise ValueError(f"Unknown synthetic scenario: {scenario}")
    rng = np.random.default_rng(seed)
    basis, _ = np.linalg.qr(rng.normal(size=(5, 5)))
    author = np.repeat(np.arange(24), 48)
    author_style = rng.normal(size=24)
    author_style[16:] = 1.3 * author_style[16:] + 0.5
    s = author_style[author] + 0.5 * rng.normal(size=len(author))
    independent_e = rng.normal(size=len(author))
    e = 0.8 * s + 0.6 * independent_e if scenario == "correlated" else independent_e
    c = rng.normal(size=len(author))
    latent = np.column_stack((s, e, c))
    noise = rng.normal(scale=0.05, size=(len(author), 2))
    x = encode(latent, noise, basis, scenario)
    train_mask = author < 16
    held_mask = ~train_mask
    train_latent = latent[train_mask]
    train_noise = noise[train_mask]
    deltas = []
    for axis in range(3):
        edited = train_latent.copy()
        change = rng.normal(size=len(edited))
        edited[:, axis] += change
        if axis == 0 and scenario == "imperfect":
            edited[:, 1] += 0.75 * change
            edited[:, 2] += 0.5 * change
        deltas.append(encode(edited, train_noise, basis, scenario) - x[train_mask])
    return {
        "train_x": x[train_mask],
        "held_x": x[held_mask],
        "train_latent": train_latent,
        "held_latent": latent[held_mask],
        "train_authors": author[train_mask],
        "held_authors": author[held_mask],
        "deltas": tuple(deltas),
        "oracle_direction": basis[:, 0],
    }


def principal_direction(rows: NDArray) -> NDArray:
    """Find a unit direction from rows without consulting held data."""
    if rows.ndim != 2 or not np.isfinite(rows).all() or np.linalg.norm(rows) < 1e-12:
        raise ValueError("A finite nonzero matrix is required for a direction")
    return np.linalg.svd(rows, full_matrices=False)[2][0]


def formula_weights(deltas: tuple[NDArray, NDArray, NDArray]) -> NDArray:
    """Apply the historical formula with simple training-pair role proxies, not historical scores."""
    magnitudes = np.array([np.mean(np.abs(delta), axis=0) for delta in deltas])
    maxima = magnitudes.max(axis=1)
    if np.any(maxima <= 1e-12):
        raise ValueError("Synthetic pair scores are undefined for a zero-change edit")
    normalized = magnitudes / maxima[:, None]
    importance = ((normalized[1] > 0.2) | (normalized[2] > 0.2)).astype(float)[None, :]
    signal = (normalized[1] > 0.2).astype(float)[None, :]
    carrier = (normalized[2] > 0.2).astype(float)[None, :]
    noise = contextual_noise(
        {name: normalized[0] for name in COMPONENTS},
        np.ones(len(normalized[0])),
        importance,
        {name: 1.0 for name in COMPONENTS},
    )
    return signal_noise_weights(noise, signal, 0.5, 0.5, carrier)[0]


def fit_transforms(train_x: NDArray, deltas: tuple[NDArray, NDArray, NDArray],
                   oracle_direction: NDArray, seed: int) -> dict[str, NDArray]:
    """Return fixed linear transforms; only the diagnostic oracle uses generator truth."""
    pca = principal_direction(train_x - train_x.mean(axis=0))
    paired = principal_direction(deltas[0])
    random_direction = np.random.default_rng(seed + 50000).normal(size=train_x.shape[1])
    random_direction /= np.linalg.norm(random_direction)
    identity = np.eye(train_x.shape[1])
    transforms = {"original": identity, "weights": np.diag(formula_weights(deltas))}
    for name, direction in (("pca", pca), ("paired", paired), ("random", random_direction),
                            ("oracle", oracle_direction)):
        transforms[name] = identity - np.outer(direction, direction)
    return transforms


def evaluate(train_x: NDArray, held_x: NDArray, train_latent: NDArray, held_latent: NDArray,
             transforms: dict[str, NDArray], seed: int) -> dict:
    """Measure synthetic factor recoverability and held-author narrative classification."""
    frozen = Ridge(alpha=1.0).fit(train_x, train_latent)
    frozen_baseline = frozen.predict(held_x)
    latent_variances = np.var(held_latent, axis=0)
    if np.any(latent_variances <= 1e-12):
        raise ValueError("Synthetic held factor has zero variance")
    train_labels = (train_latent[:, 1] > 0).astype(int)
    held_labels = (held_latent[:, 1] > 0).astype(int)
    denominator = np.mean(np.sum(held_x**2, axis=1))
    result = {}
    for arm, transform in transforms.items():
        transformed_train = train_x @ transform
        transformed_held = held_x @ transform
        probes = {
            "ridge": Ridge(alpha=1.0),
            "trees": ExtraTreesRegressor(n_estimators=32, min_samples_leaf=4, random_state=seed, n_jobs=1),
        }
        scores = {}
        for name, model in probes.items():
            model.fit(transformed_train, train_latent)
            values = r2_score(held_latent, model.predict(transformed_held), multioutput="raw_values")
            scores[name] = dict(zip(DIMENSIONS, map(float, values), strict=True))
        classifier = LogisticRegression(max_iter=1000, random_state=seed)
        classifier.fit(transformed_train, train_labels)
        shifted = frozen.predict(transformed_held) - frozen_baseline
        result[arm] = {
            "r2": scores,
            "narrative_auc": float(roc_auc_score(held_labels, classifier.predict_proba(transformed_held)[:, 1])),
            "frozen_signal_shift": float(np.mean(shifted[:, 1] ** 2) / latent_variances[1]),
            "frozen_carrier_shift": float(np.mean(shifted[:, 2] ** 2) / latent_variances[2]),
            "relative_energy": float(np.mean(np.sum((transformed_held - held_x) ** 2, axis=1)) / denominator),
        }
    return result


def summarize(records: list[dict]) -> dict:
    """Apply the preregistered rules to seed means, retaining all arm results."""
    summary = {}
    for scenario in SCENARIOS:
        cases = [record["arms"] for record in records if record["scenario"] == scenario]
        if len(cases) != len(SEEDS):
            raise ValueError("Each scenario must contain every prespecified seed")
        means = {}
        for arm in ARMS:
            means[arm] = {
                "r2": {probe: {dim: float(np.mean([case[arm]["r2"][probe][dim] for case in cases]))
                               for dim in DIMENSIONS} for probe in PROBES},
                **{key: float(np.mean([case[arm][key] for case in cases]))
                   for key in ("narrative_auc", "frozen_signal_shift", "frozen_carrier_shift", "relative_energy")},
            }
        original, paired, random = means["original"], means["paired"], means["random"]
        gates = {
            "style_reduction": all(original["r2"][p]["style"] - paired["r2"][p]["style"] >= 0.10 for p in PROBES),
            "signal_preservation": all(original["r2"][p]["signal"] - paired["r2"][p]["signal"] <= 0.03 for p in PROBES),
            "carrier_preservation": all(original["r2"][p]["carrier"] - paired["r2"][p]["carrier"] <= 0.03 for p in PROBES),
            "narrative_auc": original["narrative_auc"] - paired["narrative_auc"] <= 0.02,
            "nontrivial_energy": paired["relative_energy"] >= 0.05,
            "random_control": all(random["r2"][p]["style"] - paired["r2"][p]["style"] >= 0.05 for p in PROBES),
        }
        summary[scenario] = {"arms": means, "gates": gates, "all_gates_pass": all(gates.values())}
    return summary


def run() -> dict:
    records = []
    for scenario in SCENARIOS:
        for seed in SEEDS:
            data = generate(seed, scenario)
            transforms = fit_transforms(data["train_x"], data["deltas"], data["oracle_direction"], seed)
            arms = evaluate(data["train_x"], data["held_x"], data["train_latent"], data["held_latent"],
                            transforms, seed)
            records.append({"scenario": scenario, "seed": seed, "arms": arms})
    return {
        "experiment_id": EXPERIMENT_ID,
        "protocol_commit": "b186e9c4db4a678df7621f4b1b3390f5c1f9e529",
        "data_scope": "synthetic numerical data only; no real corpus or Test",
        "versions": {"python": platform.python_version(), "numpy": np.__version__, "sklearn": sklearn.__version__},
        "seeds": SEEDS,
        "records": records,
        "summary": summarize(records),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        raise FileExistsError(f"Refusing to overwrite {args.out}")
    result = run()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8") as output:
        json.dump(result, output, indent=2, allow_nan=False)
        output.write("\n")


if __name__ == "__main__":
    main()
