"""Publish aggregate-only metrics from the historical local Train sensitivity result."""

import argparse
import json
import math
from pathlib import Path
from typing import Any

METRICS = {"preservation", "substantial_style", "joint", "narrative_guard_bundle"}
GUARDS = {"attribution", "framing_anchors", "negation", "certainty", "future_tense", "quotations"}
QC_GUARDS = GUARDS | {"bidirectional_nli", "entities", "numbers", "similarity"}
MATCHED = {
    "style_pass", "paraphrase_pass", "style_only", "paraphrase_only", "both_pass",
    "neither_pass", "exact_mcnemar_p", "exact_author_signflip_p", "macro_author_delta",
    "leave_one_author_out_delta_range", "author_delta",
}
PATTERN = {
    "guard_failure_counts", "narrative_failure_signatures", "joint_failure_reasons",
    "narrative_pass_among_exact_copies", "exact_copies",
    "narrative_pass_among_noncopies", "noncopies",
}


def fields(value: Any, expected: set[str], context: str) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != expected:
        raise ValueError(f"Unexpected fields in {context}")
    return value


def number(value: Any, context: str) -> int | float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"Invalid numeric value in {context}")
    return value


def matched(value: Any, holm: bool = False) -> dict[str, Any]:
    keys = MATCHED | ({"holm_mcnemar_p"} if holm else set())
    source = fields(value, keys, "matched metrics")
    if not isinstance(source["author_delta"], dict):
        raise ValueError("Invalid private author breakdown")
    result = {}
    for key in keys - {"author_delta", "leave_one_author_out_delta_range"}:
        result[key] = number(source[key], "matched metrics")
    bounds = source["leave_one_author_out_delta_range"]
    if not isinstance(bounds, list) or len(bounds) != 2:
        raise ValueError("Invalid leave-one-author-out range")
    result["leave_one_author_out_delta_range"] = [number(v, "leave-one-author-out range") for v in bounds]
    return result


def count_map(value: Any, allowed: set[str]) -> dict[str, int | float]:
    if not isinstance(value, dict):
        raise ValueError("Invalid aggregate count map")
    result = {}
    for key, count in value.items():
        if not isinstance(key, str) or not key or not set(key.split("+")) <= allowed:
            raise ValueError("Unexpected aggregate category")
        result[key] = number(count, "aggregate count")
    return result


def pattern(value: Any) -> dict[str, Any]:
    source = fields(value, PATTERN, "failure patterns")
    result = {key: number(source[key], "failure patterns") for key in PATTERN if not key.endswith(
        ("counts", "signatures", "reasons")
    )}
    result["guard_failure_counts"] = count_map(source["guard_failure_counts"], QC_GUARDS)
    result["narrative_failure_signatures"] = count_map(source["narrative_failure_signatures"], GUARDS)
    result["joint_failure_reasons"] = count_map(
        source["joint_failure_reasons"], {"preservation", "substantial_style"}
    )
    return result


def aggregate(source: Any) -> dict[str, Any]:
    source = fields(source, {"n", "authors", "input_sha256", "metrics", "error_patterns",
                             "quarantine_sensitivity"}, "historical result")
    if source["n"] != 75 or source["authors"] != 9:
        raise ValueError("Unexpected historical cohort")
    metrics = fields(source["metrics"], METRICS, "metrics")
    patterns = fields(source["error_patterns"], {"Style", "Paraphrase", "narrative_flag_contrasts"},
                      "error patterns")
    contrasts = fields(patterns["narrative_flag_contrasts"], GUARDS, "guard contrasts")
    sensitivity = fields(source["quarantine_sensitivity"], {"n", "excluded", "metrics"},
                         "quarantine sensitivity")
    excluded = sensitivity["excluded"]
    if not isinstance(excluded, list) or sensitivity["n"] != 75 - len(excluded):
        raise ValueError("Inconsistent quarantine sensitivity")
    clean_metrics = fields(sensitivity["metrics"], METRICS, "quarantine metrics")
    return {
        "experiment_id": "train-paired75-local",
        "scope": "Historical 75-source Train sensitivity; producer checks Train split, not independently reverified",
        "annotation": "Automatic checks; no human validation established",
        "n": source["n"],
        "authors": source["authors"],
        "metrics": {key: matched(metrics[key]) for key in sorted(METRICS)},
        "error_patterns": {
            "Style": pattern(patterns["Style"]),
            "Paraphrase": pattern(patterns["Paraphrase"]),
            "narrative_flag_contrasts": {key: matched(contrasts[key], holm=True) for key in sorted(GUARDS)},
        },
        "quarantine_sensitivity": {
            "n": sensitivity["n"],
            "excluded_count": len(excluded),
            "metrics": {key: matched(clean_metrics[key]) for key in sorted(METRICS)},
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.source.resolve() == args.out.resolve():
        raise ValueError("Aggregate output must not overwrite the private source")
    result = aggregate(json.loads(args.source.read_text(encoding="utf-8-sig")))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(result, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
