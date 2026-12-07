# NEXT_STEPS

## Integration priorities — 2026-12-07

1. Review public Git history and current tracked datasets/review keys for
   permissions and privacy before merging to main. Do not rewrite history
   without approval.
2. Triage the [local uncommitted inventory](docs/local_uncommitted_manifest.csv)
   and ignored worktrees individually; preserve permitted items and update
   hashes and run-level provenance without publishing texts or private labels.
3. Validate experiment records, manifests and reproducibility on physically
   separated Train/Dev inputs, including the complete LLM representations
   input; the final Test stays closed. An existing preparation manifest records
   prior access to 70 discarded Test records. See [assessment](docs/test_exposure_assessment.md).
4. Human-adjudicate the available local Original/Soft/Ultra workbook and
   expand review beyond its eight-source AI pilot where authorized. The AI
   review had partial prior exposure; it is not human validation or fully blind.
   Do not treat AI review or a classification gain as preservation proof.

The status below is a historical integration snapshot.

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

## Done (this round)
- Feature Noise V3 implemented (`src/neutralization/noise_detection/feature_noise_v3.py`) and the semantic mask (`semantic_decomposition/semantic_mask.py`).
- Nested LPAO protocol (`evaluation/protocol.py`), metrics (`evaluation/metrics.py`), grid (`configs/feature_noise_v3.json`).
- Full run: `experiments/neutralization/run_feature_noise_v3.py` → `results/feature_noise_v3/aggregate.json`. Summary in `RESULTS_SUMMARY_HE.md`.
- Result: no V3 method beats Original on Train-nested AUC or on Dev. Few-Shot is strongest on both.

## Known issues from this run
- The aggregate's `dev_chosen` keys are labelled `nested|<family>`, but they are the full-Train choices (`train_chosen`). Rename in the runner and rerun before citing them as nested.
- Original on V3 (Dev F1 0.442) differs from the earlier Original (0.460). Check the vectorizer settings.
- The semantic-mask protection rule is heuristic and not validated.

## Continue here (in order)
1. Fix the `dev_chosen` label in the runner; verify the Original discrepancy against the frozen model.
2. Add a Dev-free check that the runner never opens the Test split.
3. Ablation and Semantic-Aware: check whether the random controls match the named methods (they do on Train), and rerun with more seeds before drawing any conclusion.
4. Semantic-Aware Noise Neutralization: test a context-dependent variant against the global one on the same folds.
5. Author-invariant prototype with author probes before and after.
6. Human labelling package: CSV or Excel without author, predictions, or prior decisions. Keep it local and out of git.
7. LLM pilot with a local model only, if resources allow.
8. Restructure into `src/neutralization/{data,models,noise_detection,semantic_decomposition,author_invariance,evaluation}`, `configs/`, `tests/`, `docs/`; write `ALGORITHM_HE.md`, `RESULTS_SUMMARY_HE.md`, `RESEARCH_PROGRESS_HE.md`, `WORK_LOG.md`, `METHODOLOGY.md`, `REPRODUCIBILITY.md`, `EXPERIMENT_INDEX.md`.

## Status after the V3 failure diagnosis round (commits e5ca97e, f620f39)
- Done: Train-only failure diagnosis (`results/feature_noise_v3_diagnosis/diagnosis.json`); label-aware oracle diagnostic (`results/feature_noise_v3_oracle/oracle.json`).
- Oracle finding: at 10 removals, noise-ranked removal nets +6 on Train but 0 on Dev (random nets +6 on Dev). Unrestricted oracle fixes 47/59 Train and 23/24 Dev errors, but about 55% of its removed features carry semantic evidence. Restricted oracle fixes 24/59 Train and 5/24 Dev with zero damage. The errors are therefore mostly driven by narrative-bearing features.
- Oracle caveat: the vocabulary and protection mask are fitted on all Train rows; the LOAO coefficients are diagnostic, not a nested estimate.
- Next, in order: (a) semantic protector audit on at least 30 hand-protocol spans, with coverage-matched random masks, recorded as AI assessment; (b) one improvement, chosen from the diagnosis and compared on the same protocol (V3, Original, Few-Shot, random); (c) LLM pilot with a local model only; (d) local human-labelling workbook with a separate key; (e) documentation (ALGORITHM_HE, RESULTS_SUMMARY_HE, RESEARCH_PROGRESS_HE, WORK_LOG, REPRODUCIBILITY, EXPERIMENT_INDEX) and the `nested|` key rename.

## Status after the author–label structure step
- Done: `experiments/neutralization/diagnose_author_label_structure.py` → `results/author_label_structure/structure.json`. Train and Dev are analysed separately; Dev is never used for decisions.
- Train: 96 rows, 9 authors. Cramér's V 0.949, MI 0.898 bits, permutation p 0.0002 (5000 permutations). Author-only LPAO predictor AUC 0.279 (below chance).
- Dev: 43 rows, 4 authors. Cramér's V 0.751, MI 0.545 bits, permutation p 0.0002. Author-only LPAO predictor AUC 0.259.
- Interpretation: author identity almost determines the label, so author-level holdout performance is dominated by a confound. This supports the earlier OOF finding (base AUC 0.311).
- Not yet done (from the current request): OOF failure cause per fold (label balance and author shift), blind semantic-mask audit with at least 30 spans, human vs LLM labelling split, document-frequency baseline, nested vocabulary/mask refit per fold, one targeted improvement, and the `nested|` key rename in `aggregate.json`.

## Status after the OOF failure diagnosis (stage 2)
- Done: `experiments/neutralization/diagnose_oof_failure.py` → `results/oof_failure/oof_diagnosis.json` and `fold_table.md`. Train only; Dev is used once for an informational fit, with no selection.
- Reproduction: the refit Original model matches the saved `original|none` Train scores exactly (96 rows, max abs diff 0.0). The Dev AUC (0.515) matches the V3 Dev result.
- Finding 1: the pooled OOF AUC of the balanced Original model is 0.501. The mean within-fold AUC is 0.652 (24 of 24 folds have both labels in the held-out pair).
- Finding 2: the training Right-rate and the held-out Right-rate are anti-correlated across the 24 folds (Spearman −0.986). Holding out right-leaning authors leaves a left-leaning training set. This is a structural shift from leave-pair-of-authors-out with label-clustered authors. A constant per-fold prior alone gives a pooled AUC of 0.279, so pooled AUC is dominated by this shift.
- Finding 3: the unbalanced LR gives a pooled AUC of 0.359 and the majority baseline 0.340. Both show the same shift. Class balancing is not the cause.
- Finding 4 (caveat): the within-fold AUC of 0.652 is also author-confounded. Each held-out pair has two authors, usually with one label each, so this AUC partly measures distinguishing those two authors. An author-only control is needed before reading it as narrative signal.
- Limits: the stage-1 row-permutation p-value (0.0002) treats rows as independent. The effective sample size is the number of authors (9 on Train). Permuting author rows of the author×label table cannot change Cramér's V, so no author-level exact p is reported.
- Not verified: whether the TF-IDF `min_df=2` setting explains the gap to the historical Original (0.460 vs 0.442 Dev). This is still open.
- Test exposure, stated exactly: the corpus file `corpus_train_dev.jsonl` was derived from a combined file that contains Test lines. That file was read once during earlier preparation. This stage did not open the Test split, and its outputs contain no Test rows.
- Next (not started): stage 3 (blind semantic-mask audit, ≥30 spans, separate LLM and human labels), stage 4 (document-frequency baseline, ablation, nested refit), stage 5, stage 6 (LLM pilot), stage 7 (`nested|` rename in `aggregate.json`, documentation).

## Do not
- Open the final Test split.
- Commit texts, decision files, `local/`, the corpus, or model weights.
- Present AI-model labels as human validation.

## Follow-up to the Fixed Template study

The matched Train analysis is complete. The open validation dependency is
blinded preservation review of the original/Soft/Ultra pairs, using claim,
attribution, stance, modality, and completeness as separate dimensions.
Establish the rubric and source selection before looking at classifier outcomes.
The existing AI screen produced no full passes and cannot certify human agreement.
Future estimates should separate real narrative presence from extractor-specific
missingness and keep the final Test frozen.
