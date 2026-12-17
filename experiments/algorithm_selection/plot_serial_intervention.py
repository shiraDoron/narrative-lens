"""Plot aggregate-only outputs for EXP-SERIAL-INTERVENTION-TRAIN-001."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np


FINAL_ARMS = (
    "Original", "Few-Shot", "Fixed Template Soft", "Parallel balanced",
    "Matched random / Parallel balanced", "Signal only",
    "Matched random / Signal only", "Fixed serial canonical",
    "Dynamic serial canonical", "Matched random / Dynamic serial canonical",
    "Dynamic Signal first", "Dynamic Carrier guard first",
)


def _final(result: dict, arm: str) -> dict:
    checkpoints = result["classification"][arm]
    return checkpoints[next(reversed(checkpoints))]


def plot_result(source: Path, out_dir: Path) -> tuple[Path, Path]:
    result = json.loads(source.read_text(encoding="utf-8-sig"))
    out_dir.mkdir(parents=True, exist_ok=True)
    labels = [name.replace("Matched random / ", "Random: ").replace("Dynamic serial ", "Dynamic ")
              for name in FINAL_ARMS]
    metrics = (
        ("macro_f1", "Macro-F1"),
        ("mean_fold_auc", "Mean fold AUC"),
        ("pooled_auc", "Pooled source AUC"),
        ("balanced_accuracy", "Balanced accuracy"),
    )
    fig, axes = plt.subplots(2, 2, figsize=(15, 9), constrained_layout=True)
    colors = ["#3b6fb6" if "Random:" not in label else "#999999" for label in labels]
    for ax, (metric, title) in zip(axes.flat, metrics, strict=True):
        values = [_final(result, arm)[metric] for arm in FINAL_ARMS]
        bars = ax.bar(np.arange(len(labels)), values, color=colors, edgecolor="white")
        ax.set_title(title)
        ax.set_xticks(np.arange(len(labels)), labels, rotation=52, ha="right", fontsize=8)
        ax.set_ylim(0, 1)
        ax.grid(axis="y", alpha=.25)
        for bar, value in zip(bars, values, strict=True):
            ax.text(bar.get_x() + bar.get_width() / 2, value + .012, f"{value:.3f}",
                    ha="center", va="bottom", fontsize=7, rotation=90)
    fig.suptitle("Serial intervention study — final checkpoints (Train only)", fontsize=14)
    final_path = out_dir / "EXP-SERIAL-INTERVENTION-TRAIN-001-comparison.png"
    fig.savefig(final_path, dpi=180)
    plt.close(fig)

    arms = ("Fixed serial canonical", "Dynamic serial canonical",
            "Matched random / Dynamic serial canonical")
    styles = ("-o", "-s", "--^")
    fig, axes = plt.subplots(1, 2, figsize=(13, 5), constrained_layout=True)
    for arm, style in zip(arms, styles, strict=True):
        checkpoints = result["classification"][arm]
        stages = list(checkpoints)
        label = arm.replace("Matched random / ", "Random: ")
        for ax, metric, title in zip(axes, ("macro_f1", "mean_fold_auc"),
                                     ("Macro-F1", "Mean fold AUC"), strict=True):
            ax.plot(np.arange(len(stages)), [checkpoints[s][metric] for s in stages],
                    style, linewidth=1.7, markersize=4, label=label)
            ax.set_title(title)
            ax.set_xticks(np.arange(len(stages)), stages, rotation=45, ha="right", fontsize=8)
            ax.grid(alpha=.25)
            ax.legend(fontsize=8)
    fig.suptitle("Cumulative canonical serial steps and matched random control")
    steps_path = out_dir / "EXP-SERIAL-INTERVENTION-TRAIN-001-steps.png"
    fig.savefig(steps_path, dpi=180)
    plt.close(fig)
    return final_path, steps_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args()
    paths = plot_result(args.result, args.out_dir)
    print("\n".join(map(str, paths)))


if __name__ == "__main__":
    main()
