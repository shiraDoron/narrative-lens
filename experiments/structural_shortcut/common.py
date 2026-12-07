"""Shared paths and safe matched-cohort inputs for structural shortcut studies."""
import hashlib
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "experiments/template_structure"))
from evaluate import load_templates
from neutralization.data.loader import load_train_dev_pairs


def topic_digest(value):
    return hashlib.sha256(str(value).encode()).hexdigest()


def private_dir():
    path = ROOT / "local/structural_shortcut"
    path.mkdir(parents=True, exist_ok=True)
    return path


def inputs(derived, templates):
    pairs, _ = load_train_dev_pairs(derived / "cohort_train_dev.csv", derived / "corpus_train_dev.jsonl")
    train = [p for p in pairs if p.split == "train"]
    return train, pairs, load_templates(templates / "corpus.jsonl", pairs)

