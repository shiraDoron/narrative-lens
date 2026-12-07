import csv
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


def test_comparison_handles_line_endings_without_reading_data(tmp_path, monkeypatch):
    source = tmp_path / "source"
    target = tmp_path / "integration"
    source.mkdir()
    target.mkdir()
    subprocess.run(["git", "init", "-q", str(source)], check=True)
    (source / "study.py").write_bytes(b"print(1)\r\n")
    (target / "study.py").write_bytes(b"\xef\xbb\xbfprint(1)\n")
    (source / "changed.py").write_text("one", encoding="utf-8")
    (target / "changed.py").write_text("two", encoding="utf-8")
    (source / "missing.py").write_text("local only", encoding="utf-8")
    (source / "records.jsonl").write_text("private", encoding="utf-8")
    (target / "records.jsonl").write_text("private", encoding="utf-8")
    read_bytes = Path.read_bytes

    def checked_read(path):
        assert path.suffix == ".py"
        return read_bytes(path)

    monkeypatch.setattr(Path, "read_bytes", checked_read)
    rows = {r["relative_path"]: r for r in module.inventory(source, target)}
    assert rows["study.py"]["integration_comparison"] == "utf8_bom_line_endings_only"
    assert rows["changed.py"]["integration_comparison"] == "different_content"
    assert rows["missing.py"]["integration_comparison"] == "absent_at_integration_path"
    assert rows["records.jsonl"]["integration_comparison"] == "not_compared_sensitive_or_test"


def test_restricted_inventory_paths_are_ignored_without_broad_data_exclusion(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / ".gitignore").write_text((ROOT / ".gitignore").read_text(encoding="utf-8"), encoding="utf-8")
    with (ROOT / "docs" / "privacy_path_inventory.csv").open(encoding="utf-8-sig", newline="") as handle:
        paths = [row["path"] for row in csv.DictReader(handle)]
    assert len(paths) == 23
    paths.extend([
        "artifacts/experiments/controlled_few_shot/baseline_features.json",
        "artifacts/experiments/controlled_few_shot/versions_metrics.json",
        "artifacts/experiments/controlled_few_shot/control_checks.json",
        "artifacts/experiments/controlled_few_shot/all_versions_key.json",
        "artifacts/experiments/controlled_few_shot/model2_all_versions_blind.csv",
        "artifacts/experiments/controlled_few_shot/model2_blind.csv",
        "artifacts/experiments/controlled_few_shot/model2_key.json",
        "artifacts/experiments/controlled_few_shot/rewrites.tsv",
        "artifacts/experiments/narrative_semantic_decomposition/advanced/llm_results.json",
        "artifacts/experiments/train_paired_sensitivity_20261129/extension75_results.json",
        "artifacts/experiments/train_paired_sensitivity_20261129/extension75_by_source.json",
        "artifacts/experiments/fixed_template_repair_20261130/fs209_results/absolute_ci.json",
        "artifacts/experiments/fixed_template_repair_20261130/fs209_results/corpus.jsonl",
        "artifacts/experiments/fixed_template_repair_20261130/fs209_results/manifest.json",
        "artifacts/experiments/fixed_template_repair_20261130/fs209_results/model2_blind.csv",
        "artifacts/experiments/fixed_template_repair_20261130/fs209_results/predictions.json.gz",
        "artifacts/experiments/fixed_template_repair_20261130/fs209_results/results.json",
        "artifacts/experiments/fixed_template_repair_20261130/fs209_results/review_key.json",
        "artifacts/experiments/fixed_template_repair_20261130/fs96_results/predictions.json.gz",
        "artifacts/experiments/fixed_template_repair_20261130/fs96_results/results.json",
        "artifacts/experiments/fixed_template_repair_20261130/fs96_results/results_v1.json",
        "artifacts/experiments/fixed_template_20261130/corpus.jsonl",
        "artifacts/experiments/fixed_template_20261130/extractions.jsonl",
        "artifacts/experiments/fixed_template_20261130/quality_train18.json",
        "artifacts/experiments/fixed_template_20261130/full_run/REVIEW_A.csv",
        "artifacts/experiments/fixed_template_20261130/full_run/REVIEW_B.csv",
        "artifacts/experiments/fixed_template_20261130/full_run/predictions.json.gz",
        "artifacts/experiments/fixed_template_20261130/full_run/results.json",
        "artifacts/experiments/fixed_template_20261130/full_run/review_key.json",
        "artifacts/experiments/fixed_template_repair_20261130/assistant_qwen_blind.csv",
        "artifacts/experiments/fixed_template_repair_20261130/assistant_qwen_key.json",
        "artifacts/experiments/fixed_template_repair_20261130/direct_repairs.json",
        "artifacts/experiments/fixed_template_repair_20261130/direct_classifiers.json",
        "artifacts/experiments/fixed_template_repair_20261130/direct_frozen_audit_v2.json",
        "artifacts/experiments/fixed_template_repair_20261130/numeric_trace.json",
        "artifacts/experiments/fixed_template_repair_20261130/direct20_source_map.json",
        "artifacts/experiments/fixed_template_repair_20261130/target_model2_blind.csv",
        "artifacts/experiments/fixed_template_repair_20261130/target_model2_key.json",
        "artifacts/experiments/fixed_template_repair_20261130/target_rewrites.tsv",
        "artifacts/experiments/fixed_template_repair_20261130/fs96_blind.csv",
        "artifacts/experiments/fixed_template_repair_20261130/fs96_review_key.json",
        "artifacts/experiments/fixed_template_repair_20261130/fs96_rewrites.jsonl",
        "artifacts/experiments/fixed_template_repair_20261130/fs96_new.tsv",
        "artifacts/experiments/fixed_template_repair_20261130/fs209_new.tsv",
        "artifacts/experiments/uniform_style_20261130/run01/COORDINATOR_KEY.json",
        "artifacts/experiments/uniform_style_20261130/run01/REVIEW_A.csv",
        "artifacts/experiments/uniform_style_20261130/run01/REVIEW_B.csv",
        "artifacts/experiments/uniform_style_20261130/run01/diagnostic_pairs.json",
        "artifacts/experiments/uniform_style_20261130/run01/embedding_sensitivity.json",
        "artifacts/experiments/uniform_style_20261130/run01/predictions.json.gz",
        "artifacts/experiments/uniform_style_20261130/run01/results.json",
        "artifacts/experiments/independent_evaluation/model2_blind_audit/blind_decisions_external_D001_D040.jsonl",
        "artifacts/experiments/independent_evaluation/model2_blind_audit/blind_decisions_crossed_X001_X012.jsonl",
        "artifacts/experiments/independent_evaluation/model2_blind_audit/human_review_queue.jsonl",
        "artifacts/experiments/research_method_20261129/COORDINATOR_KEY.csv",
        "artifacts/experiments/research_method_20261129/NARRATIVE_REVIEW_A.csv",
        "artifacts/experiments/research_method_20261129/NARRATIVE_REVIEW_B.csv",
        "artifacts/experiments/research_method_20261129/selection_results.json",
        "artifacts/experiments/research_method_20261129/style_candidate_results.json",
        "artifacts/experiments/research_method_20261129/style_candidates.json",
        "artifacts/experiments/research_method_20261129/train200_priority.json",
    ])

    check = subprocess.run(
        ["git", "-C", str(tmp_path), "check-ignore", "--no-index", "--stdin"],
        input=("\n".join(paths) + "\n").encode("utf-8"), capture_output=True, check=True,
    )
    assert set(check.stdout.decode("utf-8").splitlines()) == set(paths)
    assert subprocess.run(
        ["git", "-C", str(tmp_path), "check-ignore", "--no-index", "--",
         "data/raw/synthetic_fixture.csv", "artifacts/experiments/example/public_report.csv",
         "artifacts/experiments/controlled_few_shot/results.json"],
        capture_output=True,
    ).returncode == 1
