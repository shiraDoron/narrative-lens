# Experiment index

## Selective neutralization

`EXP-SEL-SYNTH-001` records the synthetic gate and sampling controls.
`EXP-SEL-TRAIN-020` is preregistered but blocked: the verified Train-only join
and a local independent reviewer are unavailable. No 20-source pilot or
96-source expansion has run. The [protocol](docs/selective_neutralization.md)
defines evidence and review requirements, six arms, metrics and a frozen
success gate. Synthetic review judgments do not establish preservation.

## Final Model 2 intake

The final Model 2 intake contained 274 records and the metric registry 3,350
rows. Four added experiments are `EXP-ALG-COMBINED-001`,
`EXP-ALG-AUTHOR-PROBE-001`, `EXP-LLM-COMBINED-001`, and
`EXP-FIXED-CODEX-TRAIN-004B`; 117 aggregate metric rows match the original
Model 2 handoff. Its per-source prompt hashes are not included in the current
pilot result. [Protocol and reproduction](docs/algorithm_selection.md) and
[final Train-only report](results/algorithm_selection/FINAL_METHOD_SELECTION_HE.md)
explain separate linear and LLM protocols, limitations and the AI-only review.
This intake copies reviewed artifacts rather than importing a Git parent that
contains individual input hashes; the historical branch and tags remain intact.

The historical source of `EXP-LLM-HISTORICAL-DEV-001` is also preserved as
[`llm_historical_checkpoint.py`](artifacts/experiments/narrative_semantic_decomposition/advanced/llm_historical_checkpoint.py).
Its historical loader can read mixed Test inputs; it is an archive, not a safe
closed-Test reproduction command. See the [code reconciliation](docs/local_artifact_current.md).

## Closure review remainder — 2026-12-07

The review from integration commit `238cf8a` is recorded in
[the closure remainder](docs/closure_remainder_20261207.md). A later
[metadata-only reconciliation](docs/local_artifact_current.md) reconstructs
a 189-path category-based candidate group; 102 entries remain without review
records after producer-based decisions and partial result comparisons. Exact identity with the
earlier denominator is unverified. These remain uncleared.
The Model 2 follow-up adds aggregate metrics; do not infer exact reproducibility
from a code or aggregate pointer.

## Integration update — 2026-12-07

Before the final Model 2 intake, the registry had 270 unique entries, including the later workbook and V2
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
and the LLM aggregate replay. In the current registry, 150 rows have unknown code
and 61 have unknown results; those counts remain unchanged after the four additions. The original 243-entry snapshot had 210 entries
unverified at run level; adding archive records does not verify those runs.
Since `6f3683e`, 24 separately identified archive records were added: 20 have
a known code path and 21 have a known result or local-only result pointer. Two
existing records gained a result pointer and no existing record gained a code
path. Pointers to local material do not imply publication or reproducibility.
The three latest Model 2 records cover the Train V2 gate, additional AI
preservation review and five-arm aggregate LLM replay; the latter does not
establish equality of historical representations or per-source predictions.
The historical `train-paired75-local` result now links to an aggregate-only
record: Style passed the joint automated preservation/style check for 39/75
sources and Paraphrase for 6/75. The producer checked Train eligibility, but
the split key and actual historical execution were not independently verified.
These are automatic checks, not human validation or classification outcomes;
the per-source and author-specific details remain local.
The stored historical Dev aggregate also matches its fingerprinted local result;
the original per-example identifier hashes remain local.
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
