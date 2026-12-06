# Continuation point for Model 2

The public branch is research/semantic-narrative. Experiment code and aggregate records live in artifacts/experiments/narrative_semantic_decomposition. Private files with the texts, model predictions and review keys are in the original workspace under that folder's local directory. The separate Git worktree does not contain these inputs by design.

Outstanding research work:
- Obtain blind evidence-grounded judgments for the new-author windows. The first local classifier missed an explicit conservative positive control and assigned an unsupported binary label to a passage reporting others' claims. Keep all abstentions and evidence. Human gold remains empty.
- Review crossed candidates for topic alignment and same-author narrative divergence independently of provenance labels. Current candidates come from 139 historical development-eligible excerpts. They are not a newly validated controlled corpus.
- Recheck quote linkage, commitment and semantic roles with independent evidence labels. Four historical Development authors cannot establish generalization.
- Complete the four-way external evaluation on evidence-qualified adjudicated passages. Reuse only rewrite pairs whose original matches the frozen excerpt. Do not score final Test.

## Oracle and noise audit (branch research/oracle-and-semantic-noise, started from d03914b)

Done:
- Oracle diagnostic with author-clustered bootstrap: `experiments/neutralization/diagnose_oracle_neutralization.py`, output `results/oracle_diagnostic/oracle.json`.
- Train-only noise component audit: `experiments/neutralization/diagnose_noise_components.py`, output `results/noise_component_audit/noise_component_audit.json`.
- Unit tests: `tests/test_oracle_and_noise_audit.py` (6 passing).

Key findings:
- On Train, V3 beats random removal at K=10 (net +6 vs −2). On Dev this does not hold (V3 net 0, random net +5).
- Global protection is feature-level, not per-text. About 54% of V3-removed Train features carry semantic evidence.

Done in this round:
- ORACLE_ANALYSIS_HE.md (EXP-ORC-001) and results/oracle_diagnostic/manifest.json.
- Blind semantic-protector audit on 30 Train texts (EXP-SEM-001): `experiments/neutralization/semantic_audit_sample.py`, `experiments/neutralization/semantic_audit_evaluate.py`, output `results/semantic_audit/semantic_audit_metrics.json`, report SEMANTIC_AUDIT_HE.md. The protector is not better than coverage-matched random masks (F1 0.523 vs 0.509 mean). Gold is AI-only.
- The 54% figure is base mask coverage over present features, not narrative-specific (equal to random at 0.539).

Not done (next steps, in order):
1. Human labelling of the 30 texts and the 54% check. Requires a human annotator.
2. Context-aware protection, only if the audit justifies it, with parameters chosen on Train folds only.
3. Excel labelling workbook (three sheets, dropdowns, separate key). Local only.
4. Qwen2.5-0.5B CPU pilot with capability controls. Report failure if the controls fail.
5. Update README, ALGORITHM_HE, RESULTS_MODEL2_HE if they exist on this branch.

Test exposure: `integration_wt/local/neutralization/corpus_train_dev.jsonl` was derived from a combined file containing Test lines and was read once during earlier preparation. Historical loaders (`artifacts/experiments/uniform_style_20261130/run.py`, `narrative_aware_noise/noise.py`) read Test. The new scripts load only the Train/Dev split. Test was not opened in this round.

Advanced handoff: see advanced/evidence_v2.py for the label-free mask gate. The 278 per-source masks are in advanced/local/model1_masks.jsonl in the original workspace. Review advanced/local/advanced_model1_annotation_blind.jsonl without opening the keys. Structural cues and both new binary proposals need independent adjudication. Hard edits abstained for every natural input; role-weighted variants did not match the historical concat result. No changes to final Test.

## Status: AI-annotated review (EXP-LBL-002, EXP-SEM-002-RECHECK)

Done:
- Compared 106 external narrative labels with earlier L/R/A/U labels by source ID. Agreement 37.7%, kappa 0.11. The L/R/A/U to workbook mapping is an unverified assumption.
- Protector re-check on 94 AI-marked spans in 30 texts: F1 0.487 vs random 0.456. The protector is not selective between style and narrative (style protection 0.549 vs narrative 0.538).
- Preservation summary: 36 Preserved, 4 Partially, 0 Not Preserved (40 AI pairs).
- Results: `results/ai_review_comparison.json`, `results/semantic_evidence_recheck.json`, manifest `results/ai_review_manifest.json`. Doc section: SEMANTIC_AUDIT_HE.md section 9.

Not done / blocked:
- Classifier evaluation on binary-labelled texts: overlap too small (4 earlier binary labels), so not run.
- Fixed Template: no Test-free Train/Dev export exists. Left empty, not reconstructed.
- Human verification of every label: pending. All values are AI or "Pending".

Next steps:
1. Human verification of the 30 evidence texts and a subset of narrative labels, to convert the AI results from exploratory to confirmed.
2. Only after that, Context-Aware Protection, with parameters chosen on Train folds only.
3. Create a Test-free Train/Dev Fixed Template export before any Fixed Template preservation check.
