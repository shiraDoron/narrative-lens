"""Publish aggregate metric rows with an explicit evaluation estimand."""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "results/evaluation_repro/lpao.json"
TARGET = ROOT / "results/metrics_registry.csv"
FIELDS = ("experiment_id", "method", "dataset", "protocol", "estimand", "metric", "value", "source")


def historical_metrics():
    archives = {
        "legacy-v1": ("artifacts/experiments/independent_evaluation/feature_noise_neutralization/results/train_loao_and_dev_results.json",
                      ("train_loao", "dev")),
        "legacy-v2": ("artifacts/experiments/independent_evaluation/feature_noise_neutralization/results/v2_train_loao_and_dev.json",
                      ("train_loao", "dev")),
        "integrated-v3": ("results/feature_noise_v3/aggregate.json", ("train_nested_outer", "dev_chosen")),
    }
    for experiment, (path, sections) in archives.items():
        data = json.loads((ROOT / path).read_text(encoding="utf-8-sig"))
        for section in sections:
            for name, result in data.get(section, {}).items():
                if not isinstance(result, dict):
                    continue
                protocol = ("historical_development" if section.startswith("dev") else
                            ("archived_nested_lpao" if experiment == "integrated-v3" else "historical_loao"))
                for metric in ("macro_f1", "auc", "roc_auc", "accuracy", "balanced_acc", "mcc", "brier"):
                    if metric in result and isinstance(result[metric], (int, float)):
                        yield experiment, name, "historical", protocol, "archived_summary", metric, result[metric], path


def matched_metrics(data):
    for name, result in data["methods"].items():
        protocol = "nested_lpao" if name.startswith("nested|") else "fixed_lpao"
        for panel, estimand in (("pooled", "mean_probability_per_source"), ("fold_rows_pool", "all_fold_rows")):
            for key, value in result[panel].items():
                yield "eval-lpao-v2", name, "matched_train_96", protocol, estimand, key, value, SOURCE.relative_to(ROOT)
        for aggregation in ("mean", "median"):
            yield ("eval-lpao-v2", name, "matched_train_96", protocol, f"{aggregation}_within_fold",
                   "auc", result[f"{aggregation}_fold_auc"], SOURCE.relative_to(ROOT))
    for name, result in data["known_author_probe"].items():
        for metric, value in result.items():
            yield ("eval-lpao-v2", name, "matched_train_96", "known_author_document_split", "pooled_documents",
                   metric, value, SOURCE.relative_to(ROOT))


def write_comparison(data):
    panel = []
    for name, m in data["methods"].items():
        raw, pooled = m["fold_rows_pool"], m["pooled"]
        rank = m.get("rank_fold_rows_pool_auc", "-")
        within = m.get("rank_mean_fold_auc", "-")
        lifts = [r["auc"] for r in m["fold_delta_vs_original"].values()]
        panel.append((name, raw["auc"], pooled["auc"], m["mean_fold_auc"], m["median_fold_auc"],
                      pooled["macro_f1"], pooled["accuracy"], pooled["balanced_accuracy"], pooled["mcc"],
                      pooled["brier"], rank, within, sum(v > 1e-12 for v in lifts)))
    output = [
        "# Matched Train LPAO comparison",
        "",
        "Rows use the same 24 outer folds. Fold-row pooling weights repeated sources by their fold count. "
        "Equal-source metrics give every source one probability. Rank columns include nested choices "
        "and supplemental fixed arms, excluding the individual V3 grid variants.",
        "",
        "| Method | AUC fold rows | AUC equal source | AUC fold mean | AUC fold median | F1 | Acc | BAcc | MCC | Brier | Rank fold rows | Rank fold mean | Folds above Original AUC |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for name, *values in sorted(panel, key=lambda row: (not isinstance(row[-3], int), -row[1], row[0])):
        cells = [name.replace("|", " / "), *(f"{v:.3f}" if isinstance(v, float) else str(v) for v in values)]
        output.append("| " + " | ".join(cells) + " |")
    path = SOURCE.parent / "comparison.md"
    path.write_text("\n".join(output) + "\n", encoding="utf-8")


def template_metrics():
    path = ROOT / "results/template_structure/aggregate.json"
    if not path.exists():
        return
    published = str(path.relative_to(ROOT).as_posix())
    data = json.loads(path.read_text(encoding="utf-8"))
    for method, panel in data["methods"].items():
        protocol = "nested_lpao" if method.startswith("nested|") else "fixed_or_frozen_lpao"
        for key, value in panel["pooled"].items():
            yield (data["experiment"], method, "matched_train_96", protocol,
                   "mean_probability_per_source", key, value, published)
        yield (data["experiment"], method, "matched_train_96", protocol,
               "mean_within_fold", "auc", panel["mean_fold_auc"], published)
    for arm, statuses in data["preservation"].items():
        for status, panel in statuses.items():
            for key, value in panel.items():
                yield (data["experiment"], arm, "matched_train_96", "frozen_predictions_preservation_panel",
                       status, key, value, published)


def structural_metrics():
    path = ROOT / "results/structural_shortcut"
    audit = path / "audit.json"
    if audit.exists():
        for arm, panel in json.loads(audit.read_text(encoding="utf-8"))["author_probe"].items():
            for metric, value in panel.items():
                yield ("structural-mask-audit-v1", arm, "matched_train_96", "known_author_document_split",
                       "pooled_documents", metric, value, audit.relative_to(ROOT).as_posix())
    neutral = path / "neutralization.json"
    if neutral.exists() and (path / "structural-neutralization-v1.manifest.json").exists():
        data = json.loads(neutral.read_text(encoding="utf-8"))
        for arm, panel in data["classification"].items():
            for metric, value in panel["pooled"].items():
                yield ("structural-neutralization-v1", arm, "matched_train_96", "fixed_or_frozen_lpao",
                       "mean_probability_per_source", metric, value, neutral.relative_to(ROOT).as_posix())
            yield ("structural-neutralization-v1", arm, "matched_train_96", "fixed_or_frozen_lpao",
                   "mean_within_fold", "auc", panel["mean_fold_auc"], neutral.relative_to(ROOT).as_posix())
        for arm, panel in data["mask_recovery"].items():
            for metric, value in panel["mean"].items():
                yield ("structural-neutralization-v1", arm, "matched_train_96", "mask_probe_lpao",
                       "mean_across_fields_and_folds", metric, value, neutral.relative_to(ROOT).as_posix())

    for extract in sorted(path.glob("extraction_*.json")):
        data = json.loads(extract.read_text(encoding="utf-8"))
        for arm, result in data["comparisons"].items():
            panel = dict(valid_pairs=result["valid_pairs"], exact_mask_agreement=result["exact_mask_agreement"],
                         changed_cells=sum(result["per_field_changes"].values()))
            for metric, value in panel.items():
                yield (data["experiment_id"], f"{extract.stem}|{arm}", "train_pilot", "paired_local_extraction",
                       "valid_paired_masks", metric, value, extract.relative_to(ROOT).as_posix())


def followup_metrics():
    path = ROOT / "results/semantic_audit/semantic_audit_aggregate.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    source = path.relative_to(ROOT).as_posix()
    yield ("EXP-SEM-001", "protector", "train_ai_spans_30", "ai_span_audit", "token_level",
           "f1", data["protector"]["f1"], source)
    yield ("EXP-SEM-001", "coverage_matched_random", "train_ai_spans_30", "ai_span_audit",
           "mean_over_random_masks", "f1", data["coverage_matched_random"]["f1"]["mean"], source)
    path = ROOT / "results/semantic_evidence_recheck_aggregate.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    source = path.relative_to(ROOT).as_posix()
    yield ("EXP-SEM-002-RECHECK", "protector", "train_ai_spans_30", "ai_span_audit", "token_level",
           "f1", data["protector_vs_narrative_evidence"]["f1"], source)
    yield ("EXP-SEM-002-RECHECK", "coverage_matched_random", "train_ai_spans_30", "ai_span_audit",
           "mean_over_random_masks", "f1", data["random_coverage_matched"]["f1"]["mean"], source)
    path = ROOT / "artifacts/experiments/narrative_semantic_decomposition/advanced/llm_synthetic_results.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    yield ("EXP-LLM-PILOT-002", "local_llm", "synthetic_6", "synthetic_controls", "correct_cases",
           "count", sum(x["expected"] == x["decision"] for x in data["results"]), path.relative_to(ROOT).as_posix())


def later_followup_metrics():
    path = ROOT / "results/workbook_reconciliation.json"
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    source = path.relative_to(ROOT).as_posix()
    for metric in ("agreement_rate", "cohen_kappa"):
        yield ("EXP-LBL-WORKBOOK-003", "AI_vs_prior_AI", "matched_106", "AI_label_agreement",
               "labels", metric, data["narrative"][metric], source)
    root = ROOT / "artifacts/experiments/narrative_semantic_decomposition/advanced"
    path = root / "protector_dev_results.json"
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    for arm, values in data["dev"].items():
        yield ("EXP-SEM-V2-DEV-004", arm, "development_43", "coverage_diagnostic",
               "texts", "abstained", values["current_abstained"], path.relative_to(ROOT).as_posix())
    path = root / "llm_historical_archive.json"
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    for arm, values in data["results"].items():
        for metric in ("macro_f1", "accuracy"):
            yield ("EXP-LLM-HISTORICAL-DEV-001", arm, "development_8", "historical_LLM_probe",
                   "sample", metric, values[metric], path.relative_to(ROOT).as_posix())
    path = root / "fixed_template_review_results.json"
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    for split, panel in data["results"].items():
        for status in ("empty", "literal_candidate", "needs_review"):
            total = sum(field.get(status, 0) for field in panel["field_cues"].values())
            yield ("EXP-FIXED-EVIDENCE-002", "ultra_fields", split, "literal_cue_screen",
                   "field_cells", status, total, path.relative_to(ROOT).as_posix())
    path = root / "fixed_codex_results.json"
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    for split, panel in data["results"].items():
        for metric, value in panel["qwen_codex_axis_agreement"].items():
            yield ("EXP-FIXED-CODEX-003", "AI_vs_AI", split, "paired_AI_axis_agreement",
                   "axis_judgments", metric, value, path.relative_to(ROOT).as_posix())


def model2_train_followup_metrics():
    root = ROOT / "artifacts/experiments/narrative_semantic_decomposition/advanced"
    path = root / "protector_train_diagnostic_results.json"
    if path.exists():
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        for metric, value in data["metrics"].items():
            yield (data["experiment_id"], "V2_original", "train_96", "wrapper_gate_diagnostic",
                   "aggregate_count", metric, value, path.relative_to(ROOT).as_posix())
    path = root / "fixed_codex_train_review_results.json"
    if path.exists():
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        for metric, value in data["field_support_counts"].items():
            yield (data["experiment_id"], "AI_review", "train_3", "qualitative_AI_field_review",
                   "field_cells", metric, value, path.relative_to(ROOT).as_posix())
    path = root / "llm_historical_fresh_replay_results.json"
    if path.exists():
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        arms = {"zero_shot", "few_shot", "original_and_semantic", "semantic_only", "neutralized"}
        if (data["status"] != "complete" or set(data["results"]) != arms
                or any(result["n"] != 8 for result in data["results"].values())):
            raise ValueError("Fresh replay is not complete")
        for arm, values in data["results"].items():
            for metric in ("macro_f1", "accuracy"):
                yield ("EXP-LLM-HISTORICAL-DEV-REPLAY-002", arm, "development_8",
                       "fresh_representation_LLM_replay", "sample", metric, values[metric],
                       path.relative_to(ROOT).as_posix())


def algorithm_selection_metrics():
    root = ROOT / "results/algorithm_selection"
    path = root / "fixed_codex_train_review_8_10.json"
    if not path.exists():
        return
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    source = path.relative_to(ROOT).as_posix()
    common = ("EXP-FIXED-CODEX-TRAIN-004B", "soft_and_ultra_renderings",
              "three_additional_train_sources", "prediction_blind_codex_ai_review", "judgment_count")
    for axis, state, metric in (("claim_omission", "changed", "claim_omission_changed"),
                                ("meaning_change", "changed", "meaning_change_changed"),
                                ("number_omission", "unchanged", "number_unchanged")):
        yield (*common, metric, data["axis_counts_by_both_renderings"][axis][state], source)
    for support, count in data["field_support_counts"].items():
        metric = "field_support_unsupported_or_wrong_role" if support == "unsupported_wrong_role" else f"field_support_{support}"
        yield (*common, metric, count, source)

    path = root / "combined_method_nested_fold_auc.json"
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    source = path.relative_to(ROOT).as_posix()
    for method, panel in data["classification"].items():
        for metric in ("macro_f1", "roc_auc", "accuracy", "brier"):
            yield ("EXP-ALG-COMBINED-001", method, "96_train_24_outer_LPAO",
                   "nested_inner_LPAO_train_only", "source_averaged_overlapping_OOF",
                   metric, panel[metric], source)
        yield ("EXP-ALG-COMBINED-001", method, "96_train_24_outer_LPAO",
               "nested_inner_LPAO_train_only", "mean_outer_fold", "mean_fold_auc",
               panel["mean_fold_auc"], source)
    for method, panel in data["mask_recovery"].items():
        yield ("EXP-ALG-COMBINED-001", f"mask_recovery|{method}", "96_train_24_outer_LPAO",
               "outer_LPAO_OOF", "macro_field_AUC_from_content_channel", "macro_field_auc",
               panel["macro_field_auc"], source)

    path = root / "combined_method_author_probe.json"
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    source = path.relative_to(ROOT).as_posix()
    for method, panel in data["author_recovery"].items():
        for metric in ("accuracy", "macro_f1"):
            yield ("EXP-ALG-AUTHOR-PROBE-001", method, "96_train_9_authors",
                   "5_fold_closed_set_train", "author_identity", metric, panel[metric], source)
    yield ("EXP-ALG-AUTHOR-PROBE-001", "explicit_mask_channel", "96_train",
           "direct_observation", "field_presence_reconstruction", "accuracy",
           data["explicit_mask_channel_recovery"]["accuracy"], source)

    path = root / "llm_combined_pilot.json"
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    source = path.relative_to(ROOT).as_posix()
    for method, panel in data["arms"].items():
        for metric in ("accuracy", "macro_f1"):
            yield ("EXP-LLM-COMBINED-001", method, "8_train_held_out_sources",
                   "single_outer_LPAO_fold_local_Qwen", "source_level", metric, panel[metric], source)
    counts = set(data["distinct_representation_hash_counts"].values())
    if len(counts) != 1:
        raise ValueError("Cannot publish one distinct-representation count for unequal arms")
    yield ("EXP-LLM-COMBINED-001", "all_arms", "8_train_held_out_sources",
           "prompt_input_hash_audit", "distinct_query_representation_count_per_arm", "unique_count",
           counts.pop(), source)


def paired75_metrics():
    path = ROOT / "artifacts/experiments/train_paired_sensitivity_20261129/extension75_aggregate.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    if data["experiment_id"] != "train-paired75-local" or data["n"] != 75:
        raise ValueError("Unexpected paired Train aggregate")
    source = path.relative_to(ROOT).as_posix()
    panels = (
        ("historical_train_75", "paired_automatic_screen", data["metrics"]),
        ("train_excluding_quarantine", "paired_automatic_screen_quarantine_sensitivity",
         data["quarantine_sensitivity"]["metrics"]),
    )
    for dataset, protocol, panel in panels:
        for metric in ("preservation", "substantial_style", "joint", "narrative_guard_bundle"):
            for method, key in (("Style", "style_pass"), ("Paraphrase", "paraphrase_pass")):
                yield ("train-paired75-local", method, dataset, protocol, "matched_sources",
                       f"{metric}_pass_count", panel[metric][key], source)


if __name__ == "__main__":
    source = json.loads(SOURCE.read_text(encoding="utf-8"))
    write_comparison(source)
    with TARGET.open("w", encoding="utf-8", newline="") as handle:
        rows = csv.writer(handle)
        rows.writerow(FIELDS)
        rows.writerows(matched_metrics(source))
        rows.writerows(historical_metrics())
        rows.writerows(template_metrics())
        rows.writerows(structural_metrics())
        rows.writerows(followup_metrics())
        rows.writerows(later_followup_metrics())
        rows.writerows(model2_train_followup_metrics())
        rows.writerows(paired75_metrics())
        rows.writerows(algorithm_selection_metrics())
