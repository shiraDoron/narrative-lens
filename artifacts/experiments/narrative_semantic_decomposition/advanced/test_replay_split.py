import hashlib
import json

import pytest

from llm_historical_replay import load_split
from prepare_replay_split import prepare


def test_split_loader_checks_hash_and_split(tmp_path):
    path = tmp_path / "train.jsonl"
    row = {"id": "a", "split": "train", "author": "x", "label": "Left-wing", "original": "Example."}
    path.write_text(json.dumps(row) + "\n", encoding="utf-8")
    manifest = {"split_sha256": {"train": hashlib.sha256(path.read_bytes()).hexdigest()}, "counts": {"train": 1}}
    assert load_split(path, "train", manifest)[0]["text"]["Original"] == "Example."
    row["split"] = "val"
    path.write_text(json.dumps(row) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="fingerprint"):
        load_split(path, "train", manifest)
    manifest["split_sha256"]["train"] = hashlib.sha256(path.read_bytes()).hexdigest()
    with pytest.raises(ValueError, match="Unexpected row"):
        load_split(path, "train", manifest)


def test_preparation_refuses_unrecognized_handoff(tmp_path):
    cohort, corpus = tmp_path / "cohort", tmp_path / "corpus"
    cohort.write_text("fake", encoding="utf-8")
    corpus.write_text("fake", encoding="utf-8")
    with pytest.raises(ValueError, match="previously verified"):
        prepare(cohort, corpus, tmp_path / "out")
    assert not (tmp_path / "out").exists()
