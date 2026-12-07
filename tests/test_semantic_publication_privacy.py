import importlib.util
import hashlib
import json
from pathlib import Path
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "artifacts" / "experiments" / "narrative_semantic_decomposition"


def load_module(name, monkeypatch):
    monkeypatch.syspath_prepend(str(ARCHIVE))
    spec = importlib.util.spec_from_file_location(name, ARCHIVE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_external_summary_keeps_author_distribution_local(tmp_path, monkeypatch):
    module = load_module("score100", monkeypatch)
    monkeypatch.setattr(module, "HERE", tmp_path)
    (tmp_path / "local").mkdir()

    module.write_summary({"n": 2}, {"private-author": {"L": 2}})

    public = (tmp_path / "external100_results.json").read_text(encoding="utf-8")
    private = (tmp_path / "local" / "external100_author_distribution.json").read_text(encoding="utf-8")
    assert "private-author" not in public
    assert json.loads(public) == {"n": 2}
    assert json.loads(private) == {"private-author": {"L": 2}}
    with pytest.raises(ValueError, match="must remain local"):
        module.write_summary({"ai_decisions_by_author": {}}, {})


def test_window_selection_keeps_author_distribution_local(tmp_path, monkeypatch):
    module = load_module("evidence_windows", monkeypatch)
    local = tmp_path / "local"
    local.mkdir()
    pool = tmp_path / "pool.jsonl"
    body = ("government should " + "word " * 30 + "\n\n") * 2
    rows = [
        {"id": str(i), "author": f"private-{i // 2}", "url": "example", "body": body}
        for i in range(4)
    ]
    pool.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    monkeypatch.setattr(module, "HERE", tmp_path)
    monkeypatch.setattr(module, "LOCAL", local)
    monkeypatch.setattr(module, "INPUT", pool)

    module.main()

    public = json.loads((tmp_path / "supplementary_selection.json").read_text(encoding="utf-8"))
    private = json.loads((local / "supplementary_selection_by_author.json").read_text(encoding="utf-8"))
    assert public["selected"] == 4
    assert "by_author" not in public
    assert "private" not in json.dumps(public)
    assert private == {"private-0": 2, "private-1": 2}


def test_local_semantic_outputs_are_ignored():
    paths = [
        "artifacts/experiments/narrative_semantic_decomposition/local/external100_author_distribution.json",
        "artifacts/experiments/narrative_semantic_decomposition/local/supplementary_selection_by_author.json",
    ]
    result = subprocess.run(
        ["git", "-C", str(ROOT), "check-ignore", "--no-index", "--stdin"],
        input=("\n".join(paths) + "\n").encode(),
        capture_output=True,
        check=True,
    )
    assert set(result.stdout.decode().splitlines()) == set(paths)


def test_archived_publication_replacements_match_manifest():
    manifest = json.loads((ARCHIVE / "model2_archive_manifest.json").read_text(encoding="utf-8-sig"))
    replacements = manifest["publication_replacements"]["sha256_utf8_lf"]
    assert set(replacements) == {
        "score100.py", "evidence_windows.py", "external100_results.json", "supplementary_selection.json",
    }
    for name, expected in replacements.items():
        text = (ARCHIVE / name).read_text(encoding="utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
        assert hashlib.sha256(text.encode()).hexdigest() == expected
    result = json.loads((ARCHIVE / "external100_results.json").read_text(encoding="utf-8-sig"))
    selection = json.loads((ARCHIVE / "supplementary_selection.json").read_text(encoding="utf-8-sig"))
    assert "ai_decisions_by_author" not in result
    assert "by_author" not in selection
