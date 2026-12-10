"""Train-only feasibility audit for existing evidence annotations vs context-u-v1.

Reads only the hash-verified 96-source Train join and three matching local AI
annotation artifacts. It emits aggregate counts only; it never reads Dev/Test.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Mapping

EXPECTED_TRAIN_SHA256 = "08f7b973f2f5daf820a62d3c7021e85d20726713c8791c0182e7924d546ee712"
EXPECTED_SOURCES = 96
FACETS = (
    "facts", "stance", "entities", "attribution", "values", "responsibility",
    "causality", "numbers", "negation", "modality", "intensity", "irony",
)
NARRATIVE_LABELS = {"left-wing", "right-wing"}
TOPIC_TO_DOMAIN = {
    "elections": "governance", "government": "governance", "economy": "economy",
    "security": "security_foreign_relations", "law": "law_rights", "rights": "law_rights",
    "health": "health_services", "technology": "environment_science",
    "environment": "environment_science", "culture": "society_culture",
    "religion": "society_culture", "history": "society_culture", "unknown": "unknown",
}
STATUSES = {"present", "absent", "unknown", "unreviewed"}
ROOT = Path(__file__).resolve().parents[2]
LOCAL = ROOT / "local"
TRAIN_PATH = LOCAL / "algorithm_selection" / "train_only_verified.csv"
TRAIN_MANIFEST_PATH = LOCAL / "algorithm_selection" / "train_only_verified.manifest.json"
EVIDENCE_PATH = LOCAL / "recovered" / "20261208" / "frozen_inputs" / "train_blind_roles" / \
    "model1_ai_train96_evidence_adjudicated_for_runner.json"
ROLES_PATH = LOCAL / "recovered" / "20261208" / "frozen_inputs" / "train_blind_roles" / \
    "model1_ai_train96_roles_adjudicated_for_runner.json"
TOPIC_PATH = LOCAL / "recovered" / "20261208" / "corpus_confounds" / "blind_topics_original_ai.json"
OUTPUT_PATH = ROOT / "results" / "algorithm_selection" / "EXP-CONTEXT-U-CORPUS-FIT-TRAIN-001.json"


class InputMismatch(ValueError):
    """A generic Train-only input-integrity failure."""


def _read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise InputMismatch("Train-only annotations unavailable or invalid")
    return value


def _verify_span(text: str, span: Mapping[str, Any]) -> None:
    start, end, quote = span.get("start"), span.get("end"), span.get("text")
    if (not isinstance(start, int) or isinstance(start, bool) or not isinstance(end, int)
            or isinstance(end, bool) or not isinstance(quote, str) or not quote
            or not 0 <= start < end <= len(text) or text[start:end] != quote):
        raise InputMismatch("Train-only annotation span integrity check failed")


def load_verified_train() -> list[dict[str, Any]]:
    digest = hashlib.sha256(TRAIN_PATH.read_bytes()).hexdigest()
    manifest = _read_json(TRAIN_MANIFEST_PATH)
    if digest != EXPECTED_TRAIN_SHA256 or manifest.get("train_only_output_sha256") != digest:
        raise InputMismatch("Verified Train artifact hash mismatch")
    with TRAIN_PATH.open(encoding="utf-8-sig", newline="") as stream:
        records = list(csv.DictReader(stream))
    expected_fields = {"pair_id", "author", "narrative_name", "original", "few_shot", "soft", "ultra"}
    if (set(manifest.get("fields", [])) != expected_fields
            or not records or set(records[0]) != expected_fields
            or len(records) != EXPECTED_SOURCES
            or len({row.get("pair_id") for row in records}) != EXPECTED_SOURCES):
        raise InputMismatch("Verified Train source inventory mismatch")
    return records


def _index_sources(payload: Mapping[str, Any], expected_ids: set[str], *, kind: str) -> dict[str, dict[str, Any]]:
    provenance_ok = (
        isinstance(payload.get("review"), str) and "ai" in payload["review"].casefold()
        if kind == "topic" else payload.get("review_type") == "ai"
    )
    if (payload.get("train_sha256") != EXPECTED_TRAIN_SHA256
            or payload.get("source_count", EXPECTED_SOURCES if kind == "topic" else None) != EXPECTED_SOURCES
            or not provenance_ok):
        raise InputMismatch("Train-only AI annotation manifest mismatch")
    rows = payload.get("sources") if kind != "topic" else payload.get("rows")
    if not isinstance(rows, list):
        raise InputMismatch("Train-only annotation rows unavailable")
    indexed = {row.get("pair_id"): row for row in rows if isinstance(row, dict)}
    if len(indexed) != EXPECTED_SOURCES or set(indexed) != expected_ids:
        raise InputMismatch("Train-only annotation source IDs do not match")
    return indexed


def _validate_annotations(records: list[dict[str, Any]], evidence: Mapping[str, Any],
                          roles: Mapping[str, Any], topics: Mapping[str, Any]) -> None:
    text_by_id = {row["pair_id"]: row["original"] for row in records}
    for pair_id, row in evidence.items():
        facets = row.get("facets", {})
        if set(facets) != set(FACETS):
            raise InputMismatch("Train-only evidence facet schema mismatch")
        for item in facets.values():
            if item.get("status") not in STATUSES or not isinstance(item.get("spans", []), list):
                raise InputMismatch("Train-only evidence status mismatch")
            if (item["status"] == "present") != bool(item.get("spans", [])):
                raise InputMismatch("Train-only evidence status/span consistency check failed")
            for span in item.get("spans", []):
                _verify_span(text_by_id[pair_id], span)
    for pair_id, row in roles.items():
        for role in ("signal", "carrier", "removable_text_noise",
                     "statistical_feature_level_shortcut_candidates"):
            item = row.get(role, {})
            if item.get("status") not in STATUSES or not isinstance(item.get("spans", []), list):
                raise InputMismatch("Train-only role status mismatch")
            if (item["status"] == "present") != bool(item.get("spans", [])):
                raise InputMismatch("Train-only role status/span consistency check failed")
            for span in item.get("spans", []):
                _verify_span(text_by_id[pair_id], span)
    if not all(isinstance(row.get("topic"), str) and row["topic"].strip() for row in topics.values()):
        raise InputMismatch("Train-only topic labels are missing")
    if not all(str(row.get("narrative_name", "")).casefold() in NARRATIVE_LABELS for row in records):
        raise InputMismatch("Frozen Train narrative label inventory mismatch")


def _cell_summary(records: list[dict[str, Any]], signature_by_source: Mapping[str, Any],
                  *, min_authors: int = 5, min_articles_per_author: int = 2) -> dict[str, int]:
    cells: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in records:
        cells[(str(signature_by_source[row["pair_id"]]), str(row["topic"]).casefold())].append(row)
    multi_author = 0
    narrative_var = 0
    min_support = 0
    singleton = 0
    for rows in cells.values():
        authors: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for row in rows:
            authors[row["author"]].append(row)
        if len(authors) >= 2:
            multi_author += 1
        if len({str(row["narrative_name"]).casefold() for row in rows}) >= 2:
            narrative_var += 1
        if len(rows) == 1:
            singleton += 1
        if len(authors) >= min_authors and all(
            len({item["pair_id"] for item in items}) >= min_articles_per_author
            for items in authors.values()
        ):
            min_support += 1
    return {
        "n_ut_cells": len(cells), "singleton_ut_cells": singleton,
        "ut_cells_with_multiple_authors": multi_author,
        "ut_cells_with_both_narrative_labels": narrative_var,
        "ut_cells_meeting_5_author_2_distinct_source_floor": min_support,
    }


def _status_profile(pair_id: str, evidence: Mapping[str, Any], roles: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "facets": {facet: evidence[pair_id]["facets"][facet]["status"] for facet in FACETS},
        "signal": roles[pair_id]["signal"]["status"],
        "carrier": roles[pair_id]["carrier"]["status"],
    }


def summarize_fit(records: list[dict[str, Any]], evidence: Mapping[str, Any],
                  roles: Mapping[str, Any], topics: Mapping[str, Any]) -> dict[str, Any]:
    ids = {row["pair_id"] for row in records}
    topics_by_id = {pair_id: str(topics[pair_id]["topic"]).strip().casefold() for pair_id in ids}
    joined = [{**row, "topic": topics_by_id[row["pair_id"]]} for row in records]
    mapped = {pair_id: TOPIC_TO_DOMAIN.get(topic, "other") for pair_id, topic in topics_by_id.items()}
    domain_counts = Counter(mapped.values())

    # Explicit all-unknown U is a valid missingness encoding but contains no
    # observed context information. Domain-only U is a Topic-derived proxy.
    unknown_sig = {pair_id: "all-six-unknown" for pair_id in ids}
    unknown_coverage = _cell_summary(joined, unknown_sig)
    domain_coverage = _cell_summary(joined, mapped)

    status_signatures = {
        pair_id: json.dumps(_status_profile(pair_id, evidence, roles), sort_keys=True, ensure_ascii=False)
        for pair_id in ids
    }
    status_counts = Counter(status_signatures.values())
    facet_status_counts = {
        facet: dict(Counter(evidence[pair_id]["facets"][facet]["status"] for pair_id in ids))
        for facet in FACETS
    }
    role_status_counts = {
        role: dict(Counter(roles[pair_id][role]["status"] for pair_id in ids))
        for role in ("signal", "carrier", "removable_text_noise",
                     "statistical_feature_level_shortcut_candidates")
    }
    full_evidence_signatures = {}
    for pair_id in ids:
        payload = {"facets": evidence[pair_id]["facets"],
                   "signal": roles[pair_id]["signal"], "carrier": roles[pair_id]["carrier"]}
        canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        full_evidence_signatures[pair_id] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    full_evidence_counts = Counter(full_evidence_signatures.values())

    topic_narrative_cells: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    topic_rows: dict[str, list[dict[str, Any]]] = defaultdict(list)
    author_labels: dict[str, Counter[str]] = defaultdict(Counter)
    for row in joined:
        narrative = str(row["narrative_name"]).casefold()
        topic_narrative_cells[(row["topic"], narrative)].append(row)
        topic_rows[row["topic"]].append(row)
        author_labels[row["author"]][narrative] += 1
    both_label_topics = [rows for rows in topic_rows.values()
                         if len({str(row["narrative_name"]).casefold() for row in rows}) == 2]
    topics_with_both_labels_supported_by_two_authors_per_label = sum(
        all(len({row["author"] for row in rows if str(row["narrative_name"]).casefold() == label}) >= 2
            for label in NARRATIVE_LABELS)
        for rows in both_label_topics
    )

    # Descriptive author-label association. This is not a causal or independent
    # narrative-generalization estimate.
    labels = Counter(str(row["narrative_name"]).casefold() for row in joined)
    author_counts = Counter(row["author"] for row in joined)
    mutual_information = 0.0
    for author, counts in author_labels.items():
        for label, n_joint in counts.items():
            joint = n_joint / len(joined)
            pa = author_counts[author] / len(joined)
            py = labels[label] / len(joined)
            mutual_information += joint * math.log2(joint / (pa * py))
    chi2 = 0.0
    for author, counts in author_labels.items():
        for label in NARRATIVE_LABELS:
            observed = counts[label]
            expected = author_counts[author] * labels[label] / len(joined)
            chi2 += (observed - expected) ** 2 / expected
    cramers_v = math.sqrt(chi2 / (len(joined) * min(len(author_counts) - 1, len(labels) - 1)))
    mixed_author_items = sum(sum(counts.values()) for counts in author_labels.values() if len(counts) > 1)

    status_plus_topic = _cell_summary(joined, status_signatures)
    full_evidence_plus_topic = _cell_summary(joined, full_evidence_signatures)
    return {
        "experiment_id": "EXP-CONTEXT-U-CORPUS-FIT-TRAIN-001",
        "scope": "verified Train only; no classifier trained; no Development or Test opened",
        "n_sources": len(joined), "n_authors": len(author_counts),
        "annotation_provenance": {
            "evidence_review": "AI", "signal_carrier_review": "AI", "topic_review": "AI",
            "narrative_labels": "existing frozen labels; not independent human validation",
        },
        "conversion_assessment": {
            "source_id_alignment": "all 96 pair_id values match across verified Train and the three annotation artifacts",
            "losslessly_preservable": ["12 source-level Evidence facet states and exact spans",
                                       "source-level Signal and Carrier states/spans",
                                       "existing AI Topic values", "existing frozen narrative labels with their distinct provenance"],
            "cannot_be_converted_to_complete_context_u_v1": [
                "The existing evidence bundle has no atomic evidence-unit IDs or evidence-unit types.",
                "No six-field U signature exists; unknown is the only non-invented value for each missing U field.",
                "Current source-level facet and role annotations do not preserve a per-unit relation between U, Evidence, Signal and Carrier.",
            ],
            "article_family_ids_available": False,
            "article_repetition_claim_supported": False,
            "note": "A source-level transfer is possible, but asserting evidence-unit structure or article independence would add unsupported information.",
        },
        "existing_annotation_state_counts": {
            "evidence_facets": facet_status_counts,
            "signal_carrier_and_noise": role_status_counts,
            "topic_unknown_sources": sum(topic == "unknown" for topic in topics_by_id.values()),
        },
        "field_availability": {
            "domain": {"derivable_from_topic_proxy": len(joined) - sum(topics_by_id[i] == "unknown" for i in ids),
                       "unknown_topic": sum(topics_by_id[i] == "unknown" for i in ids),
                       "unmapped_topic": sum(topics_by_id[i] not in TOPIC_TO_DOMAIN for i in ids),
                       "independent_U_annotation": 0,
                       "note": "Topic-to-domain coarsening is deterministic from AI Topic, so U is redundant given T."},
            "event_type": {"independent_annotations": 0, "requires_review": True},
            "relation": {"independent_annotations": 0, "requires_review": True,
                         "note": "Facet presence does not recover relation type, direction or scope."},
            "participant_pattern": {"independent_annotations": 0, "requires_review": True},
            "target_type": {"independent_annotations": 0, "requires_review": True},
            "scope": {"independent_annotations": 0, "requires_review": True},
        },
        "signature_comparison": {
            "full_context_u": {"computable": False, "reason": "None of the six U fields was independently annotated as a U signature."},
            "all_six_unknown": {"distinct_signatures": 1, "singleton_signatures": 0,
                                "ut_cells": unknown_coverage},
            "domain_only_topic_derived_proxy": {
                "distinct_signatures": len(domain_counts),
                "singleton_signatures": sum(n == 1 for n in domain_counts.values()),
                "ut_cells": domain_coverage,
            },
            "evidence_facet_status_profile_not_U": {
                "distinct_signatures": len(status_counts),
                "singleton_signatures": sum(n == 1 for n in status_counts.values()),
                "sources_in_singleton_signatures": sum(n for n in status_counts.values() if n == 1),
                "ut_cells_after_topic_conditioning": status_plus_topic,
            },
            "full_anchored_evidence_payload_not_U": {
                "distinct_signatures": len(full_evidence_counts),
                "singleton_signatures": sum(n == 1 for n in full_evidence_counts.values()),
                "ut_cells_after_topic_conditioning": full_evidence_plus_topic,
                "note": "Fingerprint includes source-anchored spans; it is a cardinality stress test, not a proposed U code."},
        },
        "topic_narrative_support": {
            "distinct_topics_including_unknown": len(topic_rows),
            "occupied_topic_narrative_cells": len(topic_narrative_cells),
            "topic_cells_with_both_narrative_labels": len(both_label_topics),
            "both_label_topics_with_at_least_two_authors_per_label":
                topics_with_both_labels_supported_by_two_authors_per_label,
            "occupied_topic_narrative_cells_with_multiple_authors": sum(
                len({row["author"] for row in rows}) >= 2 for rows in topic_narrative_cells.values()
            ),
        },
        "author_label_confounding": {
            "n_authors": len(author_counts),
            "authors_with_both_frozen_labels": sum(len(counts) > 1 for counts in author_labels.values()),
            "sources_from_mixed_label_authors": mixed_author_items,
            "cramers_v_author_by_label": round(cramers_v, 6),
            "empirical_mutual_information_author_label_bits": round(mutual_information, 6),
            "interpretation": "Descriptive association in this small Train sample; not causal and not a human-label validity measure.",
        },
        "conditional_information_assessment": {
            "meaningful_estimate_now": False,
            "reasons": [
                "Full U is missing; the Topic-derived domain proxy adds no information once T is conditioned on.",
                "Only one author contributes both frozen narrative labels, so author and label are strongly confounded.",
                "The 12-facet status profile has many singleton signatures; exact anchored evidence is unique for every source.",
                "Any conditional-information estimate using those signatures would be sparse and strongly estimator-dependent.",
            ],
        },
        "bounded_pilot": {
            "possible": True,
            "allowed_claim": "Train-only coverage and sensitivity diagnostic using U=domain proxy; equivalent to conditioning on Topic, not a test of full context-u-v1.",
            "not_supported": "No confirmatory conditional-information claim or held-author generalization result.",
            "remaining_annotation_need": "Independent U review of event_type, relation, participant_pattern, target_type and scope, plus adjudication of domain, all blind to labels and authors.",
        },
        "limits": [
            "All Evidence, Topic and Signal/Carrier judgments counted here are AI annotations, not human validation.",
            "Existing narrative labels are treated as frozen labels only; no label was changed.",
            "The topic-to-domain map is a deterministic diagnostic crosswalk, not an independent U annotation.",
            "Only aggregate counts are returned; source text, IDs, author identities and row-level results are not serialized.",
        ],
    }


def run() -> dict[str, Any]:
    records = load_verified_train()
    ids = {row["pair_id"] for row in records}
    evidence_payload = _read_json(EVIDENCE_PATH)
    role_payload = _read_json(ROLES_PATH)
    topic_payload = _read_json(TOPIC_PATH)
    evidence = _index_sources(evidence_payload, ids, kind="evidence")
    roles = _index_sources(role_payload, ids, kind="roles")
    topics = _index_sources(topic_payload, ids, kind="topic")
    if topic_payload.get("blind_to_author_fields_and_labels") is not True:
        raise InputMismatch("Train-only topic review blinding metadata mismatch")
    if not all(payload.get("blind_to_authors") is True and payload.get("blind_to_rewrites") is True
               and payload.get("blind_to_source_labels") is True for payload in (evidence_payload, role_payload)):
        raise InputMismatch("Train-only evidence review blinding metadata mismatch")
    _validate_annotations(records, evidence, roles, topics)
    return summarize_fit(records, evidence, roles, topics)


if __name__ == "__main__":
    result = run()
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"experiment_id": result["experiment_id"], "sources": result["n_sources"],
                      "authors": result["n_authors"], "output": OUTPUT_PATH.name}, ensure_ascii=False))
