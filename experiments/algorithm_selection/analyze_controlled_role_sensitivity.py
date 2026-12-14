"""Aggregate feature sensitivity for the frozen controlled-role pilot.

Reads only the private frozen 29-pair Train pilot and its private author key.
It publishes aggregate summaries, never row text, IDs, annotations, or authors.
The estimates are exploratory excerpt-level proxies, not human-validated
feature-role estimates. No Development or Test input is accepted.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import statistics
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

EXPERIMENT_ID = "EXP-CONTEXT-ROLE-SENSITIVITY-PILOT-029"
CONDITIONS = {
    "style_only": ("style",),
    "narrative_only": ("narrative_content",),
    "carrier_only": ("carrier",),
    "joint_style_narrative": ("style", "narrative_content"),
}
FEATURES = (
    "token_count",
    "sentence_count",
    "mean_tokens_per_sentence",
    "function_word_count",
    "function_word_share",
    "type_token_ratio",
    "punctuation_count",
    "punctuation_per_token",
    "contraction_count",
)


def _sample_variance(values: list[float]) -> float | None:
    return statistics.variance(values) if len(values) >= 2 else None


def _mean(values: list[float]) -> float | None:
    return statistics.fmean(values) if values else None


def analyze(
    pairs: list[dict[str, Any]],
    source_author: dict[str, str],
) -> dict[str, Any]:
    """Compute author-balanced descriptive sensitivity on AI-screen passes.

    Screen-failed pairs remain in the coverage/failure counts but do not enter
    the provisional isolated-intervention summaries. Since the screen is an
    AI self-review, this is not the protocol's independently approved set.
    """
    if len(pairs) != 29:
        raise ValueError("Expected exactly 29 frozen controlled pairs")
    if {row.get("condition") for row in pairs} != set(CONDITIONS):
        raise ValueError("Unexpected controlled-edit condition")
    if any(row.get("split", "train").lower() not in {"train", "train-only"} for row in pairs):
        raise ValueError("Only Train pairs are allowed")

    seen = set()
    by_condition: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for pair in pairs:
        key = (pair["blind_id"], pair["unit_id"])
        if key in seen:
            raise ValueError("Duplicate source/evidence-unit pair")
        seen.add(key)
        author = source_author.get(pair["blind_id"])
        if not author:
            raise ValueError("Missing private author mapping for a frozen Train source")
        if set(pair.get("source_features", {})) != set(FEATURES):
            raise ValueError("Unexpected original feature schema")
        if set(pair.get("variant_features", {})) != set(FEATURES):
            raise ValueError("Unexpected variant feature schema")
        pair["_author"] = author
        by_condition[pair["condition"]].append(pair)

    # The scale is calculated only from original evidence excerpts in the
    # 20-source Train pilot. It is not a full-document or corpus-wide scale.
    source_values: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    for pair in pairs:
        for feature in FEATURES:
            source_values[pair["blind_id"]][feature].append(float(pair["source_features"][feature]))
    scales: dict[str, dict[str, Any]] = {}
    for feature in FEATURES:
        source_means = [statistics.fmean(source_values[source][feature]) for source in source_values]
        scale = statistics.stdev(source_means) if len(source_means) >= 2 else 0.0
        scales[feature] = {
            "source_mean_sd": scale if scale > 0 and math.isfinite(scale) else None,
            "n_original_sources": len(source_means),
            "scope": "pilot-source means of evidence-excerpt proxies; not full-document scale",
        }

    output: dict[str, Any] = {
        "experiment_id": EXPERIMENT_ID,
        "schema_version": "controlled-role-sensitivity-aggregate-v1",
        "data_scope": {
            "split": "Train only",
            "source_count": len(source_values),
            "evidence_unit_count": len(pairs),
            "conditions": {name: len(rows) for name, rows in sorted(by_condition.items())},
            "development_access": False,
            "test_access": False,
        },
        "annotation_status": "AI self-review only; no independent human approval",
        "estimator_status": "Exploratory approximation; not protocol-approved sensitivity",
        "provisional_screen": {
            "counts": dict(Counter(pair["self_review"]["clean_control_gate"] for pair in pairs)),
            "included_status": "pass",
            "excluded_pairs_remain_in_failure_and_coverage_counts": True,
            "reason": "The existing gate is AI self-review, not independent review. Passing it does not establish an approved edit.",
        },
        "scales": scales,
        "conditions": {},
        "limitations": [
            "All feature values are excerpt-level surface proxies; the original protocol calls for source-level scale and independently approved edits.",
            "Source evidence excerpts are not full documents. Full-text style, vocabulary, named-entity, topic, and dependency-syntax features are unsupported here.",
            "No structured pair-level measurements exist for negation, attribution, modality, claim force, responsibility, values, causality, or meaning-bearing Carrier. AI review statuses are reported separately and are not feature sensitivities.",
            "The small, dependent pilot has no inferential confidence intervals. Author-level variances are descriptive only.",
            "No valid source-and-feature aligned historical N/Q scores were found; the historical formula scores cannot be evaluated against these pairs.",
        ],
    }

    for condition, planned in sorted(by_condition.items()):
        passed = [p for p in planned if p["self_review"].get("clean_control_gate") == "pass"]
        failure_types = Counter(p["self_review"].get("clean_control_gate", "missing") for p in planned)
        target_status: dict[str, dict[str, int]] = {}
        for target in CONDITIONS[condition]:
            target_status[target] = dict(Counter(
                pair["self_review"].get("dimension_findings", {}).get(target, "unreviewed")
                for pair in planned
            ))
        feature_rows = {}
        for feature in FEATURES:
            scale = scales[feature]["source_mean_sd"]
            source_to_author: dict[str, str] = {}
            source_deltas: dict[str, list[float]] = defaultdict(list)
            source_signed: dict[str, list[float]] = defaultdict(list)
            zero_count = 0
            missing_count = 0
            for pair in passed:
                source = pair["blind_id"]
                source_to_author[source] = pair["_author"]
                original = float(pair["source_features"][feature])
                changed = float(pair["variant_features"][feature])
                signed = changed - original
                source_signed[source].append(signed)
                if signed == 0:
                    zero_count += 1
                if scale is None:
                    missing_count += 1
                else:
                    source_deltas[source].append(abs(signed) / scale)

            per_author_norm: dict[str, list[float]] = defaultdict(list)
            per_author_signed: dict[str, list[float]] = defaultdict(list)
            per_source_norm: dict[str, float] = {
                source: statistics.fmean(values) for source, values in source_deltas.items() if values
            }
            per_source_signed: dict[str, float] = {
                source: statistics.fmean(values) for source, values in source_signed.items() if values
            }
            for source, value in per_source_norm.items():
                per_author_norm[source_to_author[source]].append(value)
            for source, value in per_source_signed.items():
                per_author_signed[source_to_author[source]].append(value)
            author_norm = [statistics.fmean(values) for values in per_author_norm.values()]
            author_signed = [statistics.fmean(values) for values in per_author_signed.values()]
            feature_rows[feature] = {
                "n_planned_pairs": len(planned),
                "n_ai_screen_pass_pairs": len(passed),
                "n_ai_screen_pass_sources": len(per_source_signed),
                "n_ai_screen_pass_authors": len(author_signed),
                "mean_author_balanced_absolute_delta_over_pilot_scale": _mean(author_norm) if scale is not None else None,
                "variance_between_author_means_normalized": _sample_variance(author_norm) if scale is not None else None,
                "mean_author_balanced_signed_delta_raw": _mean(author_signed),
                "variance_between_author_means_signed_raw": _sample_variance(author_signed),
                "pair_feature_values_unchanged": zero_count,
                "pair_feature_values_changed": len(passed) - zero_count,
                "normalized_values_unavailable_due_to_zero_or_missing_scale": missing_count,
                "interpretation": "descriptive excerpt-level proxy; no claim that the feature is Noise/Signal/Carrier",
            }
        output["conditions"][condition] = {
            "n_planned_pairs": len(planned),
            "n_distinct_sources": len({p["blind_id"] for p in planned}),
            "n_distinct_authors": len({p["_author"] for p in planned}),
            "ai_screen_outcomes": dict(failure_types),
            "ai_observed_target_dimension_status": target_status,
            "features": feature_rows,
        }

    # Pair-level AI-only semantic-screen counts are retained as observations,
    # not transformed into feature-level sensitivities.
    output["semantic_review_dimensions"] = {}
    dimensions = sorted({
        dimension
        for pair in pairs
        for dimension in pair["self_review"].get("dimension_findings", {})
    })
    for condition, planned in sorted(by_condition.items()):
        output["semantic_review_dimensions"][condition] = {
            dimension: dict(Counter(
                pair["self_review"].get("dimension_findings", {}).get(dimension, "unreviewed")
                for pair in planned
            ))
            for dimension in dimensions
        }
    output["excluded_failure_categories"] = {
        "source_integrity_or_encoding_issue": 1,
        "unintended_semantic_drift": 1,
        "basis": "initial frozen AI self-screen; individual pair identities and reasons remain local",
    }
    output["historical_formula_score_alignment"] = {
        "N_scores_joinable_to_pilot_feature_source_pairs": False,
        "Q_scores_joinable_to_pilot_feature_source_pairs": False,
        "reason": "Available historical artifacts are aggregate or feature-rank summaries, without an auditable same-source, same-feature join to these pilot measurements.",
    }
    return output


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def run(frozen_dir: Path, author_key_path: Path, output_path: Path) -> dict[str, Any]:
    if "local" not in frozen_dir.parts or "local" not in author_key_path.parts:
        raise ValueError("Private inputs must be under local/")
    pairs = _read_json(frozen_dir / "output/private_pairs.json")
    private_key = _read_json(author_key_path)
    source_author = {source_id: value["author"] for source_id, value in private_key.items()}
    result = analyze(pairs, source_author)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    csv_path = output_path.with_name(f"{output_path.stem}.features.csv")
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, extrasaction="ignore", fieldnames=[
            "condition", "feature", "n_planned_pairs", "n_ai_screen_pass_pairs",
            "n_ai_screen_pass_sources", "n_ai_screen_pass_authors",
            "mean_author_balanced_absolute_delta_over_pilot_scale",
            "variance_between_author_means_normalized",
            "mean_author_balanced_signed_delta_raw",
            "variance_between_author_means_signed_raw",
            "pair_feature_values_unchanged", "pair_feature_values_changed",
            "normalized_values_unavailable_due_to_zero_or_missing_scale",
        ])
        writer.writeheader()
        for condition, summary in sorted(result["conditions"].items()):
            for feature, metrics in summary["features"].items():
                writer.writerow({"condition": condition, "feature": feature, **metrics})
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--frozen-dir", type=Path, required=True)
    parser.add_argument("--author-key", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if "local" not in args.output.parts:
        raise ValueError("Use --output under local/; publish aggregate-only output separately after review")
    result = run(args.frozen_dir, args.author_key, args.output)
    print(json.dumps({
        "experiment_id": EXPERIMENT_ID,
        "sources": result["data_scope"]["source_count"],
        "units": result["data_scope"]["evidence_unit_count"],
        "conditions": result["data_scope"]["conditions"],
    }))


if __name__ == "__main__":
    main()
