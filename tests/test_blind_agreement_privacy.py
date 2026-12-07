import importlib.util
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
path = ROOT / "artifacts" / "experiments" / "independent_evaluation" / "model2_blind_audit" / "compare_labels.py"
spec = importlib.util.spec_from_file_location("compare_labels", path)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_summary_omits_duplicate_group_identifiers(tmp_path, monkeypatch):
    mine = {
        "private-one": {"label": "L", "certainty": "high", "evidence": "private evidence"},
        "private-two": {"label": "R", "certainty": "low", "evidence": "private evidence"},
    }
    monkeypatch.setattr(module, "HERE", tmp_path)
    monkeypatch.setattr(module, "load_mine", lambda: mine)
    monkeypatch.setattr(module, "load_model2", lambda: {"private-one": "L", "private-two": "L"})
    monkeypatch.setattr(module, "text_duplicates", lambda: [["private-one", "private-two"]])

    module.main()

    summary = json.loads((tmp_path / "label_agreement_summary.json").read_text(encoding="utf-8"))
    assert summary["text_duplicate_group_count"] == 1
    assert "private" not in json.dumps(summary)
    assert "text_duplicate_groups" not in summary
    queue = (tmp_path / "human_review_queue.jsonl").read_text(encoding="utf-8")
    assert "private-two" in queue


def test_public_review_reports_omit_individual_identifiers():
    paths = [
        "WORK_LOG_MODEL1.md",
        "NEXT_STEPS_MODEL1.md",
        "RESEARCH_PROGRESS_MODEL1_HE.md",
        "artifacts/experiments/fixed_template_repair_20261130/FS_DEV_PROTOCOL.md",
    ]
    for path in paths:
        text = (ROOT / path).read_text(encoding="utf-8-sig")
        assert not re.search(r"(?<![A-Za-z0-9_-])[DEPX]\d{2,3}(?![A-Za-z0-9_-])", text), path
