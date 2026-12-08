"""Tests for overlap and explicit uncertainty in paired role reviews."""

import csv
import hashlib
import json

import pytest

from experiments.algorithm_selection.compare_blind_roles import compare


def _inputs(tmp_path):
    text = "abc def ghi"
    ids = [f"blind{i:02}" for i in range(20)]
    packet = tmp_path / "packet.json"
    packet.write_text(json.dumps({"sources": [{"blind_id": rid, "text": text} for rid in ids]}),
                      encoding="utf-8")
    first = tmp_path / "first.json"
    unknown = {"status": "unknown", "spans": []}
    left = [{"blind_id": rid, "signal": unknown, "carrier": unknown, "noise": unknown,
             "unknown": {"spans": []}} for rid in ids]
    left[0] = {
        "blind_id": ids[0],
        "signal": {"status": "present", "spans": [{"start": 0, "end": 7, "text": "abc def"}]},
        "carrier": unknown,
        "noise": {"status": "present", "spans": [{"start": 0, "end": 3, "text": "abc"}]},
        "unknown": {"spans": [{"start": 4, "end": 7, "text": "def"}]},
    }
    first.write_text(json.dumps({"review_type": "ai", "reviewer": "reviewer-a",
                                 "blind_to_source_labels_and_predictions": True,
                                 "source_packet_sha256": hashlib.sha256(packet.read_bytes()).hexdigest(),
                                 "sources": left}),
                     encoding="utf-8")
    second = tmp_path / "second.csv"
    fields = ["blind_id", "text", "signal_status", "signal_spans_json", "carrier_status",
              "carrier_spans_json", "noise_status", "noise_spans_json", "unknown_spans_json"]
    rows = [{"blind_id": rid, "text": text, "signal_status": "unknown", "signal_spans_json": "",
             "carrier_status": "unknown", "carrier_spans_json": "", "noise_status": "unknown",
             "noise_spans_json": "", "unknown_spans_json": ""} for rid in ids]
    rows[0].update(signal_status="present", signal_spans_json=json.dumps(
        [{"start": 4, "end": 11, "text": "def ghi"}]), noise_status="absent")
    with second.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    metadata = tmp_path / "metadata.json"
    _freeze(second, metadata)
    return packet, first, second, metadata, fields, rows


def _freeze(second, metadata):
    metadata.write_text(json.dumps({
        "review_type": "ai", "reviewer": "reviewer-b",
        "blind_to_source_labels_and_predictions": True, "independent_of_first_review": True,
        "review_sha256": hashlib.sha256(second.read_bytes()).hexdigest(),
    }), encoding="utf-8")


def test_comparison_excludes_unknown_and_reports_disagreement(tmp_path) -> None:
    packet, first, second, metadata, _, _ = _inputs(tmp_path)
    roles = compare(packet, first, second, metadata)["roles"]
    assert roles["signal"]["known_status_agreement"] == 1
    assert roles["signal"]["known_status_denominator"] == 1
    assert roles["signal"]["positive_span_micro_jaccard"] == 0
    assert roles["signal"]["positive_span_union_characters"] == 8
    assert roles["noise"]["status_pairs"]["present|absent"] == 1
    assert roles["noise"]["known_status_agreement"] == 0
    assert roles["carrier"]["known_status_agreement"] is None


def test_comparison_rejects_incomplete_or_unanchored_reviews(tmp_path) -> None:
    packet, first, second, metadata, fields, rows = _inputs(tmp_path)
    rows[1]["signal_status"] = ""
    with second.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    _freeze(second, metadata)
    with pytest.raises(ValueError, match="explicitly"):
        compare(packet, first, second, metadata)
    rows[1]["signal_status"] = "unknown"
    rows[0]["signal_spans_json"] = json.dumps([{"start": 4, "end": 11, "text": "wrong"}])
    with second.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    _freeze(second, metadata)
    with pytest.raises(ValueError, match="does not match"):
        compare(packet, first, second, metadata)


def test_comparison_rejects_changed_review_after_freezing(tmp_path) -> None:
    packet, first, second, metadata, _, _ = _inputs(tmp_path)
    second.write_text(second.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="frozen"):
        compare(packet, first, second, metadata)
