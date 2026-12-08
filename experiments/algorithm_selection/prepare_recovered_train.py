"""Convert the independently fingerprinted recovered Train JSONL to the historical join schema."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
from pathlib import Path

from experiments.algorithm_selection.run_nested import HEADER, parse_ultra

RECOVERED_TRAIN_SHA256 = "e3102b9c73d9af25b974f45f15ae8132cdc822f2ca03cd7530d45710230cad4b"
CONVERTED_TRAIN_SHA256 = "08f7b973f2f5daf820a62d3c7021e85d20726713c8791c0182e7924d546ee712"
RECOVERY_COMMIT = "aa221c2e6961af979cc5e5f5963542ef35732cdc"
REQUIRED_FIELDS = frozenset({
    "pair_id", "split", "author", "narrative_name", "original", "few_shot",
    "fixed_template_soft", "fixed_template_ultra",
})


def convert(train: Path, recovery_manifest: Path, output: Path, manifest_output: Path) -> dict:
    """Verify only the Train artifact, preserve its rows, and write private non-overwriting outputs."""
    root = Path(__file__).resolve().parents[2]
    private = (root / "local").resolve()
    if not output.resolve().is_relative_to(private) or not manifest_output.resolve().is_relative_to(private):
        raise ValueError("Both output files must be under the ignored local directory")
    if output.resolve() == manifest_output.resolve() or output.exists() or manifest_output.exists():
        raise FileExistsError("Output paths must be different and must not exist")
    metadata = json.loads(recovery_manifest.read_text(encoding="utf-8-sig"))
    if (metadata.get("git_commit") != RECOVERY_COMMIT or metadata.get("counts", {}).get("train") != 96
            or metadata.get("outputs", {}).get("train.jsonl", {}).get("sha256") != RECOVERED_TRAIN_SHA256):
        raise ValueError("Recovery manifest does not describe the frozen Train export")
    raw = train.read_bytes()
    if hashlib.sha256(raw).hexdigest() != RECOVERED_TRAIN_SHA256:
        raise ValueError("Recovered Train artifact fingerprint mismatch")
    rows = [json.loads(line) for line in raw.decode("utf-8-sig").splitlines() if line.strip()]
    if (len(rows) != 96 or any(set(row) != REQUIRED_FIELDS or row["split"] != "train" for row in rows)
            or len({row["pair_id"] for row in rows}) != 96
            or len({row["author"] for row in rows}) != 9
            or {row["narrative_name"] for row in rows} != {"Left-wing", "Right-wing"}):
        raise ValueError("Recovered Train schema, splits, IDs, authors or labels do not match")
    if any(not isinstance(row[field], str) or not row[field].strip()
           for row in rows for field in REQUIRED_FIELDS):
        raise ValueError("Recovered Train fields must be nonempty strings")
    for row in rows:
        parse_ultra(row["fixed_template_ultra"])
    rows.sort(key=lambda row: row["pair_id"])
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=HEADER, lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({
            "pair_id": row["pair_id"], "author": row["author"], "narrative_name": row["narrative_name"],
            "original": row["original"], "few_shot": row["few_shot"],
            "soft": row["fixed_template_soft"], "ultra": row["fixed_template_ultra"],
        })
    data = buffer.getvalue().encode("utf-8")
    if hashlib.sha256(data).hexdigest() != CONVERTED_TRAIN_SHA256:
        raise ValueError("Converted Train artifact differs from the verified deterministic conversion")
    result = {"split": "train", "sources": len(rows), "fields": HEADER,
              "train_only_output_sha256": CONVERTED_TRAIN_SHA256,
              "recovered_train_sha256": RECOVERED_TRAIN_SHA256,
              "recovery_commit": RECOVERY_COMMIT}
    output.parent.mkdir(parents=True, exist_ok=True)
    manifest_output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("xb") as handle:
        handle.write(data)
    with manifest_output.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(result, handle, indent=2)
        handle.write("\n")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train", type=Path, required=True)
    parser.add_argument("--recovery-manifest", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args()
    result = convert(args.train, args.recovery_manifest, args.out, args.manifest)
    print(f"Verified and converted {result['sources']} Train sources to private local files.")


if __name__ == "__main__":
    main()
