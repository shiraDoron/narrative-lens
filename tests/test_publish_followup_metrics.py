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
