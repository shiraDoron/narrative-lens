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
            entry = row(id=f"artifact-{name}", name=name, date=date, git_commit=commit, code=path,
                        limits="Directory-level historical inventory; exact run metadata unverified. Date is Git provenance.")
            if name == "fixed_template_20261130":
                entry.update(results=f"{path}/ARCHIVE.md",
                             limits="Historical mixed-split run; archive summary limited to Train QC. No new reproduction.")
            rows.append(entry)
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
            code="artifacts/experiments/narrative_semantic_decomposition/advanced/experiment.py",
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
            status="partial", limits="At a02a38c the inspected workbook was blank; see later EXP-FIXED-EVIDENCE-002.",
            label_verification="No human validation"),
        row(id="EXP-FIXED-PAIR-001", name="Fixed Template paired preservation audit", date="2026-12-07",
            git_commit="a02a38c", git_tag="thesis/semantic-evidence-followup-v1",
            results="artifacts/experiments/narrative_semantic_decomposition/advanced/FOLLOWUP_20261207.md",
            status="partial", limits="At a02a38c no pair export was supplied; see later EXP-FIXED-PAIR-002 and EXP-FIXED-CODEX-003.",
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
        row(id="EXP-LLM-HISTORICAL-DEV-001", name="Local semantic LLM classification pilot",
            dataset="Historical Development", n="8", authors="4", split="Development pilot",
            model="Qwen2.5-0.5B-Instruct", status="exploratory", git_commit="5a5f735",
            git_tag="thesis/model2-historical-local-probe-v1",
            code="artifacts/experiments/narrative_semantic_decomposition/advanced/llm_historical_replay.py",
            results="artifacts/experiments/narrative_semantic_decomposition/advanced/llm_historical_archive.json",
            reproduction="Partial replay: 2 of 5 arms; see advanced/llm_historical_replay_checkpoint.json",
            limits="Previously indexed as LLM-SEMANTIC-DEV8-LOCAL. Historical loader may open Test; no human gold.",
            label_verification="Historical provisional labels"),
        row(id="EXP-LBL-WORKBOOK-003", name="AI workbook reconciliation", date="2026-12-07",
            git_commit="2f1f7c0", git_tag="thesis/model2-workbook-reconciliation-v1",
            code="experiments/neutralization/reconcile_labeling_workbook.py",
            results="results/workbook_reconciliation.json", n="106 labels / 40 pairs / 30 evidence texts",
            status="completed", limits="AI-vs-AI comparison; partial prior exposure; unmarked evidence unknown.",
            label_verification="AI only; human verification pending"),
        row(id="EXP-SEM-V2-DEV-004", name="Semantic Protector V2 coverage diagnostic", date="2026-12-07",
            git_commit="743ab7d", git_tag="thesis/model2-protector-v2-complete",
            code="artifacts/experiments/narrative_semantic_decomposition/advanced/protector_dev_pilot.py",
            results="artifacts/experiments/narrative_semantic_decomposition/advanced/protector_dev_results.json",
            n="43 Original + 43 Few-Shot; 30 AI evidence texts", split="historical Development / AI Train panel",
            status="completed", limits="V2 abstained on all Dev pairs; not evidence of selective protection.",
            label_verification="AI only; no human verification"),
        row(id="EXP-M2-NOISE-COMPONENTS-001", name="Historical noise component diagnostic",
            git_commit="f0bbeea", git_tag="thesis/model2-noise-component-archive-v1",
            code="experiments/neutralization/diagnose_noise_components.py",
            results="results/noise_component_audit/noise_component_audit.json",
            metrics="results/noise_component_audit/manifest.json",
            n="96", split="Train LOAO diagnostic", status="exploratory",
            limits="Label-aware margin diagnostic; no deployment or causal claim."),
        row(id="EXP-FIXED-EVIDENCE-002", name="Fixed Template field support screen",
            git_commit="0a720d7", git_tag="thesis/model2-fixed-template-review-v1",
            code="artifacts/experiments/narrative_semantic_decomposition/advanced/fixed_template_review.py",
            results="artifacts/experiments/narrative_semantic_decomposition/advanced/fixed_template_review_results.json",
            n="139 sources / 1807 field cells", split="96 Train / 43 Development", status="completed",
            limits="Literal candidates are not proof of semantic support; 1091 cells need review.",
            label_verification="Automated cues; human verification pending"),
        row(id="EXP-FIXED-PAIR-002", name="Local LLM Fixed Template preservation audit",
            git_commit="0a720d7", git_tag="thesis/model2-fixed-template-review-v1",
            code="artifacts/experiments/narrative_semantic_decomposition/advanced/fixed_template_review.py",
            results="artifacts/experiments/narrative_semantic_decomposition/advanced/fixed_template_review_results.json",
            n="8 sources / 16 rendered pairs", split="4 Train / 4 Development", model="Qwen2.5-3B Q4_K_M",
            params="temperature 0", seeds="20261207", status="exploratory",
            limits="Small sample; initial development streamed mixed archive outside approved split; final workflow prefiltered.",
            label_verification="AI only; human verification pending"),
        row(id="EXP-FIXED-CODEX-003", name="Qualitative AI Fixed Template review",
            git_commit="0a720d7", git_tag="thesis/model2-fixed-template-review-v1",
            code="artifacts/experiments/narrative_semantic_decomposition/advanced/fixed_workbook_data.py",
            results="artifacts/experiments/narrative_semantic_decomposition/advanced/fixed_codex_results.json",
            n="8 sources / 16 rendered pairs", split="4 Train / 4 Development", status="exploratory",
            limits="Partial prior exposure; not blind or human validated; same sample as EXP-FIXED-PAIR-002.",
            label_verification="Codex AI; human verification pending"),
        row(id="controlled-few-shot-local-20261130", name="Controlled Few-Shot Train pilot",
            date="unknown", dataset="Historical Train", n="8", authors="4", split="Train pilot",
            status="exploratory", limits="Local unpublished report; historical loader may read combined Test inputs.",
            label_verification="Self-review and AI review; no human verification",
            code="artifacts/experiments/controlled_few_shot/pilot.py",
            results="artifacts/experiments/controlled_few_shot/results.json"),
        row(id="controlled-feature-profile-train96", name="Controlled Few-Shot feature importance",
            dataset="Historical Train", n="96", split="Three author-grouped folds", status="exploratory",
            code="artifacts/experiments/controlled_few_shot/profile_run.py",
            results="artifacts/experiments/controlled_few_shot/importance.json",
            limits="Feature ablation and held-fold permutation; private text-keyed feature cache omitted; no new run."),
        row(id="narrative-guard-synthetic-20261129", name="Frozen narrative guard synthetic controls",
            dataset="Construction-defined synthetic controls", n="24 pairs", split="12 development / 12 assessment pairs",
            status="exploratory", code="artifacts/experiments/narrative_guard_audit_20261129/audit_guards.py",
            results="artifacts/experiments/narrative_guard_audit_20261129/guard_results.json",
            label_verification="Defined by construction; no human approval",
            limits="One assessment pair per axis and expected outcome; not an estimate on real articles."),
        row(id="narrative-anchor-synthetic-20261129", name="Synthetic anchor-locking pilot",
            dataset="Synthetic controls", n="4", split="Synthetic development",
            status="exploratory", code="artifacts/experiments/narrative_guard_audit_20261129/pilot_anchors.py",
            results="artifacts/experiments/narrative_guard_audit_20261129/anchor_scores.json",
            label_verification="Automatic screening; no human validation",
            limits="Small synthetic pilot; NLI-selected arm evaluated in-sample; exact anchors do not prove preservation."),
        row(id="narrative-guard-train8-20261129", name="Matched narrative guard Train pilot",
            dataset="Historical Train", n="8", split="Historical Train pilot", status="exploratory",
            code="artifacts/experiments/narrative_guard_audit_20261129/pilot_train8.py",
            results="artifacts/experiments/narrative_guard_audit_20261129/REPORT_HE.md",
            label_verification="Automatic screening; no human validation",
            limits="Small historical cohort; row-level source and rewrite outputs remain local; not reproduced."),
        row(id="fixed-direct-pilot-local", name="Direct rewrite four-source pilot",
            dataset="Historical Train", n="4", split="Train pilot", status="exploratory",
            code="artifacts/experiments/fixed_template_repair_20261130/direct_audit.py",
            results="artifacts/experiments/fixed_template_repair_20261130/direct_style.json",
            label_verification="AI and automatic checks; no human validation",
            limits="Qwen baseline shares judge model; revision used prior pilot errors; no independent confirmation."),
        row(id="fixed-direct20-pilot-local", name="Direct rewrite 20-source pilot",
            dataset="Historical Train", n="20", split="Train pilot", status="exploratory",
            code="local only: final_project/artifacts/experiments/fixed_template_repair_20261130/direct20.py",
            results="artifacts/experiments/fixed_template_repair_20261130/ARCHIVE.md",
            limits="Case-specific rewrite fragments remain local pending rights review; run not verified."),
        row(id="fixed-target20-local", name="Four direct target styles on 20 Train sources",
            dataset="Historical Train", n="20", split="Train pilot", status="exploratory",
            code="artifacts/experiments/fixed_template_repair_20261130/evaluate_targets.py",
            limits="Outputs and review cards are local; no new run or human verification."),
        row(id="fixed-fs-dev-local", name="Few-Shot prompt development comparison",
            dataset="Historical Train", n="8", authors="4", split="Train development subset", status="exploratory",
            code="local only: final_project/artifacts/experiments/fixed_template_repair_20261130/fs_dev_evaluate.py",
            results="artifacts/experiments/fixed_template_repair_20261130/fs_dev_historical_comparison.json",
            limits="Linked result covers historical A3 comparison only; source-derived quotations in code; not independent."),
        row(id="fixed-fs96-local", name="Few-Shot 96-source Train evaluation",
            dataset="Historical Train", n="96", split="Train held-author evaluation", status="exploratory",
            code="artifacts/experiments/fixed_template_repair_20261130/fs96_evaluate.py",
            results="artifacts/experiments/fixed_template_repair_20261130/fs96_cohort_comparison.json",
            limits="Linked result covers cohort style comparison only; human preservation unverified."),
        row(id="fixed-fs209-local", name="Historical Few-Shot 209-source holdout",
            dataset="Historical mixed corpus", n="209", split="96 Train / 43 Development / 70 historical Test",
            status="not_verified", code="artifacts/experiments/fixed_template_repair_20261130/fs209_evaluate.py",
            results="artifacts/experiments/fixed_template_repair_20261130/FS209_REPORT_HE.md",
            limits="Historical mixed-split script reads and evaluates Test; do not execute; run not reproduced."),
        row(id="fixed-model-repair-local", name="Local model repair development pilot",
            dataset="Historical Train", n="4", split="Train development", status="exploratory",
            code="artifacts/experiments/fixed_template_repair_20261130/model_repair.py",
            limits="Local raw outputs contain original and rewritten texts; do not rerun mixed loader."),
        row(id="method-hard-nli-synthetic", name="Hard narrative preservation controls",
            dataset="Construction-defined synthetic controls", n="24 pairs", split="Synthetic", status="exploratory",
            code="artifacts/experiments/research_method_20261129/hard_nli.py",
            results="artifacts/experiments/research_method_20261129/hard_results.json",
            label_verification="Defined by construction; no human validation",
            limits="Small adversarial set; cannot estimate performance on real articles."),
        row(id="method-foregrounding-synthetic", name="Narrative foregrounding probe",
            dataset="Construction-defined synthetic controls", n="6 pairs", split="Synthetic", status="exploratory",
            code="artifacts/experiments/research_method_20261129/foregrounding_probe.py",
            results="artifacts/experiments/research_method_20261129/foregrounding_results.json",
            label_verification="Atomic propositions defined by construction; prominence requires human ratings",
            limits="Six controlled pairs; not evidence of reader interpretation."),
        row(id="method-mixed-selection-train8", name="Mixed candidate selection Train pilot",
            dataset="Historical Train", n="8", split="Train pilot", status="exploratory",
            code="artifacts/experiments/research_method_20261129/pilot_selection.py",
            results="artifacts/experiments/research_method_20261129/REPORT_HE.md",
            limits="Joint automated measure is also selection criterion; no independent quality estimate."),
        row(id="method-qwen-candidates-train8", name="Three Qwen candidates per Train source",
            dataset="Historical Train", n="8", split="Train pilot", status="exploratory",
            model="Qwen2.5-0.5B-Instruct", seeds="7, 42, 123",
            code="artifacts/experiments/research_method_20261129/generate_candidates.py",
            results="artifacts/experiments/research_method_20261129/REPORT_HE.md",
            label_verification="Automatic screening; no human validation",
            limits="0/8 passed the joint automated gate; gate failure alone is not proof of narrative change."),
        row(id="method-train200-proposed", name="Train200 proposed matched experiment",
            dataset="Historical Train", n="200 proposed", split="Proposed Train author-disjoint folds", status="partial",
            code="artifacts/experiments/research_method_20261129/execute_train200.py",
            results="artifacts/experiments/research_method_20261129/REPORT_HE.md",
            label_verification="Requires independent human labels and rewrite QC",
            limits="Execution on 200 real verified sources was blocked; synthetic checks are not a completed experiment."),
        row(id="train200-calibration-local", name="Train200 review calibration preparation",
            dataset="Historical Train", n="45", authors="9", split="Train review calibration", status="partial",
            code="artifacts/experiments/train200_calibration_20261129/prepare_calibration.py",
            results="artifacts/experiments/train200_calibration_20261129/REPORT_HE.md",
            label_verification="Blank reviewer packets; no human labels created",
            limits="Private texts and review keys omitted; packet creation is not completed human validation."),
        row(id="method-opus-smoke-synthetic", name="OPUS-MT synthetic backtranslation smoke",
            dataset="Construction-defined synthetic controls", n="4", split="Synthetic development",
            status="exploratory", model="OPUS-MT en-fr and fr-en",
            code="artifacts/experiments/train200_calibration_20261129/smoke_backtranslation.py",
            results="artifacts/experiments/train200_calibration_20261129/BACKTRANSLATION_SMOKE.json",
            label_verification="Exact-string checks only; no human validation",
            limits="Four synthetic sources; exact anchor retention is not semantic preservation."),
        row(id="train-paired-pilot-local", name="Paired sensitivity on historical Train pilot",
            dataset="Historical Train", n="9", split="Train pilot", status="exploratory",
            code="artifacts/experiments/train_paired_sensitivity_20261129/analyze.py",
            results="artifacts/experiments/train_paired_sensitivity_20261129/REPORT_HE.md",
            limits="Includes separately reported quarantine sensitivity; automatic screens are not human validation."),
        row(id="train-paired75-local", name="Paired Style versus Paraphrase Train sensitivity",
            dataset="Historical Train", n="75", split="Train", status="exploratory",
            code="artifacts/experiments/train_paired_sensitivity_20261129/analyze_extension75.py",
            limits="Private split key and row-level results omitted; no human verification established."),
        row(id="controlled-v62-ai-audit", name="Controlled Few-Shot 62-pair AI audit",
            dataset="Historical Train pilot", n="62 pairs / 8 sources", split="Train", status="exploratory",
            results="local only: final_project/artifacts/experiments/independent_evaluation/controlled_v62_results_HE.md",
            label_verification="Single AI reviewer; no human validation",
            limits="Strict review occurred after exposure to the key and diff; not blind; case-level report stays local."),
        row(id="fixed-fs96-ai-audit", name="Few-Shot 96-pair AI audit",
            dataset="Historical Train", n="96 pairs", split="Train", status="exploratory",
            results="local only: final_project/artifacts/experiments/independent_evaluation/FS96_INDEPENDENT_REPORT_HE.md",
            label_verification="Single AI reviewer; no human validation",
            limits="Historical self-reported blinded review; evidence excerpts remain private."),
        row(id="fixed-fs209-ai-audit", name="Few-Shot 113 holdout-pair AI audit",
            dataset="Historical mixed holdout", n="113 pairs", split="43 Development / 70 historical Test",
            status="exploratory",
            results="local only: final_project/artifacts/experiments/independent_evaluation/FS209_H113_RESULTS_HE.md",
            label_verification="Single AI reviewer; no human validation",
            limits="Historical report describes Test use; underlying records and key not reopened; definition permits strength changes."),
        row(id="fixed-target80-ai-audit", name="Target-style 80-pair AI audit",
            dataset="Historical Train", n="80 pairs / 20 sources", split="Train", status="exploratory",
            results="local only: final_project/artifacts/experiments/independent_evaluation/target80_results_HE.md",
            label_verification="Single AI reviewer; no human validation",
            limits="Historical self-reported blinded review on 20 paired sources; source excerpts remain private."),
    ])
    archive = Path("artifacts/experiments/narrative_semantic_decomposition/model2_archive_manifest.json")
    if archive.exists():
        base = archive.parent
        for experiment_id, entry in json.loads(archive.read_text(encoding="utf-8"))["experiments"].items():
            code = next(iter(entry["code_sha256_utf8_lf"]), None)
            rows.append(row(
                id=experiment_id, name=experiment_id, git_commit="ce50eeb",
                git_tag="thesis/model2-semantic-archive-v1",
                code=(base / code).as_posix() if code else "unknown",
                results="MODEL2_SEMANTIC_CATALOG.md", metrics=archive.as_posix(),
                limits="Archive catalog; related existing entries may cover the same study. Exact code at ce50eeb.",
                label_verification="Historical provisional or AI labels; consult original report",
            ))
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("Duplicate experiment identifiers")
    return rows


if __name__ == "__main__":
    with Path("experiments/registry.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, FIELDS)
        writer.writeheader()
        writer.writerows(inventory())
