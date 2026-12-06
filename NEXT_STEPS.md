# NEXT_STEPS

Branch: `research/integrated-narrative-neutralization`
Last verified commit on the remote: `4bbce0b` (Test-free loader and author-pair folds).

## Done
- Merge of `research/feature-noise-v2` and `research/semantic-narrative` (3e396e1).
- `src/neutralization/data/loader.py`: Train/Dev-only loader. It returns 139 pairs (96 Train, 43 Dev).
  - The 43 Dev IDs match the historical Dev predictions (`fs209_results/predictions.json.gz`, `/val/text`) exactly.
  - 9 cohort Train rows are excluded because the corpus has no rewrite for them (`no_rewrite_in_corpus`).
  - One Train author (`froma-harrop`) carries both labels, so folds are defined by label mix, not author label.
  - Leave-Pair-of-Authors-Out: 24 folds on the 96 Train pairs.
- Tests: `tests/test_neutralization_loader.py` (4 tests, synthetic data, passing).

## Known limits
- The corpus is a single combined file that contains Test lines. The loader discards them without storing them, but the bytes are still read. Physical separation (separate files) requires one controlled rewrite of the corpus and is not done.
- `run_v2_experiment.py` still calls the historical `noise.load()`, which reads Test. It must move to the new loader.
- The corpus lives outside this worktree (`..\final_project\artifacts\experiments\fixed_template_repair_20261130\fs209_results`). Paths are passed as arguments; no path is hardcoded in the loader.

## Continue here (in order)
1. Nested CV for parameter selection on top of `leave_pair_of_authors_out_folds`.
2. Switch `run_v2_experiment.py` to the new loader; rerun the Train-LOAO selection with nested folds.
3. Feature Noise V3: per-feature scores, ablations (hard removal, soft weighting, adaptive regularization, pair learning, consistency), compared with the same baselines and random controls. Report Dev once, for the Train-selected configuration.
4. Semantic-Aware Noise Neutralization, using model 2's `semantic_decomposition` code.
5. Author-invariant prototype with author probes before and after.
6. Human labelling package: CSV or Excel without author, predictions, or prior decisions. Keep it local and out of git.
7. LLM pilot with a local model only, if resources allow.
8. Restructure into `src/neutralization/{data,models,noise_detection,semantic_decomposition,author_invariance,evaluation}`, `configs/`, `tests/`, `docs/`; write `ALGORITHM_HE.md`, `RESULTS_SUMMARY_HE.md`, `RESEARCH_PROGRESS_HE.md`, `WORK_LOG.md`, `METHODOLOGY.md`, `REPRODUCIBILITY.md`, `EXPERIMENT_INDEX.md`.

## Do not
- Open the final Test split.
- Commit texts, decision files, `local/`, the corpus, or model weights.
- Present AI-model labels as human validation.
