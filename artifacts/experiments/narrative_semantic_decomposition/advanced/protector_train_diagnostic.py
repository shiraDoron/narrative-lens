"""Aggregate V2 gate behavior on the separately exported Train originals."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import re

from evidence_v2 import build, gate_candidates, neutralized

TRAIN_SHA256 = "47d7caeee7ee55996140e9fb3c7a85fadb2ce3cc7bdfd076f9ccc01914fbc314"
TOKEN = re.compile(r"\w+")


def diagnose(texts):
    counts = Counter({name: 0 for name in (
        "texts", "candidate_spans", "texts_with_candidates", "allowed", "abstentions", "edits",
        "blocked_protected_evidence_or_uncertain_context", "blocked_outside_supported_wrapper",
        "blocked_below_threshold", "tokens", "protected_tokens", "whole_source_blocked",
    )})
    for text in texts:
        if not text:
            raise ValueError("Empty source")
        mask = build("local", text)
        protected = mask["protected"]
        candidates = mask["suspect"]
        for start, end in protected:
            if not 0 <= start < end <= len(text):
                raise ValueError("Invalid protected span")
        for candidate in candidates:
            start, end = candidate["span"]
            if not 0 <= start < end <= len(text):
                raise ValueError("Invalid candidate span")
        result = gate_candidates(mask, candidates)
        counts["texts"] += 1
        counts["candidate_spans"] += len(candidates)
        counts["texts_with_candidates"] += bool(candidates)
        counts["allowed"] += len(result["allow"])
        counts["abstentions"] += result["abstain"]
        counts["edits"] += neutralized(text, mask) != text
        counts.update("blocked_" + item["reason"] for item in result["blocked"])
        tokens = list(TOKEN.finditer(text))
        counts["tokens"] += len(tokens)
        counts["protected_tokens"] += sum(
            any(a <= token.start() and token.end() <= b for a, b in protected)
            for token in tokens
        )
        whole = gate_candidates(mask, [{"span": [0, len(text)], "score": 1.0}])
        counts["whole_source_blocked"] += whole["abstain"]
    return dict(counts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train-export", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    digest = hashlib.sha256(args.train_export.read_bytes()).hexdigest()
    if digest != TRAIN_SHA256:
        raise ValueError("Train export does not match the previously verified Train fingerprint")
    with args.train_export.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    if len(rows) != 96 or len({row["pair_id"] for row in rows}) != 96:
        raise ValueError("Expected 96 unique Train sources")
    result = {
        "experiment_id": "EXP-SEM-V2-TRAIN-GATE-005",
        "data": {"split": "train", "export_sha256": digest},
        "config": {"variant": "Original", "threshold": 0.85, "candidate_generator": "V2 wrapper only"},
        "metrics": diagnose(row["original"] for row in rows),
        "limitations": [
            "Candidates are the V2 wrapper candidates, not an independent noise detector.",
            "Protected tokens reflect the V2 heuristic, not verified narrative evidence.",
            "No classifier, random intervention or human preservation judgment was evaluated.",
        ],
    }
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
