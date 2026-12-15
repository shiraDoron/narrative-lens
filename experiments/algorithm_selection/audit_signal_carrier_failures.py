"""Aggregate a fixed Train-only audit of Signal/Carrier extraction coverage.

This diagnostic reads only the frozen 96-source Train export and existing
AI-only annotation bundles. It emits no source rows, IDs, text, spans, authors,
or per-source rationales. It does not train a classifier or alter annotations.
"""

from __future__ import annotations

import csv
import hashlib
import json
import statistics
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from experiments.selective_neutralization.sampling import select_train_pilot
from neutralization.semantic_decomposition.anchored_evidence import (
    evidence_text,
    extract_anchored_evidence,
)

ROOT = Path(__file__).resolve().parents[2]
TRAIN = ROOT / "local/recovered/20261208/converted/train_only.csv"
ANNOTATIONS = ROOT / "local/recovered/20261208/frozen_inputs/train_blind_roles"
EVIDENCE = ANNOTATIONS / "model1_ai_train96_evidence_adjudicated_for_runner.json"
ROLES = ANNOTATIONS / "model1_ai_train96_roles_adjudicated_for_runner.json"
ALIGNMENT = ANNOTATIONS / "model1_ai_signal_alignment_adjudication_53_local.json"
OUTPUT = ROOT / "results/algorithm_selection/EXP-SIGNAL-CARRIER-FAILURE-TRAIN-001.json"
MANIFEST = ROOT / "results/algorithm_selection/EXP-SIGNAL-CARRIER-FAILURE-TRAIN-001.manifest.json"
EXPERIMENT_ID = "EXP-SIGNAL-CARRIER-FAILURE-TRAIN-001"
EXPECTED_TRAIN_SHA256 = "08f7b973f2f5daf820a62d3c7021e85d20726713c8791c0182e7924d546ee712"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def span_coverage(text: str, spans: list[dict[str, Any]]) -> float:
    """Fraction of source characters covered by the union of exact spans."""
    if not text:
        return 0.0
    covered = bytearray(len(text))
    for span in spans:
        start, end = span.get("start"), span.get("end")
        if not isinstance(start, int) or not isinstance(end, int) or not 0 <= start < end <= len(text):
            raise ValueError("Invalid annotation span")
        if text[start:end] != span.get("text"):
            raise ValueError("Annotation span does not match exact Train source")
        covered[start:end] = b"\x01" * (end - start)
    return sum(covered) / len(text)


def _mean(values: list[float]) -> float:
    return float(statistics.mean(values)) if values else 0.0


def _summary(values: list[float]) -> dict[str, float]:
    if not values:
        return {"mean": 0.0, "median": 0.0, "min": 0.0, "max": 0.0}
    return {
        "mean": _mean(values),
        "median": float(statistics.median(values)),
        "min": float(min(values)),
        "max": float(max(values)),
    }


def analyze() -> tuple[dict[str, Any], dict[str, Any]]:
    if sha256(TRAIN) != EXPECTED_TRAIN_SHA256:
        raise ValueError("Train fingerprint differs from the frozen 96-source input")
    with TRAIN.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    by_id = {row["pair_id"]: row for row in rows}
    if len(rows) != 96 or len(by_id) != 96:
        raise ValueError("Expected exactly 96 uniquely keyed frozen Train sources")
    authors = {row["author"] for row in rows}
    if len(authors) != 9:
        raise ValueError("Expected the frozen nine-author Train cohort")

    evidence = json.loads(EVIDENCE.read_text(encoding="utf-8"))
    roles = json.loads(ROLES.read_text(encoding="utf-8"))
    alignment = json.loads(ALIGNMENT.read_text(encoding="utf-8"))
    for bundle in (evidence, roles):
        if bundle.get("source_count") != 96 or bundle.get("train_sha256") != EXPECTED_TRAIN_SHA256:
            raise ValueError("Annotation bundle does not match frozen Train")
        if bundle.get("review_type") != "ai":
            raise ValueError("Expected explicitly AI-only annotation bundles")
    if alignment.get("source_count") != 53 or alignment.get("train_sha256") != EXPECTED_TRAIN_SHA256:
        raise ValueError("Alignment adjudication does not match the frozen 53-case review")
    if alignment.get("review_type") != "ai":
        raise ValueError("Expected explicitly AI-only alignment adjudication")

    evidence_by_id = {row["pair_id"]: row for row in evidence["sources"]}
    roles_by_id = {row["pair_id"]: row for row in roles["sources"]}
    if set(evidence_by_id) != set(by_id) or set(roles_by_id) != set(by_id):
        raise ValueError("Train and annotation source keys do not match")
    if len(evidence_by_id) != 96 or len(roles_by_id) != 96:
        raise ValueError("Duplicate annotation source keys")

    selected_ids = set(select_train_pilot([(row["pair_id"], row["author"]) for row in rows]))
    if len(selected_ids) != 20:
        raise ValueError("Frozen author-balanced selector must return 20 sources")
    alignment_rows = alignment["rulings"]
    if len(alignment_rows) != 53 or len({row["pair_id"] for row in alignment_rows}) != 53:
        raise ValueError("Expected 53 unique pre-existing alignment cases")
    if not {row["pair_id"] for row in alignment_rows}.issubset(by_id):
        raise ValueError("Alignment cases include a source outside Train")

    per_source: dict[str, dict[str, Any]] = {}
    reviewer_counts: Counter[str] = Counter()
    facet_status: dict[str, Counter[str]] = defaultdict(Counter)
    for pair_id, row in by_id.items():
        text = row["original"]
        role = roles_by_id[pair_id]
        sig, car = role["signal"], role["carrier"]
        if sig["status"] != "present" or car["status"] != "present":
            raise ValueError("Existing 96-source role package has non-present Signal/Carrier")
        signal_cov = span_coverage(text, sig["spans"])
        carrier_cov = span_coverage(text, car["spans"])
        union_cov = span_coverage(text, sig["spans"] + car["spans"])
        lexical = extract_anchored_evidence(text)
        for facet, annotation in evidence_by_id[pair_id]["facets"].items():
            facet_status[facet][annotation["status"]] += 1
            for span in annotation.get("spans", []):
                span_coverage(text, [span])
        reviewer_counts[role.get("role_reviewer", "unknown")] += 1
        per_source[pair_id] = {
            "author": row["author"],
            "narrative": row["narrative_name"],
            "batch": "canonical20" if pair_id in selected_ids else "other76",
            "signal": signal_cov,
            "carrier": carrier_cov,
            "union": union_cov,
            "lexical_fraction": len(evidence_text(lexical)) / len(text) if text else 0.0,
            "lexical_anchors": len(lexical["anchors"]),
        }

    def representation_summary(subset: list[dict[str, Any]]) -> dict[str, Any]:
        return {
            "sources": len(subset),
            "signal_character_coverage": _summary([item["signal"] for item in subset]),
            "carrier_character_coverage": _summary([item["carrier"] for item in subset]),
            "signal_carrier_union_character_coverage": _summary([item["union"] for item in subset]),
            "lexical_extractor_character_coverage": _summary([item["lexical_fraction"] for item in subset]),
            "lexical_extractor_zero_anchor_sources": sum(item["lexical_anchors"] == 0 for item in subset),
            "lexical_extractor_mean_anchor_sentences": _mean([float(item["lexical_anchors"]) for item in subset]),
        }

    all_items = list(per_source.values())
    canonical = [item for item in all_items if item["batch"] == "canonical20"]
    other = [item for item in all_items if item["batch"] == "other76"]
    by_author: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    by_narrative_batch: dict[tuple[str, str], list[float]] = defaultdict(list)
    by_narrative: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in all_items:
        by_author[item["author"]][item["batch"]].append(item["signal"])
        by_narrative_batch[(item["batch"], item["narrative"])].append(item["signal"])
        by_narrative[item["narrative"]].append(item)
    author_differences = [
        _mean(values["canonical20"]) - _mean(values["other76"])
        for values in by_author.values()
        if values["canonical20"] and values["other76"]
    ]

    findings = Counter(row["finding"] for row in alignment_rows)
    supplements = Counter(row.get("supplemented_facet") or "none" for row in alignment_rows)
    alignment_by_narrative: dict[str, Counter[str]] = defaultdict(Counter)
    alignment_by_author: dict[str, Counter[str]] = defaultdict(Counter)
    alignment_by_batch: dict[str, Counter[str]] = defaultdict(Counter)
    sample_facets: Counter[str] = Counter()
    sample_alignment = [row for row in alignment_rows if row["pair_id"] in selected_ids]
    for row in alignment_rows:
        source = per_source[row["pair_id"]]
        alignment_by_narrative[source["narrative"]][row["finding"]] += 1
        alignment_by_author[source["author"]][row["finding"]] += 1
        alignment_by_batch[source["batch"]][row["finding"]] += 1
        if row["pair_id"] in selected_ids:
            sample_facets[row.get("supplemented_facet") or "none"] += 1

    alignment_narrative_summary = {
        label: {
            "alignment_cases": sum(counts.values()),
            "missing_narrative_evidence": counts["narrative_evidence_missing_from_12_facets"],
            "boundary_or_multifacet": counts["boundary_or_multi_facet_schema_only"],
        }
        for label, counts in alignment_by_narrative.items()
    }
    author_case_rates = [
        counts["narrative_evidence_missing_from_12_facets"] / sum(counts.values())
        for counts in alignment_by_author.values()
        if sum(counts.values())
    ]
    result: dict[str, Any] = {
        "experiment_id": EXPERIMENT_ID,
        "scope": "96 verified Train sources; no Development or Test",
        "annotation_provenance": "AI-only; exact runtime versions unavailable; no human validation",
        "sample": {
            "selection": "existing select_train_pilot; source-author keyed before text review",
            "selection_experiment_id": "EXP-SEL-TRAIN-020",
            "seed": 20261207,
            "sources": 20,
            "authors": len({row["author"] for row in rows if row["pair_id"] in selected_ids}),
            "existing_alignment_cases": len(sample_alignment),
            "missing_evidence_among_those_cases": sum(
                row["finding"] == "narrative_evidence_missing_from_12_facets" for row in sample_alignment
            ),
            "supplement_facets_among_those_cases": dict(sample_facets),
            "note": "Only sources already in the 53-case alignment set have an adjudication; remaining sample sources are not negatives.",
        },
        "span_coverage_by_annotation_batch": {
            "canonical20_model2_ai": representation_summary(canonical),
            "other76_codex_ai": representation_summary(other),
            "paired_author_signal_coverage_difference_canonical_minus_other": {
                "authors_with_both_batches": len(author_differences),
                **_summary(author_differences),
                "authors_positive": sum(value > 0 for value in author_differences),
            },
            "signal_coverage_by_batch_and_narrative": {
                f"{batch}_{label}": {"sources": len(values), "mean": _mean(values)}
                for (batch, label), values in by_narrative_batch.items()
            },
        },
        "lexical_rule_extractor": {
            "all96": representation_summary(all_items),
            "fixed20": representation_summary(canonical),
            "by_narrative": {
                label: {
                    "sources": len(items),
                    "zero_anchor_sources": sum(item["lexical_anchors"] == 0 for item in items),
                    "mean_selected_character_fraction": _mean([item["lexical_fraction"] for item in items]),
                }
                for label, items in by_narrative.items()
            },
        },
        "alignment_adjudication_53": {
            "review_type": "AI",
            "cases": sum(findings.values()),
            "findings": dict(findings),
            "supplement_facets": dict(supplements),
            "by_narrative": alignment_narrative_summary,
            "by_author_rate_distribution": {
                "authors_with_alignment_cases": len(author_case_rates),
                "authors_with_at_least_one_missing_evidence_case": sum(
                    counts["narrative_evidence_missing_from_12_facets"] > 0
                    for counts in alignment_by_author.values()
                ),
                **_summary(author_case_rates),
            },
            "by_annotation_batch": {
                batch: {
                    "alignment_cases": sum(counts.values()),
                    "missing_narrative_evidence": counts["narrative_evidence_missing_from_12_facets"],
                    "boundary_or_multifacet": counts["boundary_or_multi_facet_schema_only"],
                }
                for batch, counts in alignment_by_batch.items()
            },
        },
        "facet_status_counts": {facet: dict(statuses) for facet, statuses in facet_status.items()},
        "interpretation_limits": [
            "Span character coverage measures geometry, not semantic completeness or correctness.",
            "The 53 alignment cases were selected for a Signal/facet mismatch and are not a random sample of all sources.",
            "The canonical 20 and other 76 were annotated in different AI batches; their texts are not matched, so the gap is confounded with annotator, batch, source, topic, and sampling.",
            "Author and narrative group counts are descriptive; the corpus is small and author/topic/narrative are confounded.",
            "A source without an alignment ruling is unreviewed for this specific failure, not a negative case.",
            "No labels or annotations were changed; no classifier or model was run; no Development or Test was accessed.",
        ],
    }
    manifest = {
        "experiment_id": EXPERIMENT_ID,
        "status": "completed_diagnostic_ai_only",
        "reference_commit": "b1a46dfa1641e15f52a0766164b85cea04dcfe97",
        "analysis_status": "Exploratory retrospective audit; the 20-source cohort was fixed by the earlier EXP-SEL-TRAIN-020 sampler, but this failure analysis was not preregistered.",
        "dataset": "verified frozen Train only; 96 sources; 9 authors",
        "preselected_sample": "EXP-SEL-TRAIN-020 select_train_pilot; 20 sources; seed 20261207",
        "inputs": {str(path.relative_to(ROOT)): sha256(path) for path in (TRAIN, EVIDENCE, ROLES, ALIGNMENT)},
        "code": str(Path(__file__).relative_to(ROOT)),
        "code_sha256": sha256(Path(__file__).resolve()),
        "output": str(OUTPUT.relative_to(ROOT)),
        "outputs": "aggregate only; no source IDs, texts, spans, author values or rationales",
        "model_versions": "Existing AI annotation runtimes not independently recorded; no new model called",
        "rights": "No text or row-level data included in Git",
        "test_or_development_access": False,
    }
    return result, manifest


def main() -> None:
    result, manifest = analyze()
    OUTPUT.write_text(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    manifest["aggregate_sha256"] = sha256(OUTPUT)
    MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{EXPERIMENT_ID}: aggregate and manifest saved")


if __name__ == "__main__":
    main()
