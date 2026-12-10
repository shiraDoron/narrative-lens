"""Synthetic-only privacy and behavior checks for the candidate gate."""

from __future__ import annotations

import hashlib
import json

import pytest

from neutralization.candidate_screening import (
    REQUIRED_RIGHTS_USES,
    FingerprintRecord,
    _load_registry,
    _hmac_hex,
    _normalize_identity,
    _normalize_url,
    _text_fingerprints,
    screen_candidates,
)


KEY = b"synthetic-test-key-that-is-at-least-32-bytes"
REGISTRY_TEXT = (
    "A synthetic report describes a fictional committee, its invented proposal, "
    "the public response, and a sequence of events in a made-up town. "
    "Officials discuss costs, timing, responsibility, and expected outcomes. "
    "Residents offer several fictional responses to the proposed changes."
)
CANDIDATE_TEXT = (
    "A different fictional article describes a made-up council, an invented "
    "proposal, public responses, and events in another imaginary town. "
    "Officials discuss budgets, timing, responsibility, and possible outcomes. "
    "Residents offer several fictional views on the proposed changes."
)


def _row(split: str, source: str, author: str, url: str, text: str) -> FingerprintRecord:
    exact, shingles, _ = _text_fingerprints(text, KEY)
    return FingerprintRecord(
        split=split,
        source_hmac=_hmac_hex(KEY, "source-v1", _normalize_identity(source)),
        author_hmac=_hmac_hex(KEY, "author-v1", _normalize_identity(author)),
        article_hmac=_hmac_hex(KEY, "article-v1", _normalize_url(url)),
        exact_text_hmac=exact,
        shingle_hmacs=shingles,
    )


def _metadata(candidate_id: str, *, source="new-source", author="new-author", url="https://example.test/new", cleared=True):
    return {
        "candidate_id": candidate_id,
        "source_key": source,
        "author_key": author,
        "article_url": url,
        "rights_status": "cleared" if cleared else "pending",
        "rights_evidence_ref": "synthetic-rights-note" if cleared else "",
        "authorized_uses": sorted(REQUIRED_RIGHTS_USES) if cleared else [],
    }


@pytest.fixture
def registry():
    return [
        _row("Train", "frozen-train-source", "train-author", "https://example.test/train", REGISTRY_TEXT),
        _row("Development", "frozen-dev-source", "dev-author", "https://example.test/dev", REGISTRY_TEXT.replace("committee", "board")),
        _row("Test", "frozen-test-source", "test-author", "https://example.test/test", REGISTRY_TEXT.replace("committee", "assembly")),
    ]


def test_clean_synthetic_candidate_is_released_without_reasons(registry):
    cid = "a" * 32
    summary = screen_candidates(
        metadata_rows=[_metadata(cid)],
        text_loader=lambda _: CANDIDATE_TEXT,
        registry_records=registry,
        key=KEY,
    )
    record = summary.public_record()
    assert record["eligible_candidate_ids"] == [cid]
    assert record["eligible_count"] == 1
    assert set(record) == {
        "gate_version", "candidate_count", "eligible_count",
        "not_released_count", "eligible_candidate_ids",
    }
    serialized = json.dumps(record).casefold()
    assert "test-author" not in serialized
    assert "test" not in serialized
    assert "reason" not in serialized


def test_rights_and_author_or_article_overlap_block_before_text_read(registry):
    rows = [
        _metadata("b" * 32, cleared=False),
        _metadata("c" * 32, author="train-author"),
        _metadata("d" * 32, url="https://example.test/dev?tracking=1#share"),
    ]
    loads = []
    summary = screen_candidates(
        metadata_rows=rows,
        text_loader=lambda cid: loads.append(cid) or CANDIDATE_TEXT,
        registry_records=registry,
        key=KEY,
    )
    assert not summary.eligible_candidate_ids
    assert loads == []
    assert summary.public_record()["not_released_count"] == 3


def test_exact_and_near_duplicate_are_not_released(registry):
    rows = [
        _metadata("e" * 32, source="new-exact", url="https://example.test/exact"),
        _metadata("f" * 32, source="new-near", url="https://example.test/near"),
    ]
    altered = "Initially, " + REGISTRY_TEXT
    summary = screen_candidates(
        metadata_rows=rows,
        text_loader=lambda cid: REGISTRY_TEXT if cid == "e" * 32 else altered,
        registry_records=registry,
        key=KEY,
    )
    assert not summary.eligible_candidate_ids


def test_short_text_is_withheld_generically(registry):
    summary = screen_candidates(
        metadata_rows=[_metadata("1" * 32)],
        text_loader=lambda _: "too short",
        registry_records=registry,
        key=KEY,
    )
    assert not summary.eligible_candidate_ids
    assert summary.public_record()["not_released_count"] == 1


def test_registry_integrity_and_three_split_coverage_are_checked(tmp_path, registry):
    registry_path = tmp_path / "registry.json"
    manifest_path = tmp_path / "manifest.json"
    payload = {
        "schema_version": 1,
        "fingerprint_version": "hmac-shingle-v1",
        "normalization_version": "candidate-normalization-v1",
        "key_id": "synthetic-key",
        "covered_splits": ["Train", "Development", "Test"],
        "records": [
            {
                "split": r.split,
                "source_hmac": r.source_hmac,
                "author_hmac": r.author_hmac,
                "article_hmac": r.article_hmac,
                "exact_text_hmac": r.exact_text_hmac,
                "shingle_hmacs": sorted(r.shingle_hmacs),
            }
            for r in registry
        ],
    }
    raw = (json.dumps(payload, sort_keys=True) + "\n").encode()
    registry_path.write_bytes(raw)
    manifest = {
        "schema_version": 1,
        "registry_sha256": hashlib.sha256(raw).hexdigest(),
        "authorized_by": "synthetic-custodian",
        "authorization_ref": "synthetic-approval",
        "purpose": "candidate_screening_only",
        "key_id": "synthetic-key",
        "record_counts": {"Train": 1, "Development": 1, "Test": 1},
        "key_check": _hmac_hex(KEY, "key-check-v1", "registry"),
    }
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    assert len(_load_registry(registry_path, manifest_path, KEY)) == 3

    manifest["record_counts"]["Test"] = 2
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(ValueError, match="sealed screening inputs"):
        _load_registry(registry_path, manifest_path, KEY)

