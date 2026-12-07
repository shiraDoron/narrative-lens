"""Join the existing, prefiltered Train-only exports without opening Test."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path

EXPECTED = {
    "train_export": "47d7caeee7ee55996140e9fb3c7a85fadb2ce3cc7bdfd076f9ccc01914fbc314",
    "cohort_train_dev": "378e8c142d5d4b969b133c5ddd270cff54efb01f832c5f91b8e9a189ef21617e",
    "corpus_train_dev": "c6b904979d4bb40effb6e19ec20033bd803f0e42bb6969e901b836f8e36b5848",
}
TRAIN_HEADER = ["pair_id", "original", "soft", "ultra", "soft_label", "ultra_label", "notes"]
OUTPUT_HEADER = ["pair_id", "author", "narrative_name", "original", "few_shot", "soft", "ultra"]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(train_export: Path, cohort_path: Path, corpus_path: Path, output: Path) -> dict:
    paths = {"train_export": train_export, "cohort_train_dev": cohort_path,
             "corpus_train_dev": corpus_path}
    for name, path in paths.items():
        if sha256(path) != EXPECTED[name]:
            raise ValueError(f"Unexpected frozen input fingerprint for {name}")

    # This source is the physically prefiltered Train/Dev artifact; Test is not an input.
    corpus = {}
    with corpus_path.open(encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            row = json.loads(line)
            if row["split"] not in {"train", "val"}:
                raise ValueError("The supplied artifact is not the verified Train/Dev-only file")
            if row["split"] == "train":
                if row["source_id"] in corpus:
                    raise ValueError("Duplicate Train corpus ID")
                corpus[row["source_id"]] = row

    with train_export.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != TRAIN_HEADER:
            raise ValueError("Unexpected Train export schema")
        exports = list(reader)
    if len(exports) != 96 or len({r["pair_id"] for r in exports}) != 96:
        raise ValueError("Expected 96 unique Train template rows")
    export_ids = {r["pair_id"] for r in exports}
    with cohort_path.open(encoding="utf-8-sig", newline="") as handle:
        cohort_rows = [row for row in csv.DictReader(handle)
                       if row["split"] == "train" and row["row_id"] in export_ids]
    cohort = {row["row_id"]: row for row in cohort_rows}
    if len(cohort) != len(cohort_rows) or len(cohort) != 96:
        raise ValueError("Expected 96 unique Train cohort rows matching the paired export")
    if set(corpus) != set(cohort) or export_ids != set(cohort):
        raise ValueError("Train IDs do not align across the prefiltered inputs")

    rows = []
    for item in exports:
        rid = item["pair_id"]
        source = corpus[rid]
        label_row = cohort[rid]
        if label_row["split"] != source["split"] or item["original"] != source["source"]:
            raise ValueError("Split or source-text mismatch")
        rows.append({"pair_id": rid, "author": label_row["author"],
                     "narrative_name": label_row["narrative_name"],
                     "original": source["source"], "few_shot": source["rewrite"],
                     "soft": item["soft"], "ultra": item["ultra"]})

    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=OUTPUT_HEADER, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return {"split": "train", "sources": len(rows), "fields": OUTPUT_HEADER,
            "input_sha256": {name: sha256(path) for name, path in paths.items()},
            "train_only_output_sha256": sha256(output)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train-export", type=Path, required=True)
    parser.add_argument("--cohort", type=Path, required=True)
    parser.add_argument("--corpus", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args()
    manifest = prepare(args.train_export, args.cohort, args.corpus, args.out)
    args.manifest.parent.mkdir(parents=True, exist_ok=True)
    args.manifest.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in manifest.items() if k != "input_sha256"}, indent=2))


if __name__ == "__main__":
    main()
