"""Split the already fingerprinted Train/Dev handoff into private replay files."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

EXPECTED = {
    "cohort": "378e8c142d5d4b969b133c5ddd270cff54efb01f832c5f91b8e9a189ef21617e",
    "corpus": "c6b904979d4bb40effb6e19ec20033bd803f0e42bb6969e901b836f8e36b5848",
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(cohort, corpus, out):
    if {name: sha(path) for name, path in (("cohort", cohort), ("corpus", corpus))} != EXPECTED:
        raise ValueError("Inputs do not match the previously verified Train/Dev handoff")
    if out.exists():
        raise FileExistsError("Output directory already exists")
    with cohort.open(encoding="utf-8-sig", newline="") as stream:
        metadata = {row["row_id"]: row for row in csv.DictReader(stream)}
    split_rows = {"train": [], "val": []}
    seen = set()
    with corpus.open(encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            rid, split = row["source_id"], row["split"]
            if split not in split_rows or rid in seen or rid not in metadata or metadata[rid]["split"] != split:
                raise ValueError("Unexpected split, duplicate or unmatched source")
            seen.add(rid)
            meta = metadata[rid]
            split_rows[split].append({
                "id": rid, "split": split, "author": meta["author"],
                "label": meta["narrative_name"], "original": row["source"],
            })
    if {split: len(rows) for split, rows in split_rows.items()} != {"train": 96, "val": 43}:
        raise ValueError("Unexpected Train/Dev source counts")
    out.mkdir(parents=True)
    paths = {}
    for split, rows in split_rows.items():
        path = out / (split + ".jsonl")
        with path.open("x", encoding="utf-8", newline="\n") as sink:
            for row in rows:
                sink.write(json.dumps(row, ensure_ascii=False) + "\n")
        paths[split] = sha(path)
    manifest = {"source_sha256": EXPECTED, "split_sha256": paths, "counts": {"train": 96, "val": 43},
                "representations": "not copied; recompute from split originals only"}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("cohort", "corpus", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    prepare(args.cohort, args.corpus, args.out)
