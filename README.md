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

The current bylined-opinion work has two connected research directions:

| Direction | Main question | Current evidence |
| --- | --- | --- |
| Structural Shortcut Bias | Does extraction-field presence predict the narrative label through narrative content, author patterns, or extractor behavior? | Mask-only AUC .689; Fixed Template Soft exposes mask patterns strongly; the causes remain unresolved. |
| Unseen-author generalization | Can a classifier decide from inference-time evidence when style neutralization is likely to help? | Nested adaptive gating did not reliably predict gains; narrative role annotations are still too inconsistent for Signal/Carrier experiments. |

The algorithm history and its mathematical limits are documented in the
[theoretical foundations](docs/theoretical_foundations_he.md).

`main` is the current public research snapshot, not a fully reproducible
release: some inputs are local-only and historical rights limitations remain.
The [research status](FINAL_RESEARCH_STATUS_HE.md) summarizes current evidence;
the [experiment index](EXPERIMENT_INDEX.md) locates experiments and their
reproducibility limits; the [experiment narrative](EXPERIMENTS.md) is a
chronological archive, not the current workflow. If accounts disagree, check
the experiment's dated protocol, manifest and available results rather than
assuming either summary overrides its evidence.

## Selected findings

| Study | Population and evaluation | Result and limitation |
| --- | --- | --- |
| Original vs. Fixed Template Soft | 96 Train sources, 9 authors, 24 held-author-pair folds | Mean within-fold AUC .652 vs. .711; higher classification performance does not establish preservation. |
| Field presence | Same Train cohort, nested selection | AUC .689 from filled/missing fields alone; narrative evidence and extractor effects are not separated. |
| Semantic mask | 30 Train texts with AI-marked spans | Token F1 .523 vs. .509 for a matched random mask; the AI reference is incomplete and is not human gold. |
| Semantic Protector V2 | 96 Train originals | Zero candidates and edits; all 5,893 tokens were protected. This is abstention, not successful neutralization. |
| Combined representation | 96 Train sources, nested author-pair folds | Mean-fold AUC .683 vs. .711 for Soft; no consistent improvement and mask reliance remains. |
| Adaptive unseen-author gate | 96 Train sources, 24 nested author-pair folds | Macro-F1 .492 vs. .480 Original, but pooled AUC and calibration worsened; predicted gains were negatively correlated with realized gains. |
| Blind Noise/Signal/Carrier pilot | 20 canonical Train sources, two AI reviews | Signal/Carrier status agreed 20/20, but span Jaccard was .118/.154 and Unknown coverage differed; no expansion to 96. |
| Narrative preservation | Small Fixed Template and Few-Shot reviews | AI reviews found omissions and changes in attribution, intensity and other dimensions; they are not human validation. |
| Selective neutralization | Synthetic controls only | Software gates were tested; real-text efficacy and preservation remain unverified. |

These are different protocols and estimands. Do not compare pooled AUC,
mean-fold AUC, LOAO, LPAO, Train and Development as though they were
equivalent. See the [experiment index](EXPERIMENT_INDEX.md), [metrics registry](results/metrics_registry.csv),
[research status](FINAL_RESEARCH_STATUS_HE.md), and
[preservation analysis](docs/narrative_preservation_failure_analysis_he.md).

## Reading guide

| Topic | Starting point |
| --- | --- |
| Current findings and open limitations | [Research status](FINAL_RESEARCH_STATUS_HE.md) |
| Experiments and aggregate results | [Experiment index](EXPERIMENT_INDEX.md) |
| Narrative preservation | [Preservation failure analysis](docs/narrative_preservation_failure_analysis_he.md) |
| Structural shortcuts and extractor sensitivity | [Structural shortcut studies](EXPERIMENT_INDEX.md#structural-shortcut-bias-follow-up) |
| Algorithms and evaluation | [Algorithm overview](ALGORITHM_HE.md) and [methodology](METHODOLOGY.md) |
| Mathematical and literature basis | [Theoretical foundations (Hebrew)](docs/theoretical_foundations_he.md) |
| Selective neutralization | [Protocol and pilot status](docs/selective_neutralization.md) |
| Historical research | [Experiment narrative](EXPERIMENTS.md) and [historical results](docs/results.md) |
| Data and model provenance | [Dataset versions](docs/dataset_versions.md) and [model versions](docs/model_versions.md) |
| Reproduction, privacy and limitations | [Reproduction guide](docs/reproducibility.md), [privacy assessment](docs/privacy_rights_assessment.md), [known limitations](docs/known_limitations.md) |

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

## Read results and verify software

Read the [experiment index](EXPERIMENT_INDEX.md) and
[aggregate metrics](results/metrics_registry.csv) directly; no model, training
or private dataset is needed. To check the selective-neutralization software
with synthetic fixtures, from the repository root:

```powershell
python -m pip install -e ".[dev]"
$env:PYTHONPATH = "src"
python -m pytest -q tests\test_selective_neutralization.py
```

This is a software check, not a research reproduction. Historical training and
evaluation commands are identified in the [running guide](docs/running.md);
they may read mixed data, train models or evaluate holdouts and are not safe
to run while Test is closed. Research reproduction requires the authorized,
verified split-specific inputs and protocols in the
[reproduction guide](docs/reproducibility.md).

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
