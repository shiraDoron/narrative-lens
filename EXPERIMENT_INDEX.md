# Experiment index

This index locates experiment records and their evidence; the
[research status](FINAL_RESEARCH_STATUS_HE.md) summarizes current findings,
while [EXPERIMENTS.md](EXPERIMENTS.md) is a chronological historical archive.
In a discrepancy, compare the dated protocol, manifest and available results;
do not silently choose a summary over its underlying evidence.

## What can be reproduced?

| Category | Example and limit |
| --- | --- |
| Checked in a clean-input context | [EXP-SEL-SYNTH-001](docs/selective_neutralization.md#synthetic-controls-and-reproduction): synthetic gate and sampling checks; no real corpus or model. Passing them does not reproduce the real-text pilot. |
| Historical aggregate replay checked | [EXP-LLM-HISTORICAL-DEV-REPLAY-002](artifacts/experiments/narrative_semantic_decomposition/advanced/LLM_FRESH_REPLAY_HE.md): five arms matched historical aggregate metrics on eight Dev sources; exact historical representations and individual predictions were not verified. Repeating it requires authorized local inputs and model dependencies. |
| Code preserved; approved local inputs required | [EXP-ALG-COMBINED-001](docs/algorithm_selection.md): requires the verified, physically separated Train join and manifest. The selective 20-source pilot additionally requires an independent reviewer and paired inputs and has not run. Availability and reproducibility must be checked for each experiment. |
| Historical documentation only for a safe current run | [EXP-LLM-HISTORICAL-DEV-001](artifacts/experiments/narrative_semantic_decomposition/advanced/LLM_HISTORICAL_DEV.md): its [original loader](artifacts/experiments/narrative_semantic_decomposition/advanced/llm_historical_checkpoint.py) can read mixed Test data; do not run it while Test is closed. |

These are examples, not a complete reproducibility classification of the
registry. See [running status](docs/running.md#execution-status) and
[reproduction limits](docs/reproducibility.md).

## Selective neutralization

`EXP-SEL-SYNTH-001` records the synthetic gate and sampling controls.
`EXP-CTX-SYNTH-001` is a synthetic-only contextual-weighting and ablation
check; its [aggregate](results/selective_neutralization/EXP-CTX-SYNTH-001.json)
does not establish real-text preservation or classification performance.
`EXP-CTX-TRAIN-001` is a prepared nested classification comparison, not run;
its [protocol and prerequisites](docs/selective_neutralization.md#prepared-real-train-comparison-exp-ctx-train-001)
include verified Train inputs and blind evidence. A recovered Train conversion
is available locally, but complete blind evidence is not. Its author probe is
closed-set; it does not measure semantic preservation.
`EXP-SIGNAL-TRAIN-001` is a prepared, unrun comparison of noise reduction,
signal enhancement and carrier constraints; see its
[protocol](docs/selective_neutralization.md#signal-enhancement-and-carrier-constraints-exp-signal-train-001).
`EXP-BLIND-ROLES-020` compares
[two AI role reviews](docs/selective_neutralization.md#blind-role-agreement-exp-blind-roles-020)
on 20 matched Train sources; its blind-ID sample differs from the frozen
canonical-ID pilot and does not establish human validation.
`EXP-ROLE-PILOT-CANONICAL-001` compares two AI reviews on the frozen
[author-balanced source-ID sample](docs/selective_neutralization.md#canonical-blind-role-pilot-exp-role-pilot-canonical-001).
Status agreement was high, but span overlap was low and Unknown coverage
differed; expansion and role-guided classification remain deferred.
`EXP-RECOVERED-NOISE-DIAGNOSTICS-001` reports
[fixed-strength V3 Train diagnostics](docs/selective_neutralization.md#recovered-train-noise-diagnostics-exp-recovered-noise-diagnostics-001);
these are not evidence-gated Contextual or Signal results.
`EXP-RECOVERED-BASELINES-001` reports the
[nested Train baseline comparison](docs/selective_neutralization.md#recovered-train-baselines-exp-recovered-baselines-001).
`EXP-RECOVERED-ADAPTIVE-AUTHOR-001` reports a nested LPAO policy pilot that
chooses between Original and fixed V3 from inference-time probabilities. The
gate's predicted gains were negatively associated with realized gains; this
small sample does not support an adaptive rule.
`EXP-SEL-TRAIN-020` has a completed 20-source AI role annotation pilot, but
the low span agreement blocks expansion to 96 and the `run_signal` comparison.
The runner also needs complete 12-facet narrative evidence. The
[protocol](docs/selective_neutralization.md) defines the review requirements,
arms, metrics and success gate. AI review does not establish preservation.

## Registry and interpretation

The [experiment registry](experiments/registry.csv) and
the [metrics registry](results/metrics_registry.csv) index research records
and aggregate measurements.
Many records describe directories or notebooks rather than verified individual
runs; unknown metadata and potentially overlapping historical IDs are retained.
A code or local-only path does not prove that a run is reproducible. See
[limitations](docs/known_limitations.md) and [reproduction](docs/reproducibility.md).

The [workbook reconciliation](MODEL2_WORKBOOK_RECONCILIATION.md) compared 106 AI
labels and 40 Original/Few-Shot pairs. A later
[Fixed Template review](artifacts/experiments/narrative_semantic_decomposition/advanced/FIXED_TEMPLATE_REVIEW.md)
reviewed 16 Soft/Ultra renderings from eight sources. Neither is human
adjudication or establishes extractor bias. The five-arm historical LLM replay
matched aggregate metrics, but historical representation and per-source
prediction equality remain unverified. Its
[historical loader](artifacts/experiments/narrative_semantic_decomposition/advanced/llm_historical_checkpoint.py)
can read mixed Test inputs and must not be used while Test is closed.

The historical `train-paired75-local` automatic joint preservation/style
check passed 39/75 Style and 6/75 Paraphrase examples. Split attribution was
not independently reverified; these are neither human validation nor
classification results.

The registry combines numbered lab-notebook sections, tracked experiment directories, and identifiable aggregate artifacts from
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
