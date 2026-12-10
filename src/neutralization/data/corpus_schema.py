"""Validation and conversion for prospective, locally held annotated corpora.

This module is intentionally separate from frozen-corpus loaders. It accepts
only local annotation workbooks plus a private cross-pass/provenance crosswalk;
it never reads a frozen split registry or Test material.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Mapping

from openpyxl import load_workbook

SCHEMA_VERSION = "prospective-annotations-v1"
FACETS = (
    "facts", "stance", "entities", "attribution", "values", "responsibility",
    "causality", "numbers", "negation", "modality", "intensity", "irony",
)
STATUSES = {"present", "absent", "unknown", "unreviewed"}
SPLITS = {"train", "development", "evaluation"}
NARRATIVE_STATUSES = {
    "clear", "mixed/ambiguous", "neutral/no clear narrative", "insufficient text",
}
NARRATIVE_LABELS = {"left-wing", "right-wing"}
ROLE_STATUSES = STATUSES
NOISE_STATUSES = {"candidate", "absent", "unknown", "unreviewed"}


class CorpusValidationError(ValueError):
    """Invalid workbook annotations or private join; messages omit row content."""


@dataclass(frozen=True)
class UCodebook:
    """Coarse, outcome-independent context dimensions used for support strata.

    Each value is a categorical code, never free text. ``unknown`` is an
    explicit value; ``new`` is reserved for a codebook extension made using
    training-author data before evaluating held-out authors.
    """

    version: str = "context-u-v1"
    fields: tuple[tuple[str, tuple[str, ...]], ...] = (
        ("domain", ("governance", "security_foreign_relations", "economy", "law_rights",
                    "health_services", "environment_science", "society_culture",
                    "media_information", "other", "unknown", "new")),
        ("event_type", ("decision", "action", "condition", "outcome", "allegation",
                         "proposal", "evaluation", "interaction", "other", "unknown", "new")),
        ("relation", ("causal", "responsibility", "attribution", "contrast", "support",
                       "opposition", "temporal", "descriptive", "other", "unknown", "new")),
        ("participant_pattern", ("actor_to_group", "institution_to_public", "policy_to_outcome",
                                  "event_to_cause", "speaker_to_claim", "group_to_group",
                                  "other", "unknown", "new")),
        ("target_type", ("person", "group", "institution", "policy", "event", "resource",
                         "place", "claim", "other", "unknown", "new")),
        ("scope", ("interpersonal", "local", "national", "international", "institutional",
                    "mixed", "unknown", "new")),
    )

    def validate(self, signature: Mapping[str, Any]) -> dict[str, str]:
        expected = {name for name, _ in self.fields}
        if set(signature) != expected:
            raise CorpusValidationError("U signature has missing or unexpected fields")
        normalized: dict[str, str] = {}
        for name, allowed in self.fields:
            value = signature[name]
            if not isinstance(value, str) or value not in allowed:
                raise CorpusValidationError("U signature contains an unsupported code")
            normalized[name] = value
        return normalized

    def signature_id(self, signature: Mapping[str, Any]) -> str:
        values = self.validate(signature)
        payload = json.dumps([self.version, values], sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:20]


U_CODEBOOK = UCodebook()


def _nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def validate_span(text: str, quote: str, start: Any, end: Any) -> tuple[int, int]:
    if not isinstance(start, int) or isinstance(start, bool) or not isinstance(end, int) or isinstance(end, bool):
        raise CorpusValidationError("Evidence offsets must be integers")
    if not _nonempty(quote) or not (0 <= start < end <= len(text)) or text[start:end] != quote:
        raise CorpusValidationError("Evidence quote and offsets do not match source text")
    return start, end


def validate_status_span(status: str, quote: Any, start: Any, end: Any, text: str) -> tuple[int, int] | None:
    if status not in STATUSES:
        raise CorpusValidationError("Unsupported annotation status")
    has_any_span_value = quote not in (None, "") or start not in (None, "") or end not in (None, "")
    if status == "present":
        if not has_any_span_value:
            raise CorpusValidationError("Present annotation requires an anchored quote")
        return validate_span(text, quote, start, end)
    if has_any_span_value:
        raise CorpusValidationError("Non-present annotation must not contain a quote or offsets")
    return None


def _sheet_rows(path: Path, sheet_name: str, header_row: int, first_data_row: int) -> list[dict[str, Any]]:
    try:
        workbook = load_workbook(path, read_only=True, data_only=True)
    except Exception as exc:  # openpyxl has multiple format-specific exceptions.
        raise CorpusValidationError("Annotation workbook could not be read") from exc
    try:
        if sheet_name not in workbook.sheetnames:
            raise CorpusValidationError("Required annotation sheet is missing")
        sheet = workbook[sheet_name]
        headers = [sheet.cell(header_row, col).value for col in range(1, sheet.max_column + 1)]
        indexes = {str(value).strip(): idx for idx, value in enumerate(headers) if value not in (None, "")}
        rows: list[dict[str, Any]] = []
        for values in sheet.iter_rows(min_row=first_data_row, values_only=True):
            if not any(value not in (None, "") for value in values):
                continue
            rows.append({key: values[idx] if idx < len(values) else None for key, idx in indexes.items()})
        return rows
    finally:
        workbook.close()


def _topic_codes(path: Path) -> set[str]:
    try:
        workbook = load_workbook(path, read_only=True, data_only=True)
    except Exception as exc:
        raise CorpusValidationError("Topic workbook could not be read") from exc
    try:
        if "Lists" not in workbook.sheetnames:
            raise CorpusValidationError("Topic workbook is missing its controlled topic list")
        sheet = workbook["Lists"]
        return {str(value).strip() for (value,) in sheet.iter_rows(min_row=1, max_col=1, values_only=True)
                if isinstance(value, str) and value.strip()}
    finally:
        workbook.close()


def _required(row: Mapping[str, Any], name: str) -> Any:
    value = row.get(name)
    if value in (None, ""):
        raise CorpusValidationError("Required annotation field is missing")
    return value


def _index_pass(rows: Iterable[Mapping[str, Any]], blind_field: str, text_field: str) -> dict[str, tuple[str, Mapping[str, Any]]]:
    indexed: dict[str, tuple[str, Mapping[str, Any]]] = {}
    for row in rows:
        blind_id, text = _required(row, blind_field), _required(row, text_field)
        if not _nonempty(blind_id) or not _nonempty(text) or blind_id in indexed:
            raise CorpusValidationError("Duplicate or invalid blinded annotation ID")
        indexed[str(blind_id)] = (str(text), row)
    return indexed


def _private_join(crosswalk: Mapping[str, Any], pass_name: str, blind_id: str) -> Mapping[str, Any]:
    try:
        row = crosswalk[pass_name][blind_id]
        required = ("source_id", "author_id", "article_id", "split")
        if any(not _nonempty(row.get(key)) for key in required):
            raise ValueError
        split = str(row["split"]).casefold()
        if split not in SPLITS:
            raise ValueError
        return {**row, "split": split}
    except (KeyError, TypeError, ValueError) as exc:
        raise CorpusValidationError("Private crosswalk is incomplete or contains a forbidden split") from exc


def _validate_split_integrity(records: list[dict[str, Any]]) -> None:
    author_split: dict[str, str] = {}
    article_split: dict[str, str] = {}
    source_ids: set[str] = set()
    for record in records:
        source, author, article, split = (record[k] for k in ("source_id", "author_id", "article_id", "split"))
        if source in source_ids:
            raise CorpusValidationError("A source is duplicated after joining annotation passes")
        source_ids.add(source)
        if author in author_split and author_split[author] != split:
            raise CorpusValidationError("An author appears in more than one split")
        if article in article_split and article_split[article] != split:
            raise CorpusValidationError("An article appears in more than one split")
        author_split[author] = split
        article_split[article] = split


def convert_workbooks(
    *, topic_path: Path, narrative_path: Path, evidence_path: Path,
    crosswalk: Mapping[str, Any], codebook: UCodebook = U_CODEBOOK,
) -> dict[str, Any]:
    """Join three blinded passes using a local crosswalk and return research rows."""
    topic_codes = _topic_codes(topic_path)
    topics = _index_pass(_sheet_rows(topic_path, "Review", 5, 6), "Blind record ID", "Original text")
    narratives = _index_pass(_sheet_rows(narrative_path, "Review", 5, 6), "Blind record ID", "Original text")
    evidence_rows = _sheet_rows(evidence_path, "Evidence", 5, 6)
    topic_by_source: dict[str, tuple[Mapping[str, Any], str, str, str]] = {}
    narrative_by_source: dict[str, tuple[Mapping[str, Any], str]] = {}
    text_by_source: dict[str, str] = {}
    provenance_by_source: dict[str, tuple[str, str, str]] = {}

    for blind_id, (text, row) in topics.items():
        join = _private_join(crosswalk, "topic", blind_id)
        source = join["source_id"]
        if source in topic_by_source:
            raise CorpusValidationError("More than one Topic record maps to a source")
        topic_by_source[source] = (row, join["split"], str(join["author_id"]), str(join["article_id"]))
        provenance_by_source[source] = (str(join["author_id"]), str(join["article_id"]), join["split"])
        text_by_source[source] = text
    for blind_id, (text, row) in narratives.items():
        join = _private_join(crosswalk, "narrative", blind_id)
        source = join["source_id"]
        if source in provenance_by_source and provenance_by_source[source] != (
            str(join["author_id"]), str(join["article_id"]), join["split"]
        ):
            raise CorpusValidationError("Private source, author, article or split mapping differs across passes")
        provenance_by_source[source] = (str(join["author_id"]), str(join["article_id"]), join["split"])
        if source in text_by_source and text_by_source[source] != text:
            raise CorpusValidationError("Original text differs across blind passes")
        text_by_source[source] = text
        if source in narrative_by_source:
            raise CorpusValidationError("More than one Narrative record maps to a source")
        narrative_by_source[source] = (row, join["split"])

    sources = set(topic_by_source) | set(narrative_by_source)
    if set(topic_by_source) != set(narrative_by_source):
        raise CorpusValidationError("Topic and Narrative source sets do not match")
    assembled: dict[str, dict[str, Any]] = {}
    for source in sources:
        topic_row, topic_split, topic_author, topic_article = topic_by_source[source]
        narrative_row, narrative_split = narrative_by_source[source]
        if topic_split != narrative_split:
            raise CorpusValidationError("Split assignment differs across annotation passes")
        topic = _required(topic_row, "Primary topic")
        if not _nonempty(topic) or topic not in topic_codes:
            raise CorpusValidationError("Primary topic is missing or outside the controlled taxonomy")
        secondary_topics = [topic_row.get("Secondary topic 1"), topic_row.get("Secondary topic 2")]
        if any(value not in (None, "") and value not in topic_codes for value in secondary_topics):
            raise CorpusValidationError("Secondary topic is outside the controlled taxonomy")
        framing = str(_required(narrative_row, "Framing status")).casefold()
        if framing not in NARRATIVE_STATUSES:
            raise CorpusValidationError("Narrative status is unsupported")
        primary = narrative_row.get("Primary narrative")
        secondary = narrative_row.get("Secondary narrative")
        if primary not in (None, "") and str(primary).casefold() not in NARRATIVE_LABELS:
            raise CorpusValidationError("Narrative label is unsupported")
        if secondary not in (None, "") and str(secondary).casefold() not in NARRATIVE_LABELS:
            raise CorpusValidationError("Secondary narrative label is unsupported")
        if primary not in (None, ""):
            primary = str(primary).casefold()
        if secondary not in (None, ""):
            secondary = str(secondary).casefold()
        if framing == "clear" and primary in (None, ""):
            raise CorpusValidationError("Clear narrative requires a primary label")
        if framing != "clear" and primary not in (None, ""):
            raise CorpusValidationError("Non-clear narrative status must not be forced to a primary label")
        assembled[source] = {
            "source_id": source, "author_id": topic_author,
            "article_id": topic_article,
            "split": topic_split, "text": text_by_source[source],
            "topic": {"primary": str(topic), "secondary": [
                value for value in secondary_topics if value not in (None, "")
            ]},
            "narrative": {"status": framing, "primary": primary, "secondary": secondary,
                          "stance_attribution": narrative_row.get("Whose stance is expressed?")},
            "evidence_units": [], "facets": {}, "signal": [], "carrier": [],
            "textual_noise_candidate": [],
            "u_signatures": [],
        }

    # Every source must have exactly one assessment for each of the 12 facets;
    # multiple span rows are allowed only if their status agrees.
    facet_rows: dict[tuple[str, str], list[Mapping[str, Any]]] = defaultdict(list)
    role_rows: dict[tuple[str, str], list[Mapping[str, Any]]] = defaultdict(list)
    evidence_units: dict[str, set[str]] = defaultdict(set)
    units_with_u: dict[str, set[str]] = defaultdict(set)
    unit_u_ids: dict[tuple[str, str], set[str]] = defaultdict(set)
    for row in evidence_rows:
        blind_id = _required(row, "Evidence blind ID")
        join = _private_join(crosswalk, "evidence", str(blind_id))
        source = join["source_id"]
        if source not in assembled or join["split"] != assembled[source]["split"]:
            raise CorpusValidationError("Evidence pass source or split does not match other passes")
        if provenance_by_source[source] != (
            str(join["author_id"]), str(join["article_id"]), join["split"]
        ):
            raise CorpusValidationError("Private source, author, article or split mapping differs across passes")
        if str(_required(row, "Original text")) != text_by_source[source]:
            raise CorpusValidationError("Evidence text differs from other annotation passes")
        facet = _required(row, "Facet")
        status = _required(row, "Facet status")
        if facet not in FACETS or status not in STATUSES:
            raise CorpusValidationError("Unsupported facet or evidence status")
        validate_status_span(status, row.get("Evidence quote"), row.get("Start offset (0-based)"),
                             row.get("End offset (exclusive)"), text_by_source[source])
        facet_rows[(source, str(facet))].append(row)
        unit_id = _required(row, "Evidence unit ID")
        evidence_units[source].add(str(unit_id))
        role_rows[(source, str(unit_id))].append(row)
        u_value = row.get("Evidence context code (U)")
        if u_value not in (None, ""):
            # Workbook uses a compact JSON object for the categorical signature.
            try:
                signature = codebook.validate(json.loads(str(u_value)))
            except (json.JSONDecodeError, TypeError) as exc:
                raise CorpusValidationError("U signature must be JSON matching the codebook") from exc
            if join["split"] != "train" and "new" in signature.values():
                raise CorpusValidationError("A held-out split cannot define or extend the U codebook")
            signature_id = codebook.signature_id(signature)
            item = {"id": signature_id, **signature}
            if item not in assembled[source]["u_signatures"]:
                assembled[source]["u_signatures"].append(item)
            units_with_u[source].add(str(unit_id))
            unit_u_ids[(source, str(unit_id))].add(signature_id)

    for source, record in assembled.items():
        if evidence_units[source] != units_with_u[source]:
            raise CorpusValidationError("Every evidence unit requires an explicit U signature or unknown codes")
        if any(len(unit_u_ids[(source, unit_id)]) != 1 for unit_id in evidence_units[source]):
            raise CorpusValidationError("An evidence unit cannot map to multiple U signatures")
        for facet in FACETS:
            rows = facet_rows.get((source, facet), [])
            if not rows:
                raise CorpusValidationError("Every source requires an explicit status for all 12 facets")
            statuses = {str(row["Facet status"]) for row in rows}
            if len(statuses) != 1:
                raise CorpusValidationError("Repeated facet assessments disagree")
            status = statuses.pop()
            spans = []
            for row in rows:
                span = validate_status_span(status, row.get("Evidence quote"), row.get("Start offset (0-based)"),
                                            row.get("End offset (exclusive)"), record["text"])
                if span:
                    spans.append({"start": span[0], "end": span[1], "text": row["Evidence quote"]})
            record["facets"][facet] = {"status": status, "spans": spans}
        # Role judgments are attached to annotated evidence spans and may vary
        # across spans within one evidence unit. Preserve span-level states.
        for unit_id in sorted(evidence_units[source]):
            rows = role_rows[(source, unit_id)]
            for role, column in (("signal", "Signal status"), ("carrier", "Carrier status"),
                                 ("textual_noise_candidate", "Textual-noise candidate")):
                allowed = NOISE_STATUSES if role == "textual_noise_candidate" else ROLE_STATUSES
                assessments = []
                for row in rows:
                    status = str(row.get(column) or "unreviewed")
                    if status not in allowed:
                        raise CorpusValidationError("Signal, Carrier or Noise assessment is invalid")
                    span = None
                    quote = row.get("Evidence quote")
                    if status in {"present", "candidate"}:
                        span = validate_span(record["text"], quote,
                                             row.get("Start offset (0-based)"),
                                             row.get("End offset (exclusive)"))
                    elif quote not in (None, "") and row.get("Facet status") != "present":
                        raise CorpusValidationError("Non-present role quote lacks an anchored evidence span")
                    assessments.append({"status": status, "span": (
                        {"start": span[0], "end": span[1], "text": quote} if span else None
                    )})
                observed = {item["status"] for item in assessments}
                if "present" in observed or "candidate" in observed:
                    overall = "present" if "present" in observed else "candidate"
                elif "unknown" in observed:
                    overall = "unknown"
                elif observed == {"absent"}:
                    overall = "absent"
                else:
                    overall = "unreviewed"
                record[role].append({"evidence_unit_id": unit_id, "status": overall,
                                     "assessments": assessments,
                                     "spans": [item["span"] for item in assessments if item["span"]]})
        record["evidence_units"] = sorted(evidence_units[source])

    records = list(assembled.values())
    # Verify all three passes cover the same source set, including evidence.
    evidence_sources = {_private_join(crosswalk, "evidence", str(_required(row, "Evidence blind ID")))["source_id"]
                       for row in evidence_rows}
    if evidence_sources != sources:
        raise CorpusValidationError("Evidence source set does not match Topic and Narrative")
    _validate_split_integrity(records)
    records.sort(key=lambda row: str(row["source_id"]))
    for record in records:
        record["u_signatures"].sort(key=lambda row: row["id"])
    return {"schema_version": SCHEMA_VERSION, "u_codebook_version": codebook.version, "records": records}


def audit_ut_coverage(
    records: Iterable[Mapping[str, Any]], *, min_authors_by_split: Mapping[str, int] | None = None,
    min_articles_per_author: int = 2, min_distinct_evidence_profiles: int = 2,
) -> dict[str, Any]:
    """Report sparse (U,T) support and evidence-profile diversity, by split."""
    author_targets = {"train": 5, "development": 2, "evaluation": 2}
    if min_authors_by_split:
        author_targets.update({str(k).casefold(): int(v) for k, v in min_authors_by_split.items()})
    grouped: dict[tuple[str, str, str], list[Mapping[str, Any]]] = defaultdict(list)
    signature_source_counts: dict[tuple[str, str], set[str]] = defaultdict(set)
    source_counts: dict[str, set[str]] = defaultdict(set)
    sources_without_u: dict[str, set[str]] = defaultdict(set)
    for record in records:
        split_name = str(record["split"])
        source_id = str(record["source_id"])
        source_counts[split_name].add(source_id)
        if not record.get("u_signatures"):
            sources_without_u[split_name].add(source_id)
        for signature in record.get("u_signatures", []):
            u_id = signature["id"]
            signature_source_counts[(str(record["split"]), u_id)].add(str(record["source_id"]))
            topic = str(record.get("topic", {}).get("primary", "unknown"))
            grouped[(str(record["split"]), u_id, topic)].append(record)
    cells = []
    for (split, u_id, topic), rows in sorted(grouped.items()):
        by_author: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
        for row in rows:
            by_author[str(row["author_id"])].append(row)
        article_counts = {author: len({str(item["article_id"]) for item in items})
                          for author, items in by_author.items()}
        profile_by_author: dict[str, set[str]] = defaultdict(set)
        for item in rows:
            profile = {
                "facets": {name: value["status"] for name, value in item.get("facets", {}).items()},
                "signal": sorted(value["status"] for value in item.get("signal", [])),
                "carrier": sorted(value["status"] for value in item.get("carrier", [])),
                "noise_candidate": sorted(value["status"] for value in item.get("textual_noise_candidate", [])),
            }
            profile_by_author[str(item["author_id"])].add(
                json.dumps(profile, sort_keys=True, ensure_ascii=False)
            )
        profiles = {profile for author_profiles in profile_by_author.values() for profile in author_profiles}
        authors_with_multiple_profiles = sum(len(values) > 1 for values in profile_by_author.values())
        cells.append({
            "split": split, "u_id": u_id, "topic": topic,
            "n_sources": len({str(item["source_id"]) for item in rows}),
            "n_authors": len(by_author), "n_articles_per_author": article_counts,
            "n_distinct_evidence_profiles": len(profiles),
            "n_authors_with_multiple_evidence_profiles": authors_with_multiple_profiles,
            "sparse_author_coverage": len(by_author) < author_targets.get(split, 1),
            "sparse_article_repetition": any(n < min_articles_per_author for n in article_counts.values()),
            "low_between_author_evidence_variation": (
                len(profiles) < min_distinct_evidence_profiles or authors_with_multiple_profiles < 2
            ),
        })
    return {
        "schema_version": SCHEMA_VERSION,
        "thresholds": {"min_authors_by_split": author_targets,
                       "min_articles_per_author": min_articles_per_author,
                       "min_distinct_evidence_profiles": min_distinct_evidence_profiles},
        "n_ut_cells": len(cells), "cells": cells,
        "sources_without_u": {
            split: {
                "n_sources": len(source_counts[split]),
                "n_without_u": len(sources_without_u[split]),
                "fraction_without_u": len(sources_without_u[split]) / max(1, len(source_counts[split])),
            } for split in sorted(source_counts)
        },
        "u_cardinality": {
            split: {
                "n_signatures": sum(1 for split_key, _ in signature_source_counts if split_key == split),
                "n_singleton_signatures": sum(1 for (split_key, _), ids in signature_source_counts.items()
                                               if split_key == split and len(ids) == 1),
                "fraction_singleton_signatures": (
                    sum(1 for (split_key, _), ids in signature_source_counts.items()
                        if split_key == split and len(ids) == 1)
                    / max(1, sum(1 for split_key, _ in signature_source_counts if split_key == split))
                ),
                "fraction_sources_in_singleton_signatures": (
                    sum(len(ids) for (split_key, _), ids in signature_source_counts.items()
                        if split_key == split and len(ids) == 1)
                    / max(1, sum(len(ids) for (split_key, _), ids in signature_source_counts.items()
                                 if split_key == split))
                ),
                "n_singleton_ut_cells": sum(
                    1 for cell in cells if cell["split"] == split and cell["n_sources"] == 1
                ),
                "fraction_ut_cells_with_single_source": (
                    sum(1 for cell in cells if cell["split"] == split and cell["n_sources"] == 1)
                    / max(1, sum(1 for cell in cells if cell["split"] == split))
                ),
            } for split in sorted({key[0] for key in signature_source_counts})
        },
        "limitations": [
            "Coverage thresholds are design diagnostics, not power guarantees.",
            "Evidence-profile diversity is a coarse operational proxy, not a semantic-distance measure.",
            "Cells absent from the data cannot be enumerated without an externally declared target grid.",
        ],
    }


def _write_local_json(path: Path, value: Any) -> None:
    resolved = path.resolve()
    if "local" not in {part.casefold() for part in resolved.parts}:
        raise CorpusValidationError("Private converter output must be written under a local directory")
    resolved.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    resolved.write_text(serialized, encoding="utf-8")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description="Convert blinded prospective-corpus workbooks locally")
    parser.add_argument("--topic", required=True, type=Path)
    parser.add_argument("--narrative", required=True, type=Path)
    parser.add_argument("--evidence", required=True, type=Path)
    parser.add_argument("--crosswalk", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--coverage-out", type=Path)
    args = parser.parse_args()
    try:
        crosswalk = json.loads(args.crosswalk.read_text(encoding="utf-8"))
        payload = convert_workbooks(topic_path=args.topic, narrative_path=args.narrative,
                                    evidence_path=args.evidence, crosswalk=crosswalk)
        canonical = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        payload["manifest"] = {
            "schema_version": SCHEMA_VERSION,
            "record_count": len(payload["records"]),
            "u_codebook_version": payload["u_codebook_version"],
            "converter_sha256": _sha256(Path(__file__)),
            "source_fingerprint_sha256": hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
            "input_sha256": {
                "topic_workbook": _sha256(args.topic),
                "narrative_workbook": _sha256(args.narrative),
                "evidence_workbook": _sha256(args.evidence),
                "private_crosswalk": _sha256(args.crosswalk),
            },
            "split_counts": {
                split: sum(row["split"] == split for row in payload["records"])
                for split in sorted({row["split"] for row in payload["records"]})
            },
        }
        _write_local_json(args.out, payload)
        if args.coverage_out:
            _write_local_json(args.coverage_out, audit_ut_coverage(payload["records"]))
    except (OSError, json.JSONDecodeError, CorpusValidationError):
        parser.exit(2, "Conversion failed validation; inspect local inputs without sharing row-level data.\n")
    return 0


if __name__ == "__main__":  # pragma: no cover - CLI integration uses synthetic workbooks.
    raise SystemExit(main())
