import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "build_registry", ROOT / "experiments" / "evaluation_repro" / "build_registry.py"
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_model2_catalog_is_included_without_guessing_metadata(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(module, "git", lambda *args: "")
    archive = tmp_path / "artifacts" / "experiments" / "narrative_semantic_decomposition"
    archive.mkdir(parents=True)
    (archive / "model2_archive_manifest.json").write_text(
        json.dumps({"experiments": {"EXP-ARCHIVE": {"code_sha256_utf8_lf": {"study.py": "hash"}}}}),
        encoding="utf-8",
    )
    rows = {r["id"]: r for r in module.inventory()}
    assert rows["EXP-ARCHIVE"]["code"].endswith("study.py")
    assert rows["EXP-ARCHIVE"]["git_commit"] == "ce50eeb"
    assert rows["EXP-ARCHIVE"]["status"] == "not_verified"
    assert rows["EXP-ARCHIVE"]["date"] == "unknown"
    assert "EXP-LBL-WORKBOOK-003" in rows
    assert "EXP-SEM-V2-DEV-004" in rows


def test_registry_rejects_duplicate_archive_ids(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(module, "git", lambda *args: "")
    archive = tmp_path / "artifacts" / "experiments" / "narrative_semantic_decomposition"
    archive.mkdir(parents=True)
    (archive / "model2_archive_manifest.json").write_text(
        json.dumps({"experiments": {"EXP-LBL-WORKBOOK-003": {"code_sha256_utf8_lf": {}}}}),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="Duplicate experiment identifiers"):
        module.inventory()
