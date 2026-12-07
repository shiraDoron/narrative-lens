import importlib.util
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "publish_paired75_aggregate", ROOT / "experiments" / "evaluation_repro" / "publish_paired75_aggregate.py"
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def _matched(holm=False):
    row = {key: 1 for key in module.MATCHED}
    row["author_delta"] = {"private author": 0.3}
    row["leave_one_author_out_delta_range"] = [-0.2, 0.4]
    if holm:
        row["holm_mcnemar_p"] = 0.5
    return row


def _source():
    patterns = {
        "guard_failure_counts": {"attribution": 2, "numbers": 1, "bidirectional_nli": 1},
        "narrative_failure_signatures": {"attribution+negation": 1},
        "joint_failure_reasons": {"preservation": 2},
        "narrative_pass_among_exact_copies": 3,
        "exact_copies": 4,
        "narrative_pass_among_noncopies": 5,
        "noncopies": 6,
    }
    return {
        "n": 75, "authors": 9, "input_sha256": {"private key": "private hash"},
        "metrics": {name: _matched() for name in module.METRICS},
        "error_patterns": {
            "Style": patterns, "Paraphrase": patterns,
            "narrative_flag_contrasts": {name: _matched(holm=True) for name in module.GUARDS},
        },
        "quarantine_sensitivity": {
            "n": 74, "excluded": ["private source id"],
            "metrics": {name: _matched() for name in module.METRICS},
        },
    }


def test_aggregate_removes_private_breakdowns_but_preserves_metrics():
    result = module.aggregate(_source())
    serialized = json.dumps(result)
    assert "private" not in serialized
    assert '"author_delta"' not in serialized
    assert "input_sha256" not in serialized
    assert result["metrics"]["joint"]["style_pass"] == 1
    assert result["quarantine_sensitivity"]["excluded_count"] == 1


def test_aggregate_rejects_unexpected_or_inconsistent_content():
    source = _source()
    source["error_patterns"]["Style"]["guard_failure_counts"] = {"private source id": 1}
    with pytest.raises(ValueError, match="Unexpected aggregate category"):
        module.aggregate(source)
    source = _source()
    source["quarantine_sensitivity"]["n"] = 75
    with pytest.raises(ValueError, match="Inconsistent quarantine"):
        module.aggregate(source)


def test_export_does_not_overwrite_existing_result(tmp_path, monkeypatch):
    source = tmp_path / "source.json"
    output = tmp_path / "result.json"
    source.write_text(json.dumps(_source()), encoding="utf-8")
    output.write_text("existing", encoding="utf-8")
    monkeypatch.setattr(sys, "argv", ["export", "--source", str(source), "--out", str(output)])

    with pytest.raises(FileExistsError):
        module.main()
    assert output.read_text(encoding="utf-8") == "existing"
