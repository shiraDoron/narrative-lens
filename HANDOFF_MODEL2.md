# Model 2 integration handoff

Snapshot dated 2026-12-07. Model 1 owns integration. The three research branches remain available independently.

## Train follow-up for Model 1

`EXP-SEM-V2-TRAIN-GATE-005` found zero V2 wrapper candidates in 96 verified
Train originals, with all 5,893 word tokens protected and 96 abstentions.
This identifies a candidate-generation limitation; it does not demonstrate
that real safe noise does not exist. `EXP-FIXED-CODEX-TRAIN-004` adds direct AI
review of six renderings and 39 field cells for three previously unreviewed Train
sources, without showing classifier predictions. Quotes, offsets, decisions and
the updated workbook copy remain local. See
`artifacts/experiments/narrative_semantic_decomposition/advanced/TRAIN_RESEARCH_FOLLOWUP.md`.
No new human validation, held-out evaluation or complete LLM replay is claimed.
The historical representation cache remains unverified for split provenance.
The revised replay used separate Train and Dev files made from the
fingerprinted prefiltered handoff and recomputed selected representations
without opening the cache. All five arms completed and matched archived
aggregate Macro-F1 and accuracy on eight Dev sources; `changed_inputs=0`.
Fresh representation equality to the historical cache and per-source prediction
equality are unverified. Report aggregate agreement, not full exact replay.
See `artifacts/experiments/narrative_semantic_decomposition/advanced/LLM_FRESH_REPLAY_HE.md`.

## Final algorithm-selection handoff (2026-12-07)

The final research checkpoint is the annotated tag
`thesis/combined-method-selection-v1` on `research/semantic-evidence-followup`.
The branch tip is the commit resolved by this tag. The branch was pushed and
the tag's remote object and peeled commit were verified. Model 1 can integrate
that checkpoint without opening another research branch; do not merge to main
until the central integration's privacy and rights gates are clear.

- [Final method-selection report](results/algorithm_selection/FINAL_METHOD_SELECTION_HE.md)
- Nested comparison: `EXP-ALG-COMBINED-001` — result and [manifest](results/algorithm_selection/EXP-ALG-COMBINED-001.manifest.json)
- Author/mask recovery: `EXP-ALG-AUTHOR-PROBE-001` — result and [manifest](results/algorithm_selection/EXP-ALG-AUTHOR-PROBE-001.manifest.json)
- Local Qwen portability: `EXP-LLM-COMBINED-001` — result and [manifest](results/algorithm_selection/EXP-LLM-COMBINED-001.manifest.json)
- Additional prediction-blind Fixed Template review: `EXP-FIXED-CODEX-TRAIN-004B` — [aggregate](results/algorithm_selection/fixed_codex_train_review_8_10.json); source-level decisions remain local
- [Reproduction instructions](docs/algorithm_selection.md); [registry](experiments/registry.csv); [metric registry](results/metrics_registry.csv)

The Combined method raises nested Macro-F1 to 0.593 but mean-fold AUC is 0.683,
below Fixed Template Soft (0.711) and nested Content and Mask (0.718). Its
content-only mask recoverability is 0.387 compared with 0.729 for Soft, but
the complete representation explicitly supplies the mask, which is selected
with positive weight in 22/24 folds. This is channel separation, not removal
of structural reliance. The local 0.5B Qwen pilot found no Combined gain on
eight sources and is not conclusive. Recommendation and preservation caveats
are in the report; no Test was opened and no merge to main was performed.

Private source data, local prompts, predictions and detailed AI-review decisions
remain only in the ignored `local/` trees. The three-source qualitative review
is AI-only, not human validation. The local model and llama.cpp binary are not
part of the Git handoff; their hashes and versions are in the LLM manifest.

| Branch | Research tip for intake | What it supplies |
| --- | --- | --- |
| `research/semantic-narrative` | `1c307c6` | Semantic decomposition, mechanisms, external probes, protection adapter and the historical catalog. |
| `research/oracle-and-semantic-noise` | `0d5c12e` | Oracle diagnostics, selective mask audit, annotation workbook generator, strict GPT-6.2 reconciliation. |
| `research/semantic-evidence-followup` | Final checkpoint: annotated tag `thesis/combined-method-selection-v1` (points to the completed algorithm-selection handoff commit) | Synthetic replay, Fixed Template review, nested combined-method analysis, author/mask probe and local Qwen pilot. No Test opened. |
| `research/integrated-narrative-neutralization` | `d03914b` | Existing model integration base used by the oracle branch. |
| `research/feature-noise-v2` | `e582453` | Existing feature-noise and blind audit checkpoint in the shared checkout. |
| `research/evaluation-and-reproducibility` | `46f2b97` | Model 1 dependency for verified Fixed Template exports and structural experiments. |

## Tags

- Semantic archive and follow-up: `thesis/semantic-decomposition-v1` (`b4c336f`), `thesis/semantic-evidence-followup-v1` (`a02a38c`), `thesis/model2-semantic-archive-v1` (`1c307c6`), `thesis/model2-protector-v2-complete` (`743ab7d`), `thesis/model2-fixed-template-review-v1` (`0a720d7`), `thesis/model2-historical-local-probe-v1` (`5a5f735`), `thesis/model2-integration-handoff-v1`.
- Oracle and annotation: `thesis/oracle-diagnostic-v1` (`c93e8cf`), `thesis/ai-review-v1` (`efffe90`), `thesis/model2-workbook-reconciliation-v1` (`2f1f7c0`), `thesis/model2-noise-component-archive-v1` (`0d5c12e`).
- Related inherited research: `thesis/dataset-baseline-v1`, `thesis/style-intervention-v1`, `thesis/few-shot-gain-audit-v1`, `thesis/feature-noise-v1`, `thesis/feature-noise-v2`, `thesis/feature-noise-v3`, `thesis/blind-audit-v1`, `thesis/integration-v1`.
- Model 1 evaluation dependencies: `thesis/evaluation-protocol-v2`, `thesis/fixed-template-structure-v1`, `thesis/structural-mask-audit-v1`, `thesis/structural-neutralization-v1`, `thesis/structural-extractor-stability-v1`.
- Algorithm selection: `thesis/fixed-template-review-train-004b` (`01b7444`), `thesis/algorithm-selection-code-v1` (`a56c740`), `thesis/combined-method-selection-v1` and `thesis/llm-combined-pilot-v1` (both resolve to the final handoff commit).

## Experiment intake and reproduction

| Cohort and experiments | Code, metrics, limits and reproduction |
| --- | --- |
| Twelve historical semantic experiments under IDs `EXP-M2-*` | Use `MODEL2_SEMANTIC_CATALOG.md` and `artifacts/experiments/narrative_semantic_decomposition/model2_archive_manifest.json` on the semantic branch. The manifest fingerprints the code, aggregate artifacts and protocols. |
| Oracle, noise components and historic selective mask | `EXP-ORC-001`, `EXP-M2-NOISE-COMPONENTS-001`, `EXP-SEM-001` and `EXP-LBL-002` / `EXP-SEM-002-RECHECK` on the oracle branch. Code lives in `experiments/neutralization`. Read `ORACLE_ANALYSIS_HE.md`, `SEMANTIC_AUDIT_HE.md`, and `results/ai_review_manifest.json`. Oracle conditions are diagnostic, and AI annotations remain provisional. |
| `EXP-LBL-WORKBOOK-003` | Use `MODEL2_WORKBOOK_RECONCILIATION.md`, `experiments/neutralization/reconcile_labeling_workbook.py` and `results/workbook_reconciliation.manifest.json` on the oracle branch. Provides key verification, narrative and preservation agreement, span adoption and incomplete-annotation coverage. |
| `EXP-SEM-V2-003`, `EXP-LLM-PILOT-002`, `EXP-SEM-V2-DEV-004` | See [Protector V2](artifacts/experiments/narrative_semantic_decomposition/advanced/SEMANTIC_PROTECTOR_V2.md). Exact six-case synthetic replay. Zero edits across 43 Original and 43 Few-Shot Dev texts. |
| `EXP-FIXED-EVIDENCE-002`, `EXP-FIXED-PAIR-002`, `EXP-FIXED-CODEX-003` | See [Fixed Template](artifacts/experiments/narrative_semantic_decomposition/advanced/FIXED_TEMPLATE_REVIEW.md). 139 sources have field/cue checks, of which eight received qualitative AI review of both renderings and the recovered fields. |
| `EXP-LLM-HISTORICAL-DEV-001`, `EXP-LLM-HISTORICAL-DEV-REPLAY-002` | See [historical probe](artifacts/experiments/narrative_semantic_decomposition/advanced/LLM_HISTORICAL_DEV.md) and [fresh replay](artifacts/experiments/narrative_semantic_decomposition/advanced/LLM_FRESH_REPLAY_HE.md). All five aggregate results match; historical representation and per-source prediction identity remain unverified. |

## Local material

Paths are relative to the sibling worktree root above these checkouts.

- `oracle_wt/local/human_labeling/` contains the blank human workbook, the original GPT-6.2 workbook copied from Downloads, the original and Fixed Template mapping keys, the qualitative decisions and field matrices, and the exact synthetic replay. The new deliverable is `outputs/model2_handoff/human_labeling_AI_review_fixed_template.xlsx` inside that directory.
- `oracle_wt/local/semantic_audit/` contains the independent AI annotations, local texts and mask key. `integration_wt/local/neutralization/` contains the sanitized Train/Dev cohort and corpus.
- `evaluation-repro-wt/local/structural_shortcut/` contains the two Model 1 CSV exports. `final_project/artifacts/experiments/narrative_semantic_decomposition/local/` and `advanced/local/` contain historical private representations, evidence packets, review notes, masks and prediction traces that support replay. Retain explicit path arguments and the appropriate access restrictions.
- The shared dirty checkout contains duplicate Model 2 notes and tracked semantic versions, plus local labels and results from multiple workstreams. The additional untracked historical `advanced/llm.py` and `llm_results.json` were recognized and represented in the safe versioned replay and archived aggregate. The original shared worktree remains available for Model 1.
- New private review workbook: `oracle_wt/local/human_labeling/outputs/model2_handoff/human_labeling_AI_review_fixed_template_train004_extended.xlsx`; its source quotes, decision files and split replay inputs are Git-ignored. This is AI review, not human validation.

## Open work and integration order

1. The local Model 1 branch `research/full-thesis-integration` at `18e034d` already contains the semantic archive, oracle and semantic follow-up research tips in the table. Bring in the subsequent handoff commit and any later explicitly listed results. Preserve the branch/tag checkpoints. Use `git merge-base` to find commits already present on the integration branch. The follow-up contains historical semantic research through `ce50eeb`. Bring in the semantic archive-only catalog commit `1c307c6` separately if that catalog is missing after taking the follow-up. The oracle branch contains the prior `d03914b` integration work, so it also needs a merge-base check.
2. Model 1 should integrate the code and aggregate results before resolving overlapping `NEXT_STEPS_MODEL2.md` and `WORK_LOG_MODEL2.md` notes. Preserve Model 1’s current version and incorporate any distinct Model 2 findings. Keep Model 1's experiment registry as the central inventory and append the IDs here.
3. Finish qualitative field entailment and preservation for the remaining 128 Fixed Template sources, then seek independent human judgments. Human review also remains pending on the 106 labels, 40 pairs and 94 spans. Unmarked spans remain unknown. The original fixed field check initially read a mixed archive before filtering, and the corrected complete run used prefiltered Train/Dev files exclusively. Preserve this provenance when reporting the work.
4. Evaluate V2 on a frozen set with real eligible interventions and meaningful controls before comparing selective protection or classification. Current evidence supports software behavior, abstention and review feasibility.
