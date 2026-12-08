# Experiment index

A navigation table for the two current research directions. Each row names the
cohort and estimand so similarly named reviews are not mistaken for the same
study. Use the linked report or manifest for protocol details; use the
[research status](FINAL_RESEARCH_STATUS_HE.md) for the current overall
conclusion. The chronological notebook is preserved in the
[archive](docs/archive/root-history/EXPERIMENTS.md).

## Structural Shortcut Bias

| Experiment / question | Sample and design | Main result | Main limitation | Evidence |
| --- | --- | --- | --- | --- |
| `structural-mask-audit-v1` - Do extracted field-presence patterns predict labels or authors? | 96 Train sources; 9 authors; 24 held-author-pair folds | Mask-only narrative AUC .689. Field effects varied: `values` +.067 AUC; authorship probe was weak (14.6% closed-set accuracy). | Association cannot separate narrative, author, topic and extraction causes; author details for the mixed-label author stay local. | [Field audit](results/structural_shortcut/FIELDS_HE.md); [manifest](results/structural_shortcut/structural-mask-audit-v1.manifest.json) |
| `structural-extractor-stability-v1` - How sensitive is extraction to prompt, model and input changes? | Small paired Train extraction pilot; 4-6 sources per comparison | Reversing field order changed 12/52 cells; alternate names 18/52; alternate NULL instruction 20/52. | Small exploratory panels; zero-shot only (no prompt examples to reorder); model/version changes are partly confounded. | [Extractor report](results/structural_shortcut/EXTRACTOR_HE.md); [manifest](results/structural_shortcut/structural-extractor-stability-v1.manifest.json) |
| `fixed-template-structure-v1` - Does fixed-template rewriting improve classification? | 96 Train sources; 9 authors; same 24 folds | Mean-fold AUC: Original .652, Few-Shot .649, Soft .711, Ultra .705. | Train-only predictive result; improved AUC does not establish preservation or a causal structural shortcut. | [Matched comparison](results/evaluation_repro/comparison.md); [template report](results/template_structure/REPORT_HE.md) |
| `structural-neutralization-v1` - Does the new representation suppress recoverable mask information? | Same 96 Train sources and 24 folds | Soft mask AUC .835; field-values-only .551; content+mask .866; Combined content channel .387. | Mask accessibility and narrative classification are different outcomes; an explicit mask channel remains perfectly recoverable by design. | [Neutralization report](results/structural_shortcut/NEUTRALIZATION_HE.md); [manifest](results/structural_shortcut/structural-neutralization-v1.manifest.json) |
| `structural-preservation-v1` - What narrative damage appears in fixed-template outputs? | AI review of 16 Soft/Ultra rewrites from 8 sources | Reviews found omissions and meaning/attribution/stance changes across reviewed variants. | AI review, small sample; not human adjudication and not a causal explanation of classification gains. | [Preservation report](results/structural_shortcut/PRESERVATION_HE.md); [manifest](results/structural_shortcut/structural-preservation-v1.manifest.json) |
| `EXP-LBL-WORKBOOK-003` - Do field-value labels and preservation pairs agree with prior AI review? | 106 narrative labels; 40 Original/Few-Shot pairs; 94 evidence spans | Reconciliation and disagreement summaries were recorded. | AI labels are not human verification; source-level workbook is not distributed. | [Workbook reconciliation](docs/archive/root-history/MODEL2_WORKBOOK_RECONCILIATION.md) |

## Unseen-author generalization and narrative evidence

| Experiment / question | Sample and design | Main result | Main limitation | Evidence |
| --- | --- | --- | --- | --- |
| `EXP-BLIND-ROLES-020` - Can paired AI role reviews identify Signal/Carrier spans? (blind-ID cohort) | Two reviews of 20 Train originals; only 5 overlap the canonical sample | Signal span Jaccard .506; Carrier .447; status known for all 20. | Exploratory blind-ID sample, not the frozen source-ID pilot; spans differ and no human gold. | [Protocol and aggregate](docs/selective_neutralization.md#blind-role-agreement-exp-blind-roles-020); [aggregate JSON](results/selective_neutralization/EXP-BLIND-ROLES-020.json) |
| `EXP-ROLE-PILOT-CANONICAL-001` - How do two further role reviews agree? | Two AI reviews of the blind-ID-selected 20 Train texts; historical ID is misleading | Signal/Carrier status agreed 20/20, but span Jaccard was .118/.154; Unknown coverage differed. | Only 5 sources overlap the frozen source-ID pilot; AI agreement is not validation. | [Pilot report](docs/selective_neutralization.md#blind-id-role-pilot-exp-role-pilot-canonical-001); [aggregate JSON](results/selective_neutralization/EXP-ROLE-PILOT-CANONICAL-001.json) |
| `EXP-PARTIAL-SIGNAL-020` - Does conservative Signal weighting help? | Canonical 20 Train sources; one blind AI review; nested held-author pairs | Macro-F1 .375 vs .373 Original; mean-fold AUC .389 vs .427 and balanced accuracy .384 vs .419. | Exploratory; no evidence of improvement or preservation; Noise and Carrier effects cannot be identified. | [Protocol and results](docs/selective_neutralization.md#conservative-partial-evidence-signal-pilot-exp-partial-signal-020) |
| `EXP-RECOVERED-BASELINES-001` - Does V3 improve unseen-author baselines? | 96 Train sources; 9 authors; nested 24 held-author-pair folds | Fixed Template Soft AUC .711 vs Original .652; V3 did not show consistent improvement. | Small author count, label composition and fold dependence constrain inference. | [Recovered baselines](docs/selective_neutralization.md#recovered-train-baselines-exp-recovered-baselines-001); [comparison](results/evaluation_repro/comparison.md) |
| `EXP-RECOVERED-ADAPTIVE-AUTHOR-001` - Can an inference-time gate choose when V3 helps an unseen author? | Same 96 Train sources; nested 24 folds; gate sees model probabilities/margins only | Macro-F1 .492 vs .480 Original, but pooled AUC .495 vs .499 and predicted gain correlated -0.295 with realized gain. | Exploratory small-sample policy; no reliable adaptive benefit established. | [Adaptive-policy report](docs/selective_neutralization.md#adaptive-choice-for-an-unseen-author-exp-recovered-adaptive-author-001); [aggregate](results/algorithm_selection/EXP-RECOVERED-ADAPTIVE-AUTHOR-001.json) |
| `EXP-ALG-COMBINED-001` - Does Combined add value over existing representations? | Same 96 Train sources and folds; nested parameter selection on Train | Combined mean-fold AUC .683 vs .711 Soft; mask recovery from content fell, but mask channel was selected in 22/24 folds. | No consistent classification gain; structural signal was separated, not removed. | [Method selection](results/algorithm_selection/FINAL_METHOD_SELECTION_HE.md); [aggregate](results/algorithm_selection/) |
| `EXP-LLM-COMBINED-001` - Does Combined help a local LLM? | 8 Train sources in one held-author fold; local Qwen 2.5 0.5B | Combined did not outperform Original; each arm received distinct inputs. | Tiny pilot and small model; not a stable ranking or a feature-weighting equivalent. | [Method selection and LLM pilot](results/algorithm_selection/FINAL_METHOD_SELECTION_HE.md) |
| `EXP-SEL-SYNTH-001` - Can selective neutralization preserve narrative while editing? | Synthetic controls; separate 20-source AI role pilot | Synthetic gates passed; real-text edit and full Signal/Carrier comparison were not run. | Synthetic success does not establish real-text efficacy; evidence annotations are incomplete and AI-generated. | [Protocol and status](docs/selective_neutralization.md); [synthetic controls](results/selective_neutralization/EXP-SEL-SYNTH-001.json) |

## Reading metrics and reproducibility

Do not compare pooled source AUC, mean-fold AUC, LOAO, LPAO, Train and
Development as if they were the same estimand. The [metrics registry](results/metrics_registry.csv)
and [experiment registry](experiments/registry.csv) preserve recorded values
and IDs; some historical entries identify an archive or directory rather than
a verified individual run. Unknown metadata is left unknown. Code or an
aggregate alone does not prove a run can be reproduced. See
[reproduction limits](docs/reproducibility.md), [known limitations](docs/known_limitations.md),
and [running instructions](docs/running.md).
