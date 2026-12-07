import importlib.util
import hashlib
import json
from pathlib import Path
import subprocess
import sys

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
        "mechanisms.py", "mechanism_results.json",
    }
    for name, expected in replacements.items():
        text = (ARCHIVE / name).read_text(encoding="utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
        assert hashlib.sha256(text.encode()).hexdigest() == expected
    result = json.loads((ARCHIVE / "external100_results.json").read_text(encoding="utf-8-sig"))
    selection = json.loads((ARCHIVE / "supplementary_selection.json").read_text(encoding="utf-8-sig"))
    assert "ai_decisions_by_author" not in result
    assert "by_author" not in selection
    mechanism = json.loads((ARCHIVE / "mechanism_results.json").read_text(encoding="utf-8-sig"))
    assert "corrected" not in mechanism
    assert "corrected_count" in mechanism


def test_author_diagnostic_publishers_omit_private_breakdowns(tmp_path):
    modules = {}
    for name in ("diagnose_author_label_structure", "diagnose_oof_failure"):
        path = ROOT / "experiments" / "neutralization" / f"{name}.py"
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        modules[name] = module
    panel = {
        "author_label_table": {"private-author": {"Left-wing": 2}},
        "author_single_label": {"private-author": "Left-wing"},
        "cramers_v": 0.5,
        "author_only_loao": {"folds": [{"held_out_authors": ["private-author"], "n_test": 2}]},
    }
    author_output = modules["diagnose_author_label_structure"].public_summary({
        "train": panel, "dev": panel, "note": "aggregate",
    })
    assert author_output["train"]["cramers_v"] == 0.5
    assert "private-author" not in json.dumps(author_output)
    assert "private-author" in json.dumps(panel)

    fold = {"fold": 0, "held_out_authors": ["private-author"], "train_authors": ["other-author"],
            "n_test": 2, "train_right_rate": 0.5, "test_right_rate": 0.5,
            "auc_within_fold": 0.75, "accuracy_at_0.5": 0.5,
            "majority_baseline_accuracy": 0.5, "prior_baseline_accuracy": 0.5,
            "p_quantiles_5_50_95": [0.1, 0.5, 0.9]}
    oof = modules["diagnose_oof_failure"]
    author_label = {"author_label_table": panel["author_label_table"], "cramers_v": 0.5}
    published = oof.public_summary({
        "train_author_label": author_label, "dev_author_label": author_label,
        "train_lpao": {"folds": [fold], "mean_within_fold_auc": 0.75},
    })
    assert published["train_lpao"]["mean_within_fold_auc"] == 0.75
    assert "private-author" not in json.dumps(published)
    assert "other-author" not in json.dumps(published)
    table = tmp_path / "folds.md"
    oof.write_fold_table(table, published["train_lpao"]["folds"])
    assert "private-author" not in table.read_text(encoding="utf-8")

    for path, publisher in (
        ("results/author_label_structure/structure.json", modules["diagnose_author_label_structure"].public_summary),
        ("results/oof_failure/oof_diagnosis.json", oof.public_summary),
    ):
        saved = json.loads((ROOT / path).read_text(encoding="utf-8-sig"))
        assert publisher(saved) == saved


def test_structural_and_v3_publishers_omit_author_panels(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "experiments" / "structural_shortcut"))
    monkeypatch.delitem(sys.modules, "common", raising=False)
    monkeypatch.delitem(sys.modules, "evaluate", raising=False)
    monkeypatch.delitem(sys.modules, "run", raising=False)
    path = ROOT / "experiments" / "structural_shortcut" / "audit.py"
    spec = importlib.util.spec_from_file_location("structural_audit_privacy", path)
    audit = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(audit)
    from experiments.neutralization.run_feature_noise_v3 import public_summary as v3_public

    report = {
        "author_label_counts": {"private-author": {}},
        "mixed_author": {"private-author": {}},
        "fields": {"claim": {"by_author": {"private-author": 1},
                             "mixed_by_label": {"private-author": 1}, "soft_score_gap": 0.1}},
    }
    filtered = audit.public_summary(report)
    assert filtered["fields"]["claim"]["soft_score_gap"] == 0.1
    assert "private-author" not in json.dumps(filtered)
    assert "private-author" in json.dumps(report)
    raw_v3 = {"train": {"arm": {"per_author_accuracy": {"private-author": 0.7}, "macro_f1": 0.5}}}
    filtered_v3 = v3_public(raw_v3)
    assert filtered_v3["train"]["arm"]["macro_f1"] == 0.5
    assert "private-author" not in json.dumps(filtered_v3)
    assert "private-author" in json.dumps(raw_v3)

    for path, publisher in (
        ("results/structural_shortcut/audit.json", audit.public_summary),
        ("results/feature_noise_v3/aggregate.json", v3_public),
    ):
        saved = json.loads((ROOT / path).read_text(encoding="utf-8-sig"))
        assert publisher(saved) == saved
    lpao = json.loads((ROOT / "results/evaluation_repro/lpao.json").read_text(encoding="utf-8-sig"))
    assert "mixed_author_panel" not in lpao
    for name in ("structural-mask-audit-v1", "structural-preservation-v1"):
        manifest = json.loads((ROOT / "results/structural_shortcut" / f"{name}.manifest.json").read_text(encoding="utf-8-sig"))
        for relative, expected in manifest["publication_replacements"]["sha256_utf8_lf"].items():
            text = (ROOT / relative).read_text(encoding="utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
            assert hashlib.sha256(text.encode()).hexdigest() == expected
