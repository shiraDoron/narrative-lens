"""Prepare a local, prediction-blind narrative preservation review pack.

The script refuses inputs outside ``local/`` and requires a matching manifest
that certifies a Train-only file. It never emits review data into the repository.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
from pathlib import Path
from typing import Any

REQUIRED = {"source_id", "split", "method", "original", "rewrite"}
RATING_FIELDS = [
    "claims", "stance", "attribution", "responsibility", "negation",
    "values", "intensity", "modality", "causality", "numbers_time",
    "irony", "structural_meaning", "overall", "critical_change",
    "notes",
]
SCORE_VALUES = {"preserved", "partial", "changed", "not_applicable", "unclear"}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def _under(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


def prepare(input_csv: Path, manifest_path: Path, output_dir: Path, seed: int = 271828) -> tuple[Path, Path]:
    repo = Path(__file__).resolve().parents[2]
    local = repo / "local"
    if not _under(input_csv, local) or not _under(manifest_path, local):
        raise ValueError("Input CSV and manifest must both be inside repository local/.")
    if not _under(output_dir, local):
        raise ValueError("Output directory must be inside repository local/.")
    manifest: dict[str, Any] = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("split") != "Train":
        raise ValueError("Manifest must certify split='Train'.")
    digest = sha256_file(input_csv)
    if manifest.get("sha256") != digest:
        raise ValueError("Input hash does not match the Train-only manifest.")

    with input_csv.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fields = set(reader.fieldnames or [])
        if not REQUIRED <= fields:
            raise ValueError("Input lacks required columns.")
        rows = list(reader)
    # Fail closed before constructing any review text if any other split occurs.
    if not rows or any(row.get("split", "").strip() != "Train" for row in rows):
        raise ValueError("Every row must be explicitly Train; no output was written.")
    if any(not row.get(k, "").strip() for row in rows for k in ("source_id", "method", "original", "rewrite")):
        raise ValueError("Required values are empty; no output was written.")

    rng = random.Random(seed)
    pack_id = f"blind-{seed}"
    review_rows: list[dict[str, str]] = []
    key_rows: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for i, row in enumerate(rows, 1):
        identity = (row["source_id"], row["method"])
        if identity in seen:
            raise ValueError("Duplicate source/method pair; no output was written.")
        seen.add(identity)
        blind_id = f"R{i:04d}"
        flipped = bool(rng.getrandbits(1))
        a, b = (row["rewrite"], row["original"]) if flipped else (row["original"], row["rewrite"])
        review_rows.append({"review_id": blind_id, "text_a": a, "text_b": b, **{k: "" for k in RATING_FIELDS}})
        key_rows.append({"review_id": blind_id, "source_id": row["source_id"], "method": row["method"],
                         "a_is_original": str(not flipped).lower()})
    rng.shuffle(review_rows)

    output_dir.mkdir(parents=True, exist_ok=True)
    review_path = output_dir / f"{pack_id}_review.csv"
    key_path = output_dir / f"{pack_id}_key.local.json"
    if review_path.exists() or key_path.exists():
        raise FileExistsError("Output already exists; choose a new seed or output directory.")
    with review_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["review_id", "text_a", "text_b", *RATING_FIELDS])
        writer.writeheader()
        writer.writerows(review_rows)
    key_path.write_text(json.dumps({"seed": seed, "input_sha256": digest, "rows": key_rows}, ensure_ascii=False, indent=2), encoding="utf-8")
    return review_path, key_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_csv", type=Path)
    parser.add_argument("manifest_json", type=Path)
    parser.add_argument("output_dir", type=Path)
    parser.add_argument("--seed", type=int, default=271828)
    args = parser.parse_args()
    review, key = prepare(args.input_csv, args.manifest_json, args.output_dir, args.seed)
    print(f"Blind review pack: {review.name}; local key: {key.name}")


if __name__ == "__main__":
    main()
