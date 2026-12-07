"""Inventory historical provenance without reading or copying corpus contents."""
import csv
import json
import re
import subprocess
from pathlib import Path

BASE = "d03914be316e315c82df770121e079e88bd8355f"
REFS = (BASE, "ce50eeb", "e582453")
FIELDS = ("id", "name", "date", "question", "hypothesis", "algorithm", "dataset", "n", "authors",
          "split", "model", "prompt", "params", "seeds", "git_commit", "code", "results", "metrics",
          "conclusion", "limits", "status", "reproduction", "label_verification", "evaluation_protocol", "git_tag")


def git(*args: str) -> str:
    return subprocess.check_output(("git", *args), text=True, encoding="utf-8").strip()


def row(**known: str) -> dict[str, str]:
    return dict.fromkeys(FIELDS, "unknown") | {"status": "not_verified"} | known


def inventory() -> list[dict[str, str]]:
    rows = []
    seen = set()
    root = "artifacts/experiments"
    for ref in REFS:
        for path in git("ls-tree", "-d", "--name-only", ref, f"{root}/").splitlines():
            if path in seen:
                continue
            seen.add(path)
            commit, date = git("log", "-1", "--format=%H %cs", ref, "--", path).split()
            name = path.rsplit("/", 1)[-1]
            rows.append(row(id=f"artifact-{name}", name=name, date=date, git_commit=commit, code=path,
                            limits="Directory-level historical inventory; exact run metadata unverified. Date is Git provenance."))
    seen_results: set[str] = set()
    result_pattern = re.compile(r"(?:^|[_.-])(?:results|metrics|aggregate|summary)(?:[_.-]|$)", re.I)
    for ref in REFS:
        paths = git("ls-tree", "-r", "--name-only", ref, root + "/").splitlines()
        for path in paths:
            name = Path(path).name
            if path in seen_results or not name.endswith(".json") or not result_pattern.search(name):
                continue
            seen_results.add(path)
            commit, date = git("log", "-1", "--format=%H %cs", ref, "--", path).split()
            relative = path.removeprefix(root + "/")
            rows.append(row(id="result-" + relative, name=relative, date=date, git_commit=commit, results=path,
                            limits="Tracked aggregate artifact indexed by filename; review exact scope before comparison."))
    for ref, parent in ((BASE, "experiments"), (BASE, "results")):
        for path in git("ls-tree", "-d", "--name-only", ref, parent + "/").splitlines():
            commit, date = git("log", "-1", "--format=%H %cs", ref, "--", path).split()
            rows.append(row(id="tracked-" + path.replace("/", "-"), name=path, date=date, git_commit=commit,
                            **({"results": path} if parent == "results" else {"code": path})))
    notebook = git("show", f"{BASE}:EXPERIMENTS.md")
    for num, name in re.findall(r"^## (\d+)\. (.+)$", notebook, re.M):
        rows.append(row(id=f"notebook-{num}", name=name, git_commit=BASE, results=f"EXPERIMENTS.md section {num}",
                        status={"14": "partial", "22": "failed", "24": "exploratory",
                                "25": "partial"}.get(num, "not_verified"),
                        limits="Notebook citation; methods and metrics may have different estimands."))
    rows.extend([
        row(id="style-remix-official", name="Official StyleRemix free pilot", git_commit="0d8670c",
            date=git("show", "-s", "--format=%cs", "0d8670c"),
            status="failed", limits="GPU allocation failure; generation outcome unverified",
            code="artifacts/experiments/styleremix_20261122"),
        row(id="feature-noise-v1", name="Feature Noise V1", git_commit="2f26588",
            date=git("show", "-s", "--format=%cs", "2f26588"), dataset="Historical paired cohort",
            n="96 / 43", authors="9 / 4", split="Train LOAO / historical Development", model="TF-IDF + logistic regression",
            seeds="7 (baseline)", code="artifacts/experiments/independent_evaluation/feature_noise_neutralization/run_experiment.py",
            results="artifacts/experiments/independent_evaluation/feature_noise_neutralization/results/train_loao_and_dev_results.json",
            status="completed", limits="Train-selected historical setting; separate from matched LPAO replay."),
        row(id="feature-noise-v2", name="Feature Noise V2", git_commit="3357e55",
            date=git("show", "-s", "--format=%cs", "3357e55"), dataset="Historical paired cohort",
            n="96 / 43", authors="9 / 4", split="Train LOAO / historical Development", model="TF-IDF + logistic regression",
            seeds="11,22,33,44,55 (random controls)", code="artifacts/experiments/independent_evaluation/feature_noise_neutralization/run_v2_experiment.py",
            results="artifacts/experiments/independent_evaluation/feature_noise_neutralization/results/v2_train_loao_and_dev.json",
            status="completed", limits="Historical LOAO family selection; provisional cohort labels."),
        row(id="independent-audit-labeler", name="Independent labeler calibration", git_commit="0699e49",
            date=git("show", "-s", "--format=%cs", "0699e49"),
            status="failed", limits="Calibration failure, no human verification.",
            code="artifacts/experiments/narrative_semantic_decomposition/alternate_labeler.py",
            results="artifacts/experiments/narrative_semantic_decomposition/alternate_label_controls.json"),
        row(id="few-shot-gain-audit", name="Few-Shot gain audit", git_commit="7569e09",
            date=git("show", "-s", "--format=%cs", "7569e09"),
            status="exploratory", limits="Historical gain audit; separated from the nested protocol.",
            results="artifacts/experiments/independent_evaluation/validity_audit/few_shot_gain/few_shot_gain_results.json"),
        row(id="semantic-loao", name="Few-Shot + Semantic", git_commit="ce50eeb",
            dataset="Historical 96 Train / 43 Development", n="96 / 43", split="LOAO / historical author holdout",
            model="TF-IDF + logistic regression", metrics="Train Macro-F1 0.310; Development 0.639",
            results="artifacts/experiments/narrative_semantic_decomposition/advanced/results.json", status="exploratory",
            limits="Development improvement accompanied by worse LOAO; no final generalization claim."),
        row(id="integrated-v3", name="Feature Noise V3 integrated", git_commit="fafdfb5",
            date=git("show", "-s", "--format=%cs", "fafdfb5"),
            dataset="Historical matched Train / Development", n="96 / 43", split="Nested LPAO / historical Development",
            model="TF-IDF + logistic regression", seeds="7", code="experiments/neutralization/run_feature_noise_v3.py",
            results="results/feature_noise_v3/aggregate.json", status="completed",
            limits="Author and label confounding; overlapping folds."),
        row(id="eval-lpao-v2", name="Matched evaluation and author invariance", git_commit="2521912",
            dataset="Historical matched Train", n="96", authors="9", split="Nested / fixed LPAO + known-author probe",
            model="TF-IDF or surface features + logistic regression", seeds="7", code="experiments/evaluation_repro/run.py",
            results="results/evaluation_repro/lpao.json", status="reproduced",
            reproduction="docs/reproducibility.md", metrics="results/metrics_registry.csv",
            label_verification="Historical provisional labels; no new human verification"),
    ])
    template_result = Path("results/template_structure/aggregate.json")
    if template_result.exists():
        rows.append(row(id="fixed-template-structure-v1", name="Fixed Template content and structure",
                        date="2026-12-06", git_commit="043486c", dataset="Matched historical Train",
                        n="96", authors="9", split="24 LPAO with nested C selection for new arms",
                        model="TF-IDF unigrams/bigrams and balanced logistic regression",
                        algorithm="template controls and evidence-backed representation v1",
                        params="experiments/template_structure/config.json", seeds="7",
                        prompt="results/template_structure/manifest_and_audit.json",
                        code="experiments/template_structure/evaluate.py", results=str(template_result.as_posix()),
                        metrics="results/metrics_registry.csv", status="completed",
                        reproduction="docs/template_structure.md",
                        label_verification="Historical provisional labels; 18 AI-audited sources per arm",
                        limits="No full preservation passes; no human preservation certification."))
    structural = Path("results/structural_shortcut")
    for manifest in sorted(structural.glob("*.manifest.json")):
        m = json.loads(manifest.read_text(encoding="utf-8"))
        rows.append(row(id=m["experiment_id"], name=m["experiment_id"], date=m["date"],
                        git_commit=m["base_commit"] + " + code SHA-256 in manifest",
                        dataset=m["dataset"], params=m["configuration"], code=m["code"],
                        results="; ".join((structural / n).as_posix() for n in m["metrics"]),
                        metrics=manifest.as_posix(), status="completed", limits=m["limits"],
                        reproduction="docs/structural_shortcut.md", label_verification="Provisional labels"))
    rows.extend([
        row(id="EXP-ORC-001", name="Label-aware oracle diagnostic", date="2026-12-06",
            git_commit="c93e8cf", git_tag="thesis/oracle-diagnostic-v1", n="96 / 43", authors="9 / 4",
            split="Train LOAO / historical Development", evaluation_protocol="Label-aware diagnostic; not deployable",
            code="experiments/neutralization/diagnose_oracle_neutralization.py",
            results="results/oracle_diagnostic/oracle.json", status="completed",
            limits="Oracle uses true labels; no causal or generalization conclusion.",
            label_verification="Historical provisional labels"),
        row(id="EXP-SEM-001", name="Blind semantic mask audit", date="2026-12-06",
            git_commit="c93e8cf", git_tag="thesis/oracle-diagnostic-v1", n="30",
            split="Train", evaluation_protocol="AI span review versus coverage-matched random",
            code="experiments/neutralization/semantic_audit_evaluate.py",
            results="results/semantic_audit/semantic_audit_metrics.json", status="completed",
            limits="Partial prior exposure; AI spans are not human gold.",
            label_verification="AI only; human validation pending"),
        row(id="EXP-SEM-002-RECHECK", name="Semantic mask recheck", date="2026-12-06",
            git_commit="efffe90", git_tag="thesis/ai-review-v1", n="30",
            split="Train", code="experiments/neutralization/semantic_evidence_recheck.py",
            results="results/semantic_evidence_recheck.json", status="completed",
            limits="Annotations incomplete and not available in the workbook inspected on 2026-12-07.",
            label_verification="AI only; human validation pending"),
        row(id="EXP-LBL-002", name="AI label comparison", date="2026-12-06",
            git_commit="efffe90", git_tag="thesis/ai-review-v1", n="106",
            split="External candidate texts", code="experiments/neutralization/ai_review_compare.py",
            results="results/ai_review_comparison.json", status="completed",
            limits="AI label mapping assumed; no classifier evaluation.",
            label_verification="AI only; human validation pending"),
        row(id="EXP-FIXED-EVIDENCE-001", name="Evidence workbook feasibility", date="2026-12-07",
            git_commit="a02a38c", git_tag="thesis/semantic-evidence-followup-v1", n="30",
            code="experiments/neutralization/build_human_labeling_workbook.py",
            results="artifacts/experiments/narrative_semantic_decomposition/advanced/FOLLOWUP_20261207.md",
            status="partial", limits="Evidence columns empty in inspected workbook; no field-level support verdict.",
            label_verification="No human validation"),
        row(id="EXP-FIXED-PAIR-001", name="Fixed Template paired preservation audit", date="2026-12-07",
            git_commit="a02a38c", git_tag="thesis/semantic-evidence-followup-v1",
            results="artifacts/experiments/narrative_semantic_decomposition/advanced/FOLLOWUP_20261207.md",
            status="partial", limits="Train/Dev-only Original/Soft/Ultra export not supplied; no audit performed.",
            label_verification="No human validation"),
        row(id="EXP-SEM-V2-003", name="Semantic Protector V2 interface checks", date="2026-12-07",
            git_commit="a02a38c", git_tag="thesis/semantic-evidence-followup-v1",
            code="artifacts/experiments/narrative_semantic_decomposition/advanced/evidence_v2.py",
            results="artifacts/experiments/narrative_semantic_decomposition/advanced/FOLLOWUP_20261207.md",
            status="completed", limits="Synthetic mechanics only; real-data masks not regenerated.",
            label_verification="Not applicable: synthetic controls"),
        row(id="EXP-LLM-PILOT-002", name="Local LLM synthetic preservation controls", date="2026-12-07",
            git_commit="a02a38c", git_tag="thesis/semantic-evidence-followup-v1", n="6",
            dataset="Synthetic controls", split="No corpus", model="Qwen2.5-3B GGUF",
            code="artifacts/experiments/narrative_semantic_decomposition/advanced/llm_synthetic_pilot.py",
            results="artifacts/experiments/narrative_semantic_decomposition/advanced/llm_synthetic_results.json",
            params="temperature 0", seeds="20261207", metrics="6/6 synthetic controls; repeated identically",
            status="completed", limits="No real-data or human validation.",
            label_verification="Not applicable: synthetic controls"),
        row(id="LLM-SEMANTIC-DEV8-LOCAL", name="Local semantic LLM classification pilot",
            dataset="Historical Development", n="8", authors="4", split="Development pilot",
            model="Qwen2.5-0.5B-Instruct", status="exploratory",
            code="artifacts/experiments/narrative_semantic_decomposition/advanced/llm.py",
            results="local only: final_project/artifacts/experiments/narrative_semantic_decomposition/advanced/llm_results.json",
            limits="Archived loader may open Test; do not run while Test is closed. No human gold.",
            label_verification="Historical provisional labels"),
        row(id="controlled-few-shot-local-20261130", name="Controlled Few-Shot Train pilot",
            date="unknown", dataset="Historical Train", n="8", authors="4", split="Train pilot",
            status="exploratory", limits="Local unpublished report; file-level publication review pending.",
            label_verification="Self-review and AI review; no human verification",
            code="artifacts/experiments/controlled_few_shot/PROTOCOL.md",
            results="local only: final_project/artifacts/experiments/controlled_few_shot/REPORT_HE.md"),
    ])
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Duplicate experiment identifiers")
    return rows


if __name__ == "__main__":
    with Path("experiments/registry.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, FIELDS)
        writer.writeheader()
        writer.writerows(inventory())
