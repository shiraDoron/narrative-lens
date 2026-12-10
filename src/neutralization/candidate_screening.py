"""Custodian-run screening of new corpus candidates against sealed split fingerprints.

This module never loads frozen source text. Its private registry contains only
keyed fingerprints; the candidate text loader is called only after the
metadata, rights attestation, author and article checks pass.
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import re
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Mapping
from urllib.parse import urlsplit, urlunsplit


GATE_VERSION = "candidate-screen-v1"
REGISTRY_SCHEMA_VERSION = 1
REQUIRED_SPLITS = frozenset({"Train", "Development", "Test"})
REQUIRED_RIGHTS_USES = frozenset(
    {"local_text_storage", "blind_human_review", "ai_annotation", "research_analysis"}
)
SHINGLE_SIZE = 5
MIN_WORDS_FOR_NEAR_DUP = 30
NEAR_DUPLICATE_JACCARD = 0.80
NEAR_DUPLICATE_CONTAINMENT = 0.95
_OPAQUE_ID = re.compile(r"^[0-9a-f]{32}$")
_HEX_256 = re.compile(r"^[0-9a-f]{64}$")


class ScreeningInputError(ValueError):
    """A generic, non-row-specific input failure safe to report to operators."""


@dataclass(frozen=True)
class FingerprintRecord:
    split: str
    source_hmac: str
    author_hmac: str
    article_hmac: str
    exact_text_hmac: str
    shingle_hmacs: frozenset[str]


@dataclass(frozen=True)
class CandidateMetadata:
    candidate_id: str
    source_key: str
    author_key: str
    article_url: str
    rights_status: str
    rights_evidence_ref: str
    authorized_uses: frozenset[str]


@dataclass(frozen=True)
class ScreeningSummary:
    candidate_count: int
    eligible_count: int
    not_released_count: int
    eligible_candidate_ids: tuple[str, ...]

    def public_record(self) -> dict[str, object]:
        """Return only release status; never serialize a match reason or split."""
        return {
            "gate_version": GATE_VERSION,
            "candidate_count": self.candidate_count,
            "eligible_count": self.eligible_count,
            "not_released_count": self.not_released_count,
            "eligible_candidate_ids": list(self.eligible_candidate_ids),
        }


def _normalize_identity(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def _normalize_url(value: str) -> str:
    try:
        parts = urlsplit(value.strip())
        if parts.scheme.casefold() not in {"http", "https"} or not parts.hostname:
            return ""
        host = parts.hostname.casefold().removeprefix("www.")
        default_port = 80 if parts.scheme.casefold() == "http" else 443
        port = f":{parts.port}" if parts.port and parts.port != default_port else ""
        path = re.sub(r"/{2,}", "/", parts.path or "/").rstrip("/") or "/"
        # Query strings and fragments are excluded to collapse tracking and share URLs.
        return urlunsplit((parts.scheme.casefold(), host + port, path, "", ""))
    except ValueError:
        return ""


def _normalize_text(value: str) -> str:
    return " ".join(unicodedata.normalize("NFC", value).split())


def _tokens(value: str) -> list[str]:
    normalized = unicodedata.normalize("NFKC", value).casefold()
    return re.findall(r"[^\W_]+", normalized, flags=re.UNICODE)


def _hmac_hex(key: bytes, domain: str, value: str) -> str:
    payload = domain.encode("ascii") + b"\0" + value.encode("utf-8")
    return hmac.new(key, payload, hashlib.sha256).hexdigest()


def _text_fingerprints(text: str, key: bytes) -> tuple[str, frozenset[str], int]:
    normalized = _normalize_text(text)
    tokens = _tokens(normalized)
    shingles = {
        _hmac_hex(key, "shingle-v1", " ".join(tokens[i : i + SHINGLE_SIZE]))
        for i in range(max(0, len(tokens) - SHINGLE_SIZE + 1))
    }
    return _hmac_hex(key, "text-v1", normalized), frozenset(shingles), len(tokens)


def _load_registry(registry_path: Path, manifest_path: Path, key: bytes) -> list[FingerprintRecord]:
    try:
        raw_bytes = registry_path.read_bytes()
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        registry = json.loads(raw_bytes.decode("utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ScreeningInputError("sealed screening inputs unavailable or invalid") from exc

    digest = hashlib.sha256(raw_bytes).hexdigest()
    if (
        manifest.get("schema_version") != REGISTRY_SCHEMA_VERSION
        or manifest.get("registry_sha256") != digest
        or not isinstance(manifest.get("authorized_by"), str)
        or not manifest.get("authorized_by", "").strip()
        or not isinstance(manifest.get("authorization_ref"), str)
        or not manifest.get("authorization_ref", "").strip()
        or manifest.get("purpose") != "candidate_screening_only"
        or manifest.get("key_id") != registry.get("key_id")
        or registry.get("schema_version") != REGISTRY_SCHEMA_VERSION
        or registry.get("fingerprint_version") != "hmac-shingle-v1"
        or registry.get("normalization_version") != "candidate-normalization-v1"
        or set(registry.get("covered_splits", [])) != REQUIRED_SPLITS
        or not hmac.compare_digest(str(manifest.get("key_check", "")), _hmac_hex(key, "key-check-v1", "registry"))
    ):
        raise ScreeningInputError("sealed screening inputs unavailable or invalid")

    raw_records = registry.get("records")
    if not isinstance(raw_records, list) or not raw_records:
        raise ScreeningInputError("sealed screening inputs unavailable or invalid")

    records: list[FingerprintRecord] = []
    seen_splits: set[str] = set()
    split_counts = {split: 0 for split in REQUIRED_SPLITS}
    try:
        for row in raw_records:
            split = row["split"]
            source = row["source_hmac"]
            author = row["author_hmac"]
            article = row["article_hmac"]
            exact = row["exact_text_hmac"]
            shingles = frozenset(row["shingle_hmacs"])
            if (
                split not in REQUIRED_SPLITS
                or not all(_HEX_256.fullmatch(v) for v in (source, author, article, exact))
                or any(not _HEX_256.fullmatch(v) for v in shingles)
                or not shingles
            ):
                raise ValueError
            seen_splits.add(split)
            split_counts[split] += 1
            records.append(FingerprintRecord(split, source, author, article, exact, shingles))
    except (KeyError, TypeError, ValueError) as exc:
        raise ScreeningInputError("sealed screening inputs unavailable or invalid") from exc
    manifest_counts = manifest.get("record_counts")
    if (
        seen_splits != REQUIRED_SPLITS
        or not isinstance(manifest_counts, dict)
        or manifest_counts != split_counts
    ):
        raise ScreeningInputError("sealed screening inputs unavailable or invalid")
    return records


def _parse_metadata(rows: Iterable[Mapping[str, object]]) -> list[CandidateMetadata]:
    result: list[CandidateMetadata] = []
    ids: set[str] = set()
    try:
        for row in rows:
            fields = ("candidate_id", "source_key", "author_key", "article_url", "rights_status", "rights_evidence_ref")
            if any(not isinstance(row.get(field), str) for field in fields):
                raise ValueError
            candidate_id = row["candidate_id"]
            source_key = row["source_key"]
            author_key = row["author_key"]
            article_url = row["article_url"]
            rights_status = row["rights_status"]
            evidence = row["rights_evidence_ref"]
            if not source_key.strip() or not author_key.strip():
                raise ValueError
            uses = frozenset(str(x) for x in row["authorized_uses"])
            if not _OPAQUE_ID.fullmatch(candidate_id) or candidate_id in ids or not source_key.strip():
                raise ValueError
            ids.add(candidate_id)
            result.append(
                CandidateMetadata(candidate_id, source_key, author_key, article_url, rights_status, evidence, uses)
            )
    except (KeyError, TypeError, ValueError) as exc:
        raise ScreeningInputError("candidate metadata invalid") from exc
    if not result:
        raise ScreeningInputError("candidate metadata invalid")
    return result


def _has_near_duplicate(candidate: frozenset[str], known: frozenset[str]) -> bool:
    if not candidate or not known:
        return False
    intersection = len(candidate & known)
    union = len(candidate | known)
    jaccard = intersection / union if union else 0.0
    containment = intersection / min(len(candidate), len(known))
    return jaccard >= NEAR_DUPLICATE_JACCARD or containment >= NEAR_DUPLICATE_CONTAINMENT


def screen_candidates(
    *,
    metadata_rows: Iterable[Mapping[str, object]],
    text_loader: Callable[[str], str],
    registry_records: list[FingerprintRecord],
    key: bytes,
) -> ScreeningSummary:
    """Screen rights and overlap privately; return only cleared random IDs and counts.

    The caller must provide a rights-cleared metadata batch and a custodian-loaded
    fingerprint registry. Text is loaded only for records whose rights and
    author/article checks pass. No exclusion reason is returned or logged.
    """
    if len(key) < 32:
        raise ScreeningInputError("screening credentials invalid")
    candidates = _parse_metadata(metadata_rows)
    blocked: set[str] = set()
    author_hmacs = {r.author_hmac for r in registry_records}
    source_hmacs = {r.source_hmac for r in registry_records}
    article_hmacs = {r.article_hmac for r in registry_records}
    exact_hmacs = {r.exact_text_hmac for r in registry_records}
    registry_shingles = [r.shingle_hmacs for r in registry_records]

    ready_for_text: list[CandidateMetadata] = []
    for candidate in candidates:
        rights_ok = (
            candidate.rights_status == "cleared"
            and bool(candidate.rights_evidence_ref.strip())
            and REQUIRED_RIGHTS_USES.issubset(candidate.authorized_uses)
        )
        author = _normalize_identity(candidate.author_key)
        article = _normalize_url(candidate.article_url)
        if not rights_ok or not author or not article:
            blocked.add(candidate.candidate_id)
            continue
        if (
            _hmac_hex(key, "source-v1", _normalize_identity(candidate.source_key)) in source_hmacs
            or
            _hmac_hex(key, "author-v1", author) in author_hmacs
            or _hmac_hex(key, "article-v1", article) in article_hmacs
        ):
            blocked.add(candidate.candidate_id)
            continue
        ready_for_text.append(candidate)

    candidate_fingerprints: dict[str, tuple[str, frozenset[str]]] = {}
    for candidate in ready_for_text:
        try:
            text = text_loader(candidate.candidate_id)
        except (OSError, UnicodeError):
            blocked.add(candidate.candidate_id)
            continue
        if not isinstance(text, str) or len(_tokens(text)) < MIN_WORDS_FOR_NEAR_DUP:
            blocked.add(candidate.candidate_id)
            continue
        exact, shingles, _ = _text_fingerprints(text, key)
        if exact in exact_hmacs or any(_has_near_duplicate(shingles, known) for known in registry_shingles):
            blocked.add(candidate.candidate_id)
            continue
        candidate_fingerprints[candidate.candidate_id] = (exact, shingles)

    # Duplicates within the incoming batch are all withheld for curator review.
    batch_ids = list(candidate_fingerprints)
    batch_duplicate_ids: set[str] = set()
    for i, left_id in enumerate(batch_ids):
        left_exact, left_shingles = candidate_fingerprints[left_id]
        for right_id in batch_ids[i + 1 :]:
            right_exact, right_shingles = candidate_fingerprints[right_id]
            if left_exact == right_exact or _has_near_duplicate(left_shingles, right_shingles):
                batch_duplicate_ids.update((left_id, right_id))
    blocked.update(batch_duplicate_ids)

    eligible = tuple(sorted(set(candidate_fingerprints) - blocked))
    return ScreeningSummary(
        candidate_count=len(candidates),
        eligible_count=len(eligible),
        not_released_count=len(candidates) - len(eligible),
        eligible_candidate_ids=eligible,
    )


def _read_metadata(path: Path) -> list[dict[str, object]]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ScreeningInputError("candidate metadata invalid") from exc
    if not isinstance(value, list):
        raise ScreeningInputError("candidate metadata invalid")
    return value


def _cli() -> int:
    parser = argparse.ArgumentParser(description="Custodian-only sealed fingerprint candidate gate")
    parser.add_argument("--metadata", required=True, type=Path)
    parser.add_argument("--text-dir", required=True, type=Path)
    parser.add_argument("--registry", required=True, type=Path)
    parser.add_argument("--registry-manifest", required=True, type=Path)
    parser.add_argument("--key-file", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    try:
        key = args.key_file.read_bytes()
        records = _load_registry(args.registry, args.registry_manifest, key)
        metadata = _read_metadata(args.metadata)

        def load_candidate_text(candidate_id: str) -> str:
            # Names are opaque random IDs, validated before this function is called.
            return (args.text_dir / f"{candidate_id}.txt").read_text(encoding="utf-8")

        summary = screen_candidates(
            metadata_rows=metadata,
            text_loader=load_candidate_text,
            registry_records=records,
            key=key,
        )
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(summary.public_record(), indent=2) + "\n", encoding="utf-8")
        return 0
    except (OSError, ScreeningInputError):
        # No paths, candidate IDs, splits, or private match details are logged.
        print("Screening could not be completed; contact the authorized data custodian.", file=sys.stderr)
        return 2


if __name__ == "__main__":  # pragma: no cover - CLI exercised only with synthetic data.
    raise SystemExit(_cli())
