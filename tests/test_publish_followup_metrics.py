import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "publish_metrics", ROOT / "experiments" / "evaluation_repro" / "publish_metrics.py"
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_followup_metrics_use_aggregate_only_files(tmp_path, monkeypatch):
    monkeypatch.setattr(module, "ROOT", tmp_path)
    audit = tmp_path / "results" / "semantic_audit" / "semantic_audit_aggregate.json"
    audit.parent.mkdir(parents=True)
    audit.write_text(json.dumps({
        "protector": {"f1": 0.6}, "coverage_matched_random": {"f1": {"mean": 0.5}}
    }), encoding="utf-8")
    recheck = tmp_path / "results" / "semantic_evidence_recheck_aggregate.json"
    recheck.write_text(json.dumps({
        "protector_vs_narrative_evidence": {"f1": 0.7},
        "random_coverage_matched": {"f1": {"mean": 0.4}}
    }), encoding="utf-8")
    synthetic = tmp_path / "artifacts" / "experiments" / "narrative_semantic_decomposition" / "advanced"
    synthetic.mkdir(parents=True)
    (synthetic / "llm_synthetic_results.json").write_text(json.dumps({"results": []}), encoding="utf-8")

    rows = list(module.followup_metrics())

    assert [row[6] for row in rows[:4]] == [0.6, 0.5, 0.7, 0.4]
    assert [row[7] for row in rows[:4]] == [
        "results/semantic_audit/semantic_audit_aggregate.json",
        "results/semantic_audit/semantic_audit_aggregate.json",
        "results/semantic_evidence_recheck_aggregate.json",
        "results/semantic_evidence_recheck_aggregate.json",
    ]


def test_paired75_metrics_keep_quarantine_sensitivity_separate(tmp_path, monkeypatch):
    monkeypatch.setattr(module, "ROOT", tmp_path)
    path = tmp_path / "artifacts" / "experiments" / "train_paired_sensitivity_20261129" / "extension75_aggregate.json"
    path.parent.mkdir(parents=True)
    metrics = {name: {"style_pass": 4, "paraphrase_pass": 3} for name in (
        "preservation", "substantial_style", "joint", "narrative_guard_bundle"
    )}
    path.write_text(json.dumps({
        "experiment_id": "train-paired75-local", "n": 75, "metrics": metrics,
        "quarantine_sensitivity": {"metrics": metrics},
    }), encoding="utf-8")

    rows = list(module.paired75_metrics())

    assert len(rows) == 16
    assert {row[2] for row in rows} == {"historical_train_75", "train_excluding_quarantine"}
    assert {row[3] for row in rows} == {
        "paired_automatic_screen", "paired_automatic_screen_quarantine_sensitivity",
    }
    assert all(row[7].endswith("extension75_aggregate.json") for row in rows)


def test_fresh_replay_metrics_are_distinct_from_historical(tmp_path, monkeypatch):
    monkeypatch.setattr(module, "ROOT", tmp_path)
    root = tmp_path / "artifacts" / "experiments" / "narrative_semantic_decomposition" / "advanced"
    root.mkdir(parents=True)
    path = root / "llm_historical_fresh_replay_results.json"
    arms = ("zero_shot", "few_shot", "original_and_semantic", "semantic_only", "neutralized")
    data = {"status": "complete", "results": {
        arm: {"macro_f1": 0.5, "accuracy": 0.625, "n": 8} for arm in arms
    }}
    path.write_text(json.dumps(data), encoding="utf-8")
    rows = list(module.model2_train_followup_metrics())
    assert len(rows) == 10
    assert {row[0] for row in rows} == {"EXP-LLM-HISTORICAL-DEV-REPLAY-002"}
    assert {row[4] for row in rows} == {"sample"}
    del data["results"]["semantic_only"]
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="not complete"):
        list(module.model2_train_followup_metrics())
    data["status"] = "partial"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="not complete"):
        list(module.model2_train_followup_metrics())
