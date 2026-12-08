"""Verify Train-only recovery conversion without relying on private corpus files."""

import csv
import hashlib
import io
import json

import pytest

import experiments.algorithm_selection.prepare_recovered_train as converter
from experiments.algorithm_selection.run_contextual import (
    CONVERTED_TRAIN_SHA256, TRAIN_SHA256, load_evidence, load_verified_sources,
)


def test_conversion_preserves_rows_and_rejects_non_train(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(converter, "__file__", str(tmp_path / "experiments" / "algorithm_selection" / "x.py"))
    ultra = (
        "Topic: tax. Claim: unspecified. Position: voters should decide. Support: 12 votes.\n\n"
        "Values: unspecified. Actors: Morgan. Responsibility: unspecified. Cause: unspecified. Framing: report.\n\n"
        "Legitimacy: unspecified. Qualifications: may change. Conclusion: unspecified. Priority: unspecified."
    )
    rows = [{"pair_id": f"id{i:03}", "split": "train", "author": f"author{i % 9}",
             "narrative_name": ("Left-wing", "Right-wing")[i % 2],
             "original": f"original {i}", "few_shot": f"rewrite {i}",
             "fixed_template_soft": f"soft {i}", "fixed_template_ultra": ultra}
            for i in range(96)]
    raw = "".join(json.dumps(row) + "\n" for row in rows).encode("utf-8")
    input_path = tmp_path / "train.jsonl"
    input_path.write_bytes(raw)
    input_hash = hashlib.sha256(raw).hexdigest()
    monkeypatch.setattr(converter, "RECOVERED_TRAIN_SHA256", input_hash)
    csv_buffer = io.StringIO(newline="")
    writer = csv.DictWriter(csv_buffer, fieldnames=converter.HEADER, lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({**{k: row[k] for k in ("pair_id", "author", "narrative_name", "original", "few_shot")},
                         "soft": row["fixed_template_soft"], "ultra": row["fixed_template_ultra"]})
    monkeypatch.setattr(converter, "CONVERTED_TRAIN_SHA256",
                        hashlib.sha256(csv_buffer.getvalue().encode("utf-8")).hexdigest())
    manifest = tmp_path / "recovery.json"
    manifest.write_text(json.dumps({"git_commit": converter.RECOVERY_COMMIT, "counts": {"train": 96},
                                    "outputs": {"train.jsonl": {"sha256": input_hash}}}), encoding="utf-8")
    output = tmp_path / "local" / "train.csv"
    output_manifest = tmp_path / "local" / "manifest.json"
    result = converter.convert(input_path, manifest, output, output_manifest)
    assert result["sources"] == 96
    with output.open(encoding="utf-8", newline="") as handle:
        converted = list(csv.DictReader(handle))
    for original, converted_row in zip(rows, converted, strict=True):
        assert all(original[key] == converted_row[key]
                   for key in ("pair_id", "author", "narrative_name", "original", "few_shot"))
        assert original["fixed_template_soft"] == converted_row["soft"]
        assert original["fixed_template_ultra"] == converted_row["ultra"]
    with pytest.raises(FileExistsError):
        converter.convert(input_path, manifest, output, output_manifest)

    rows[0]["split"] = "val"
    raw = "".join(json.dumps(row) + "\n" for row in rows).encode("utf-8")
    input_path.write_bytes(raw)
    bad_hash = hashlib.sha256(raw).hexdigest()
    monkeypatch.setattr(converter, "RECOVERED_TRAIN_SHA256", bad_hash)
    manifest.write_text(json.dumps({"git_commit": converter.RECOVERY_COMMIT, "counts": {"train": 96},
                                    "outputs": {"train.jsonl": {"sha256": bad_hash}}}), encoding="utf-8")
    with pytest.raises(ValueError, match="schema, splits"):
        converter.convert(input_path, manifest, tmp_path / "local" / "bad.csv",
                          tmp_path / "local" / "bad_manifest.json")
    assert not (tmp_path / "local" / "bad.csv").exists()


def test_recovered_provenance_and_evidence_fingerprint_are_required(tmp_path) -> None:
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"split": "train", "sources": 96,
                                    "train_only_output_sha256": CONVERTED_TRAIN_SHA256}),
                        encoding="utf-8")
    with pytest.raises(ValueError, match="provenance"):
        load_verified_sources(tmp_path / "must_not_be_opened", manifest)
    evidence = tmp_path / "evidence.json"
    evidence.write_text(json.dumps({"train_sha256": TRAIN_SHA256}), encoding="utf-8")
    with pytest.raises(ValueError, match="not bound"):
        load_evidence(evidence, [], CONVERTED_TRAIN_SHA256)
