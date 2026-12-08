"""Compare two local-only AI facet annotations on a frozen blind Train packet.

The script validates packet hashes, source alignment and span offsets, then
writes aggregate-only agreement to ignored ``local/``. It never loads class
labels, authors, classifier predictions, rewrites, Development or Test.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _positions(text: str, spans: list[dict], quote_key: str) -> set[int]:
    positions: set[int] = set()
    for span in spans:
        start, end, quote = span["start"], span["end"], span[quote_key]
        if (type(start) is not int or type(end) is not int or not 0 <= start < end <= len(text)
                or not isinstance(quote, str) or text[start:end] != quote):
            raise ValueError("Annotation span is not anchored to packet text")
        positions.update(range(start, end))
    return positions


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def compare(packet: dict, packet_sha: str, codex: dict, review: dict,
            clarification: dict, prior_roles: dict, blind_key: dict) -> dict:
    texts = {row["blind_id"]: row["text"] for row in packet["sources"]}
    if len(texts) != 20 or len(texts) != len(packet["sources"]):
        raise ValueError("Expected exactly 20 unique blind sources")
    if review.get("packet_sha256") != packet_sha or review.get("source_count") != 20:
        raise ValueError("Model 2 review is not bound to this 20-source packet")
    if set(review.get("source_ids", [])) != set(texts):
        raise ValueError("Model 2 review IDs differ from the canonical blind packet")
    if clarification.get("packet_sha256") != packet_sha:
        raise ValueError("Noise clarification is not bound to the same packet")
    if codex.get("blind_to_source_labels") is not True or codex.get("blind_to_authors") is not True:
        raise ValueError("Codex facet annotations must declare label and author blinding")

    codex_by_pair = {row["pair_id"]: row for row in codex["sources"]}
    if len(codex_by_pair) != 20:
        raise ValueError("Expected 20 unique Codex facet annotations")
    if not set(texts).issubset(blind_key):
        raise ValueError("Blind key is missing canonical packet IDs")
    pair_by_blind = {blind: blind_key[blind] for blind in texts}
    if set(pair_by_blind.values()) != set(codex_by_pair):
        raise ValueError("Blind key and Codex annotation source IDs differ")
    model2_by_blind = {row["blind_id"]: row for row in review["reviews"]}
    clarification_by_blind = {row["blind_id"]: row for row in clarification["rows"]}
    prior_by_blind = {row["blind_id"]: row for row in prior_roles["sources"]}
    for aligned in (model2_by_blind, clarification_by_blind, prior_by_blind):
        if set(aligned) != set(texts):
            raise ValueError("An aligned review does not exactly cover the packet")
    for blind_id, row in clarification_by_blind.items():
        text = texts[blind_id]
        noise = row["removable_text_noise"]
        cues = row["phrase_level_stylistic_rhetorical_cues"]
        _positions(text, noise.get("spans", []), "quote")
        _positions(text, cues.get("spans", []), "quote")
        if (noise["status"] == "present") != bool(noise.get("spans")):
            raise ValueError("Present text Noise requires an anchored span")

    facets = tuple(codex["facets"])
    result_facets = {}
    for facet in facets:
        pairs: Counter[str] = Counter()
        intersection_total = union_total = both_present = 0
        per_source_jaccard: list[float] = []
        for blind_id, text in texts.items():
            codex_row = codex_by_pair[pair_by_blind[blind_id]]["facets"][facet]
            model2_row = model2_by_blind[blind_id]["facets"][facet]
            status_a, status_b = codex_row["status"], model2_row["status"]
            if status_a not in ("present", "absent", "unknown", "unreviewed"):
                raise ValueError(f"Invalid Codex status for facet {facet}")
            if status_b not in ("present", "absent", "unknown", "unreviewed"):
                raise ValueError(f"Invalid Model 2 status for facet {facet}")
            spans_a = _positions(text, codex_row.get("spans", []), "text")
            spans_b = _positions(text, model2_row.get("spans", []), "quote")
            # Unknown may still carry a cited but inconclusive span. Only a
            # declared absence must have no supporting span; a positive status
            # must cite at least one exact span.
            if ((status_a == "present" and not spans_a) or
                    (status_a == "absent" and spans_a) or
                    (status_b == "present" and not spans_b) or
                    (status_b == "absent" and spans_b)):
                raise ValueError(f"Present status requires spans for facet {facet}")
            pairs[f"{status_a}|{status_b}"] += 1
            if status_a == status_b == "present":
                union = spans_a | spans_b
                if union:
                    intersection = len(spans_a & spans_b)
                    intersection_total += intersection
                    union_total += len(union)
                    per_source_jaccard.append(intersection / len(union))
                    both_present += 1
        comparable = sum(count for pair, count in pairs.items()
                         if all(status in ("present", "absent") for status in pair.split("|")))
        agreement = sum(pairs[pair] for pair in ("present|present", "absent|absent"))
        result_facets[facet] = {
            "status_pairs": dict(pairs),
            "known_status_agreement": agreement / comparable if comparable else None,
            "known_status_n": comparable,
            "both_present_sources": both_present,
            "micro_character_jaccard": intersection_total / union_total if union_total else None,
            "macro_source_character_jaccard": (sum(per_source_jaccard) / len(per_source_jaccard)
                                                if per_source_jaccard else None),
        }

    noise_counts = Counter(row["removable_text_noise"]["status"]
                           for row in clarification_by_blind.values())
    noise_pairs = Counter(
        f"{prior_by_blind[blind_id]['noise']['status']}|"
        f"{clarification_by_blind[blind_id]['removable_text_noise']['status']}"
        for blind_id in texts
    )
    style_cue_sources = sum(bool(row["phrase_level_stylistic_rhetorical_cues"].get("spans"))
                            for row in clarification_by_blind.values())
    statistical_status = Counter(row["statistical_feature_level_candidates"]["status"]
                                 for row in clarification_by_blind.values())
    return {
        "experiment_id": "EXP-ROLE-PILOT-CANONICAL-001",
        "comparison": "Codex AI 12-facet annotation versus text-only Model 2 AI review",
        "review_type": "AI vs AI; not human validation",
        "packet_sha256": packet_sha,
        "n": 20,
        "facets": result_facets,
        "text_level_noise_model2_counts": dict(noise_counts),
        "previous_vs_new_model2_noise_status_pairs": dict(noise_pairs),
        "phrase_level_style_or_rhetorical_cue_sources": style_cue_sources,
        "statistical_feature_level_shortcut_status_counts": dict(statistical_status),
        "limitations": [
            "Codex facet review had prior Model 2 role annotations in context; annotator inputs were not fully independent.",
            "Model 2 reviewed only the canonical text packet and did not consult Codex facets, labels, author mapping, predictions, rewrites or Test.",
            "Agreement and span overlap measure AI annotation consistency, not truth, human validation or predictive relevance.",
            "Known status agreement excludes unknown/unreviewed; spans compare only when both mark present.",
            "Phrase-level rhetorical cues may be meaningful and are not classified as removable noise.",
            "Sentence length, function-word rates, punctuation and capitalization were not quantified; statistical feature shortcuts remain unreviewed.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packet", type=Path, required=True)
    parser.add_argument("--codex", type=Path, required=True)
    parser.add_argument("--model2-review", type=Path, required=True)
    parser.add_argument("--noise-clarification", type=Path, required=True)
    parser.add_argument("--prior-roles", type=Path, required=True)
    parser.add_argument("--blind-key", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    local_root = (root / "local").resolve()
    if not args.out.resolve().is_relative_to(local_root):
        raise ValueError("Aggregate output must remain under ignored local/")
    packet_sha = _sha256(args.packet)
    result = compare(_read(args.packet), packet_sha, _read(args.codex), _read(args.model2_review),
                     _read(args.noise_clarification), _read(args.prior_roles), _read(args.blind_key))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2, allow_nan=False)
        handle.write("\n")
    print("Aggregate AI agreement saved locally; source rows remain private.")


if __name__ == "__main__":
    main()
