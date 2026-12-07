"""Draw a fixed sample of Train originals for the semantic-protector audit.

Writes two local-only files (never committed; ``local/`` is git-ignored):
- blind_texts.jsonl: blind id and text only, given to the annotator before any mask is shown.
- mask_key.json: blind id, row id, author and the protector's cue spans. Kept separate so the
  annotation step can run without it.

Only Train rows are read. Development and Test rows are excluded by the loader.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from neutralization.data.loader import load_train_dev_pairs  # noqa: E402
from neutralization.semantic_decomposition.semantic_mask import load_representations, protected_spans  # noqa: E402

SAMPLE_SEED = "semantic-audit-v1"
SAMPLE_SIZE = 30


def sample_order(row_id: str) -> str:
    return hashlib.sha256(f"{SAMPLE_SEED}|{row_id}".encode("utf-8")).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--derived", type=Path, default=ROOT / "local" / "neutralization")
    parser.add_argument("--out", type=Path, default=ROOT / "local" / "semantic_audit")
    args = parser.parse_args()

    reps = load_representations(args.derived / "representations.jsonl")
    pairs, _ = load_train_dev_pairs(args.derived / "cohort_train_dev.csv", args.derived / "corpus_train_dev.jsonl")
    train = sorted((p for p in pairs if p.split == "train"), key=lambda p: sample_order(p.row_id))
    chosen = train[:SAMPLE_SIZE]

    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / "blind_texts.jsonl").open("w", encoding="utf-8") as blind, (
        args.out / "mask_key.json"
    ).open("w", encoding="utf-8") as key_file:
        key = []
        for index, pair in enumerate(chosen, start=1):
            blind_id = f"S{index:02d}"
            representation = reps.get(pair.original)
            spans = protected_spans(representation)
            blind.write(json.dumps({"blind_id": blind_id, "text": pair.original}, ensure_ascii=False) + "\n")
            key.append(
                {
                    "blind_id": blind_id,
                    "row_id": pair.row_id,
                    "author": pair.author,
                    "has_representation": representation is not None,
                    "cue_spans": spans,
                }
            )
        json.dump(key, key_file, ensure_ascii=False, indent=2)

    abstain = sum(1 for item in key if not item["has_representation"] or item["cue_spans"] is None)
    print(f"train_pool={len(train)} sampled={len(chosen)} abstain_or_missing={abstain}")
    print(f"written: {args.out}")


if __name__ == "__main__":
    main()
