"""Compare two blind AI role reviews without treating unmarked text as negative."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
from collections import Counter
from pathlib import Path

ROLES = ("signal", "carrier", "noise")
STATUSES = ("present", "absent", "unknown", "unreviewed")


def _checked_spans(text: str, spans: list[dict]) -> set[int]:
    """Return anchored character positions, rejecting invalid or ambiguous spans."""
    positions: set[int] = set()
    for span in spans:
        start, end, quote = span["start"], span["end"], span["text"]
        if (type(start) is not int or type(end) is not int or not isinstance(quote, str)
                or not 0 <= start < end <= len(text) or text[start:end] != quote):
            raise ValueError("A review span does not match the blind source")
        positions.update(range(start, end))
    return positions


def _assessment(text: str, status: str, spans: list[dict]) -> tuple[str, set[int]]:
    if status not in STATUSES:
        raise ValueError("Each role must be explicitly present, absent, unknown or unreviewed")
    positions = _checked_spans(text, spans)
    if (status == "present") != bool(positions):
        raise ValueError("Present requires anchored spans; absent and unknown cannot have spans")
    return status, positions


def compare(packet: Path, first: Path, second: Path, second_metadata: Path) -> dict:
    """Compare frozen JSON review to the completed blind-review CSV for the same 20."""
    raw = packet.read_bytes()
    packet_rows = json.loads(raw)["sources"]
    texts = {row["blind_id"]: row["text"] for row in packet_rows}
    if len(packet_rows) != 20 or len(texts) != 20:
        raise ValueError("Expected 20 distinct blind sources")
    review = json.loads(first.read_text(encoding="utf-8"))
    if (review.get("review_type") != "ai"
            or review.get("source_packet_sha256") != hashlib.sha256(raw).hexdigest()
            or review.get("blind_to_source_labels_and_predictions") is not True
            or not review.get("reviewer")):
        raise ValueError("First AI review must be frozen against this blind packet")
    left = {row["blind_id"]: row for row in review["sources"]}
    if len(review["sources"]) != 20 or len(left) != 20 or set(left) != set(texts):
        raise ValueError("First review must cover exactly the pilot sources")
    second_raw = second.read_bytes()
    metadata = json.loads(second_metadata.read_text(encoding="utf-8-sig"))
    if (metadata.get("review_type") != "ai" or not metadata.get("reviewer")
            or metadata["reviewer"] == review["reviewer"]
            or metadata.get("blind_to_source_labels_and_predictions") is not True
            or metadata.get("independent_of_first_review") is not True
            or metadata.get("review_sha256") != hashlib.sha256(second_raw).hexdigest()):
        raise ValueError("A distinct frozen and independently declared blind AI review is required")
    reader = csv.DictReader(io.StringIO(second_raw.decode("utf-8-sig"), newline=""))
    required = {"blind_id", "text", "unknown_spans_json"} | {
        f"{role}_{suffix}" for role in ROLES for suffix in ("status", "spans_json")
    }
    if not reader.fieldnames or not required.issubset(reader.fieldnames):
        raise ValueError("Second review is missing required blind annotation columns")
    rows = [row for row in reader if row["blind_id"] in texts]
    right = {row["blind_id"]: row for row in rows}
    if len(rows) != 20 or len(right) != 20 or set(right) != set(texts):
        raise ValueError("Second review must contain each pilot source exactly once")

    counts = {role: Counter() for role in ROLES}
    intersections = Counter()
    unions = Counter()
    first_lengths = Counter()
    second_lengths = Counter()
    valid_overlap = Counter()
    for rid, text in texts.items():
        if right[rid]["text"] != text:
            raise ValueError("Second review text differs from the frozen source")
        first_unknown = _checked_spans(text, left[rid]["unknown"]["spans"])
        second_unknown = _checked_spans(text, json.loads(right[rid]["unknown_spans_json"] or "[]"))
        uncertain = first_unknown | second_unknown
        for role in ROLES:
            a = left[rid][role]
            b = right[rid]
            a_status, a_positions = _assessment(text, a["status"], a["spans"])
            b_status, b_positions = _assessment(
                text, b[f"{role}_status"].strip(), json.loads(b[f"{role}_spans_json"] or "[]")
            )
            counts[role][f"{a_status}|{b_status}"] += 1
            if a_status == b_status == "present":
                a_positions -= uncertain
                b_positions -= uncertain
                union = a_positions | b_positions
                if union:
                    intersections[role] += len(a_positions & b_positions)
                    unions[role] += len(union)
                    first_lengths[role] += len(a_positions)
                    second_lengths[role] += len(b_positions)
                    valid_overlap[role] += 1
    result = {}
    for role in ROLES:
        cells = counts[role]
        comparable = sum(cells[f"{a}|{b}"] for a in ("present", "absent") for b in ("present", "absent"))
        same = cells["present|present"] + cells["absent|absent"]
        result[role] = {
            "status_pairs": {f"{a}|{b}": cells[f"{a}|{b}"] for a in STATUSES for b in STATUSES},
            "known_status_agreement": same / comparable if comparable else None,
            "known_status_denominator": comparable,
            "positive_span_intersection_characters": intersections[role],
            "positive_span_union_characters": unions[role],
            "first_positive_characters": first_lengths[role],
            "second_positive_characters": second_lengths[role],
            "intersection_fraction_first": intersections[role] / first_lengths[role] if first_lengths[role] else None,
            "intersection_fraction_second": intersections[role] / second_lengths[role] if second_lengths[role] else None,
            "positive_span_micro_jaccard": intersections[role] / unions[role] if unions[role] else None,
            "positive_span_sources": valid_overlap[role],
        }
    return {
        "scope": "20 matched Train sources",
        "review_type": "two AI reviews; independence is declared, not verified by this program",
        "status": "completed",
        "roles": result,
        "limitations": [
            "Unknown statuses are excluded from known-status agreement but reported in status pairs.",
            "Overlap uses positive spans only on sources marked present by both reviewers.",
            "Explicit unknown spans are excluded; unmarked text is not treated as a negative example.",
            "Agreement is not a human reference or proof of correct narrative interpretation.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packet", type=Path, required=True)
    parser.add_argument("--first", type=Path, required=True)
    parser.add_argument("--second", type=Path, required=True)
    parser.add_argument("--second-metadata", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    private = (Path(__file__).resolve().parents[2] / "local").resolve()
    if not args.out.resolve().is_relative_to(private):
        raise ValueError("Comparison output must be under the ignored local directory")
    result = compare(args.packet, args.first, args.second, args.second_metadata)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
        handle.write("\n")
    print("Aggregate comparison saved locally.")


if __name__ == "__main__":
    main()
