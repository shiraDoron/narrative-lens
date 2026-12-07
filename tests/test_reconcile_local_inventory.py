import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "reconcile_local_inventory", ROOT / "experiments" / "evaluation_repro" / "reconcile_local_inventory.py"
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_reconcile_joins_review_without_reading_source(tmp_path):
    source = tmp_path / "test.json"
    source.write_bytes(b"not valid JSON, never parsed")
    snapshot = [{"source_worktree": "source", "relative_path": source.name, "category": "test_named_uninspected",
                 "integration_comparison": "not_compared_sensitive_or_test", "sha256": "unknown"}]
    review = [{"source_worktree": "source", "relative_path": source.name, "content_reviewed": "metadata_only",
               "disposition": "local_only", "duplicate_or_destination": "unknown", "experiment_id": "unknown",
               "reason": "Not opened"}]
    rows = module.reconcile(snapshot, review, {"source": tmp_path}, {"source": {source.name: "??"}})
    assert rows[0]["present_now"] == "yes"
    assert rows[0]["reviewed"] == "metadata_only"
    assert rows[0]["disposition"] == "local_only"


def test_reconcile_rejects_review_not_in_snapshot(tmp_path):
    review = [{"source_worktree": "source", "relative_path": "unknown"}]
    with pytest.raises(ValueError, match="absent"):
        module.reconcile([], review, {"source": tmp_path}, {"source": {}})
