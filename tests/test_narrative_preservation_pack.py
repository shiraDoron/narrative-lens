import csv
import hashlib
import importlib.util
import json
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "experiments/narrative_preservation/prepare_blind_pack.py"
SPEC = importlib.util.spec_from_file_location("blind_pack", SCRIPT)
blind_pack = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(blind_pack)


def _fixture(tmp_path: Path, splits=("Train", "Train")):
    repo = tmp_path / "repo"
    local = repo / "local" / "narrative"
    local.mkdir(parents=True)
    script_path = repo / "experiments/narrative_preservation/prepare_blind_pack.py"
    script_path.parent.mkdir(parents=True)
    script_path.touch()
    blind_pack.__file__ = str(script_path)
    input_path = local / "train_pairs.csv"
    with input_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["source_id", "split", "method", "original", "rewrite"])
        writer.writeheader()
        for i, split in enumerate(splits, 1):
            writer.writerow({"source_id": f"private-{i}", "split": split, "method": f"method-{i}",
                             "original": f"original text {i}", "rewrite": f"rewritten text {i}"})
    manifest = local / "manifest.json"
    manifest.write_text(json.dumps({"split": "Train", "sha256": hashlib.sha256(input_path.read_bytes()).hexdigest()}), encoding="utf-8")
    return repo, input_path, manifest


def test_blind_form_hides_source_and_method_and_is_seeded(tmp_path):
    repo, input_path, manifest = _fixture(tmp_path)
    output = repo / "local" / "review"
    review, key = blind_pack.prepare(input_path, manifest, output, seed=19)
    contents = review.read_text(encoding="utf-8-sig")
    assert "private-" not in contents and "method-" not in contents
    assert "prediction" not in contents.lower() and "label" not in contents.lower()
    review_again, _ = blind_pack.prepare(input_path, manifest, repo / "local" / "review-again", seed=19)
    assert review.read_bytes() == review_again.read_bytes()
    assert key.is_relative_to(repo / "local")


def test_mixed_split_fails_before_writing(tmp_path):
    repo, input_path, manifest = _fixture(tmp_path, ("Train", "Test"))
    output = repo / "local" / "review"
    try:
        blind_pack.prepare(input_path, manifest, output)
    except ValueError as exc:
        assert "Every row" in str(exc)
    else:
        raise AssertionError("mixed split should fail closed")
    assert not output.exists()


def test_nonlocal_input_and_bad_manifest_are_rejected(tmp_path):
    repo, input_path, manifest = _fixture(tmp_path)
    outside = tmp_path / "outside.csv"
    outside.write_text("private", encoding="utf-8")
    try:
        blind_pack.prepare(outside, manifest, repo / "local" / "review")
    except ValueError as exc:
        assert "inside repository local" in str(exc)
    else:
        raise AssertionError("outside input should fail")

    manifest.write_text(json.dumps({"split": "Dev", "sha256": blind_pack.sha256_file(input_path)}), encoding="utf-8")
    try:
        blind_pack.prepare(input_path, manifest, repo / "local" / "review")
    except ValueError as exc:
        assert "Train" in str(exc)
    else:
        raise AssertionError("non-Train manifest should fail")
