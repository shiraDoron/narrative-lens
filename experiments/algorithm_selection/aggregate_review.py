"""Publish aggregate counts from a local-only AI Fixed Template review."""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

PROTOCOL = (
    "Compare each rendering to Original for omitted claims/numbers, meaning, attribution, stance, "
    "responsibility, modality, causality and strength. For each of 13 Ultra fields assess source "
    "support as direct, partial, reasonable inference, unsupported/wrong role, or empty. Do not use classifier output."
)


def run(source: Path) -> dict:
    raw = source.read_bytes()
    review = json.loads(raw)
    if not review.get("blind_to_classifier_predictions") or review.get("qwen_used_as_reviewer"):
        raise ValueError("Review must be prediction-blind and must not use Qwen as its adjudicator")
    cases = review["cases"]
    if len(cases) != 3 or any(len(c["field_support"]) != 13 for c in cases):
        raise ValueError("Expected three Train sources and 39 field judgments")
    field_support = Counter(v for case in cases for v in case["field_support"].values())
    axis_counts = {}
    for axis in cases[0]["soft_axes"]:
        axis_counts[axis] = Counter(c[arm][axis] for c in cases for arm in ("soft_axes", "ultra_axes"))
    return {
        "experiment_id": "EXP-FIXED-CODEX-TRAIN-004B",
        "reviewer": "Codex AI assistant; model version not exposed",
        "split": "Train",
        "sources": len(cases),
        "renderings": 2 * len(cases),
        "axis_judgments": sum(len(c[arm]) for c in cases for arm in ("soft_axes", "ultra_axes")),
        "field_cells": sum(len(c["field_support"]) for c in cases),
        "field_support_counts": dict(field_support),
        "axis_counts_by_both_renderings": {k: dict(v) for k, v in axis_counts.items()},
        "decision_sha256_local": hashlib.sha256(raw).hexdigest(),
        "protocol": PROTOCOL,
        "limitations": [
            "AI exploratory review; not human validation or independent adjudication.",
            "Three additional Train sources only; deterministic hash-order selection.",
            "Classifier predictions were not viewed before these judgments.",
            "Prior familiarity with these research materials limits blinding.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local-review", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.local_review)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
