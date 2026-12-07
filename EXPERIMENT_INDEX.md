# Experiment index

The machine-readable inventory is [experiments/registry.csv](experiments/registry.csv).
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
