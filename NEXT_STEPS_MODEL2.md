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

Not done: semantic-protector blind audit, LLM pilot (no GPU or Ollama), Excel labelling package, ORACLE_ANALYSIS_HE.md, manifests, annotated tags.

Test exposure: `integration_wt/local/neutralization/corpus_train_dev.jsonl` was derived from a combined file containing Test lines and was read once during earlier preparation. Historical loaders (`artifacts/experiments/uniform_style_20261130/run.py`, `narrative_aware_noise/noise.py`) read Test. The new scripts load only the Train/Dev split. Test was not opened in this round.

Advanced handoff: see advanced/evidence_v2.py for the label-free mask gate. The 278 per-source masks are in advanced/local/model1_masks.jsonl in the original workspace. Review advanced/local/advanced_model1_annotation_blind.jsonl without opening the keys. Structural cues and both new binary proposals need independent adjudication. Hard edits abstained for every natural input; role-weighted variants did not match the historical concat result. No changes to final Test.
