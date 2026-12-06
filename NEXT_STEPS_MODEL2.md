# NEXT_STEPS_MODEL2

Branch: `research/oracle-and-semantic-noise` (worktree `oracle_wt`, started from `d03914b`).
Last pushed commit: `f0bbeea` (remote hash verified equal).

## Done
- Oracle diagnostic (Train OOF and Dev) with author-clustered bootstrap: `experiments/neutralization/diagnose_oracle_neutralization.py`, output `results/oracle_diagnostic/oracle.json`.
- Train-only noise component audit: `experiments/neutralization/diagnose_noise_components.py`, output `results/noise_component_audit/noise_component_audit.json`.
- Unit tests for the new helpers: `tests/test_oracle_and_noise_audit.py` (6 passing).

## Key findings so far
- On Train, V3 beats random removal at K=10 (net +6 vs −2). On Dev the advantage disappears (V3 net 0, random net +5). The Train advantage does not replicate.
- Global protection is feature-level, not per-text. About 54% of V3-removed Train features carry semantic evidence.
- Harm-target Spearman is highest for `unstable`, `helpful` and `error`. The target is partly circular with these components.

## Not done (blocked or pending)
- Semantic Protector blind audit (≥30 spans, AI audit only). Not started.
- LLM pilot. No GPU and no Ollama; only Qwen2.5-0.5B-Instruct is usable without llama.cpp. Not run.
- Excel human-labelling package and answer key. Not created.
- ORACLE_ANALYSIS_HE.md, RESULTS_MODEL2_HE.md, ALGORITHM_HE.md and manifests. Not written.
- Annotated tags: none, since no milestone is complete beyond the oracle diagnostic, which still needs its document.

## Test-exposure disclosure
`integration_wt/local/neutralization/corpus_train_dev.jsonl` was derived from a combined file that contained Test lines, and it was read once during earlier preparation. Historical loaders (`artifacts/experiments/uniform_style_20261130/run.py`, `narrative_aware_noise/noise.py`) read Test. The new scripts load only the Train/Dev split. Test was not opened in this round.

## Continue from
1. Write ORACLE_ANALYSIS_HE.md from `oracle.json` and `noise_component_audit.json`, then commit, push and tag `thesis/oracle-diagnostic-v1`.
2. Semantic protector audit on ≥30 Train spans, blind AI labelling, with coverage-matched random masks.
3. Excel labelling package (local only) and answer key.
4. LLM pilot only if a capability check passes.
