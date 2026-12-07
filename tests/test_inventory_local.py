import importlib.util
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "inventory_local", ROOT / "experiments" / "evaluation_repro" / "inventory_local.py"
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def test_inventory_excludes_data_and_test_contents(tmp_path, monkeypatch):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / "study.py").write_text("value = 1", encoding="utf-8")
    (tmp_path / "corpus.jsonl").write_text("synthetic", encoding="utf-8")
    (tmp_path / "test_holdout.json").write_text("synthetic", encoding="utf-8")
    read_bytes = Path.read_bytes

    def checked_read(path):
        assert path.name == "study.py"
        return read_bytes(path)

    monkeypatch.setattr(Path, "read_bytes", checked_read)
    rows = {r["relative_path"]: r for r in module.inventory(tmp_path)}
    assert rows["study.py"]["sha256"] != "unknown"
    assert rows["corpus.jsonl"]["sha256"] == "unknown"
    assert rows["test_holdout.json"]["category"] == "test_named_uninspected"
    assert rows["test_holdout.json"]["sha256"] == "unknown"
