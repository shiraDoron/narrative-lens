# Narrative Lens

Can author-style interventions reduce spurious stylistic signals while
preserving a text's narrative and improving generalization to unseen authors?
This repository contains the associated methods, experiments, aggregate results
and reproducibility material.

The research covers two distinct settings: a historical seven-narrative corpus
and a later bylined-opinion study using provisional Left/Right labels. Their
datasets, labels and evaluation protocols are not interchangeable. The
principal contribution to date is diagnostic: stylistic, structural and
author-related signals can be predictive, but no evaluated intervention has
established both narrative preservation and improved unseen-author
generalization.

## Selected findings

| Study | Population and evaluation | Result and limitation |
| --- | --- | --- |
| Original vs. Fixed Template Soft | 96 Train sources, 9 authors, 24 held-author-pair folds | Mean within-fold AUC .652 vs. .711; higher classification performance does not establish preservation. |
| Field presence | Same Train cohort, nested selection | AUC .689 from filled/missing fields alone; narrative evidence and extractor effects are not separated. |
| Semantic mask | 30 Train texts with AI-marked spans | Token F1 .523 vs. .509 for a matched random mask; the AI reference is incomplete and is not human gold. |
| Semantic Protector V2 | 96 Train originals | Zero candidates and edits; all 5,893 tokens were protected. This is abstention, not successful neutralization. |
| Combined representation | 96 Train sources, nested author-pair folds | Mean-fold AUC .683 vs. .711 for Soft; no consistent improvement and mask reliance remains. |
| Narrative preservation | Small Fixed Template and Few-Shot reviews | AI reviews found omissions and changes in attribution, intensity and other dimensions; they are not human validation. |
| Selective neutralization | Synthetic controls only | Software gates were tested; real-text efficacy and preservation remain unverified. |

These are different protocols and estimands. Do not compare pooled AUC,
mean-fold AUC, LOAO, LPAO, Train and Development as though they were
equivalent. See the [experiment index](EXPERIMENT_INDEX.md), [metrics registry](results/metrics_registry.csv),
[research status](FINAL_RESEARCH_STATUS_HE.md), and
[preservation analysis](docs/narrative_preservation_failure_analysis_he.md).

## Methods and evidence

- [Methods and limitations](METHODOLOGY.md) and [algorithm overview](ALGORITHM_HE.md).
- [Template structure study](results/template_structure/REPORT_HE.md),
  [structural neutralization](results/structural_shortcut/NEUTRALIZATION_HE.md),
  and [extractor sensitivity](results/structural_shortcut/EXTRACTOR_HE.md).
- [Train-only combined comparison](docs/algorithm_selection.md) and
  [selective neutralization protocol](docs/selective_neutralization.md).
- [Historical results](docs/results.md) and [experiment narrative](EXPERIMENTS.md).
- [Data versions](docs/dataset_versions.md), [model versions](docs/model_versions.md),
  and [known limitations](docs/known_limitations.md).

## Repository layout

| Location | Contents |
| --- | --- |
| `src/` | Pipeline and research algorithm implementations |
| `experiments/` | Experiment scripts and registry |
| `configs/` | Experiment and model configurations |
| `results/` | Aggregate outputs and experiment records |
| `docs/` | Research methods, limitations and reproduction |
| `tests/` | Automated software and synthetic controls |
| `artifacts/` | Historical research artifacts and reports |

## Installation and verification

From the repository root, using an appropriate Python environment:

```powershell
python -m pip install -e ".[dev]"
$env:PYTHONPATH = "src"
python -m pytest -q tests
```

Individual historical pipelines may require additional dependencies and
authorized local inputs. See [running instructions](docs/running.md) and the
[reproduction guide](docs/reproducibility.md). Installing dependencies or
passing synthetic tests does not reproduce an experiment.

## Data, privacy and evaluation

Source texts, rewrites, individual predictions and annotations, matching keys
and model weights remain local when distribution is not authorized. Historical
public Git objects may still contain restricted material; removing a file from
the current tree does not erase its history. See the
[privacy assessment](docs/privacy_rights_assessment.md).

The final Test is closed. Earlier preparation read and filtered 70 Test
records, and an independent historical report describes AI review involving
Test pairs. These facts do not establish human validation or model training on
those records; they do limit claims of an untouched final evaluation. See the
[exposure assessment](docs/test_exposure_assessment.md). Do not run historical
loaders over mixed-split data; use verified, physically separated inputs.

AI assessments are identified as AI, not human verification. Narrative
preservation, classification performance, author identification and structural
mask recovery must be reported separately.
