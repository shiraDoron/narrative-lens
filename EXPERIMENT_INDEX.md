# Experiment index

## Closure review remainder — 2026-12-07

The review from integration commit `238cf8a` is recorded in
[the closure remainder](docs/closure_remainder_20261207.md). The 169 artifacts
remaining from the earlier 189-item group are not uniquely identifiable from
the current manifests; they remain uncleared. This pass ran no experiments and
adds no metrics. Do not infer reproducibility from a code or aggregate pointer:
see the explicit evidence levels and blockers in the closure note.

## Integration update — 2026-12-07

The registry now has 267 unique entries, including the later workbook and V2
diagnostics and the 12 entries in the [Model 2 archive catalog](MODEL2_SEMANTIC_CATALOG.md).
These catalog IDs may overlap conceptually with earlier registry entries;
they are preserved separately pending run-level reconciliation. Most entries remain
directory- or notebook-level and are **not verified individual runs**; unknown
metadata are marked `unknown`. A local-only path in a row is a pointer, not a
claim that the underlying report was published. See [integration status](docs/integration_report.md)
and [local inventory](docs/local_uncommitted_manifest.csv).

The [AI-labelled workbook](SEMANTIC_AUDIT_HE.md) has 94 marked evidence rows,
while the separate blank human-labelling workbook has none. Neither provides
field-to-evidence support adjudication. The AI workbook was located during the
integration; the pair sheet remained empty at that inspection. These AI marks are
not human labels. The [subsequent reconciliation](MODEL2_WORKBOOK_RECONCILIATION.md)
compared 106 AI labels and 40 Original/Few-Shot pairs; it did not audit
Original/Soft/Ultra Fixed Template pairs or establish extractor bias. A
[later Fixed Template review](artifacts/experiments/narrative_semantic_decomposition/advanced/FIXED_TEMPLATE_REVIEW.md)
used separate Train/Dev exports, populated 278 local workbook pair rows and
performed AI qualitative review on 16 rows from eight sources. Human review
and field-level adjudication remain pending.

The machine-readable inventory is [experiments/registry.csv](experiments/registry.csv).
The [final status](FINAL_RESEARCH_STATUS_HE.md) records remaining unknown fields
and the partial LLM replay. In the current registry, 149 rows have unknown code
and 62 have unknown results. The original 243-entry snapshot had 210 entries
unverified at run level; adding archive records does not verify those runs.
Since `6f3683e`, 24 separately identified archive records were added: 20 have
a known code path and 21 have a known result or local-only result pointer. One
existing record gained a result pointer and no existing record gained a code
path. Pointers to local material do not imply publication or reproducibility.
It combines numbered lab-notebook sections, tracked experiment directories, and identifiable aggregate artifacts from
integration d03914b and the model branches at ce50eeb and e582453. A directory
entry identifies an archive, which may contain multiple runs. Only explicitly
audited entries have run-level metadata. Unknown fields and unverified artifacts
are retained as such. See the original [lab notebook](EXPERIMENTS.md).

| Comparison set | Cohort and estimand | Appropriate comparison |
| --- | --- | --- |
| Current matched cohort | 96 Train texts, nine authors, 24 eligible author pairs | Compare identical held-out source/fold predictions. Separate fixed arms from nested choices. |
| Integrated V3 | Same Train cohort and nested folds, plus historical Development | Match Train family settings; keep historical Development in its own panel. |
| Earlier semantic and noise experiments | Train LOAO and historical Development | Descriptive historical context; different held-out units and tuning. |
| Style pilots and rewriting QC | Historical controlled subsets or paired preservation tasks | Compare within the recorded pilot; no substitution for LPAO. |
| Early topic, entity and author generalization experiments | Earlier corpus/model and varied splits | Use the archived notebooks and reports for each protocol. |
| External candidate and blind-audit work | Proposed labels, model agreement and occasional human review are distinct | Keep audit agreement separate from classification evidence. |

- [Methodology](docs/methodology.md)
- [Reproducibility](docs/reproducibility.md)
- [Dataset versions](docs/dataset_versions.md)
- [Model versions](docs/model_versions.md)
- [Timeline](docs/research_timeline.md)

- [Matched LPAO results](results/evaluation_repro/comparison.md)
- [Hebrew research report](results/evaluation_repro/REPORT_HE.md)
- [Metric registry](results/metrics_registry.csv)

## Fixed Template follow-up

The experiment fixed-template-structure-v1 has a separate [report](results/template_structure/REPORT_HE.md),
[aggregate metrics](results/template_structure/aggregate.json) and [manifest](results/template_structure/manifest_and_audit.json).
Only the 96 matched Train sources and the 24 existing author-pair folds are used.
The configuration and checksums are available for [reproduction](docs/template_structure.md).

## Structural Shortcut Bias follow-up

| Experiment ID | Result | Manifest |
| --- | --- | --- |
| structural-mask-audit-v1 | [Field and author audit](results/structural_shortcut/FIELDS_HE.md) | [Manifest](results/structural_shortcut/structural-mask-audit-v1.manifest.json) |
| structural-preservation-v1 | [Preservation and annotation export](results/structural_shortcut/PRESERVATION_HE.md) | [Manifest](results/structural_shortcut/structural-preservation-v1.manifest.json) |

| structural-neutralization-v1 | [Classification and mask recovery](results/structural_shortcut/NEUTRALIZATION_HE.md) | [Manifest](results/structural_shortcut/structural-neutralization-v1.manifest.json) |

| structural-extractor-stability-v1 | [Paired extractor pilot](results/structural_shortcut/EXTRACTOR_HE.md) | [Manifest](results/structural_shortcut/structural-extractor-stability-v1.manifest.json) |

See the [reproduction instructions](docs/structural_shortcut.md).

## Algorithm selection follow-up

The [final method-selection report](results/algorithm_selection/FINAL_METHOD_SELECTION_HE.md)
compares seven representation arms on the same 96 Train sources and 24 outer
LPAO folds. It reports pooled OOF AUC separately from mean-fold AUC. The
combined method improves Macro-F1 over Fixed Template Soft but trails it on
mean-fold AUC; content-channel mask recovery is lower, while the explicit mask
channel remains available to the classifier. No consistent overall gain is
established.

| Experiment | Result | Manifest |
| --- | --- | --- |
| `EXP-ALG-COMBINED-001` | [Nested comparison](results/algorithm_selection/combined_method_nested_fold_auc.json) | [Manifest](results/algorithm_selection/EXP-ALG-COMBINED-001.manifest.json) |
| `EXP-ALG-AUTHOR-PROBE-001` | [Author and mask recovery](results/algorithm_selection/combined_method_author_probe.json) | [Manifest](results/algorithm_selection/EXP-ALG-AUTHOR-PROBE-001.manifest.json) |
| `EXP-LLM-COMBINED-001` | [Local Qwen pilot](results/algorithm_selection/llm_combined_pilot.json) | [Manifest](results/algorithm_selection/EXP-LLM-COMBINED-001.manifest.json) |
| `EXP-FIXED-CODEX-TRAIN-004B` | [Three-source AI review](results/algorithm_selection/fixed_codex_train_review_8_10.json) | [Manifest](results/algorithm_selection/EXP-FIXED-CODEX-TRAIN-004B.manifest.json) |

Source-bearing inputs, local prompts, predictions and detailed qualitative
decisions remain ignored under `local/algorithm_selection/`. AI review is not
human validation. See the [reproduction guide](docs/algorithm_selection.md).
