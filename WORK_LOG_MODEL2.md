# Model 2 work log

- Fetched origin/main at 2f26588 and created a separate worktree for research/semantic-narrative. The Model 1 branch and its experiment directories were left in place.
- Reproduced the historical 43-case audit and six correction decompositions. Ran 12 family ablations, distinct lexical and semantic channels, author-claim, evidence and lead controls. Implemented the independent extraction interface.
- Verified exact evidence offsets on 2,125 extracted claims, 278 representations, 43 private case records and 13 manually reviewed ownership/stance records. Historical labels and predictions had already been seen.

- Selected 100 contiguous windows, ran all ten Original-input frozen classifiers, and recorded the blind evaluator's 100 decisions, including failing controls. Scored all four directions only on provisional eligible subsets.
- Built a 12-pair crossed candidate set, a 110-entry blind label packet, and a 43-pair blind preservation packet. Preserved source text and private decisions in local/ only.

- Ran an alternative local next-token labeler with six balanced controls. Both Left-wing controls failed, so the alternate model was not used to label the external cohort. Preserved the negative result.

- Advanced follow-up: tested exact gain cases, Train-held-author cutoff and calibration, normalization-equivalent representations and 20 placebo repeats. Added labeled-free token roles and a protection/abstention adapter. Six evidence tests passed.
- Audited all 79 full-body evidence windows and inspected 22 windows with context; excluded identifying footer material and a repeated excerpt. Prepared 19 blind candidates and two crossed frame candidates. The branch contains no private text or annotation dumps.
- Decomposed every semantic flip exactly. Verified direct quotation before and after reporting cues, rejected spoken first-person commitments as author commitments, and regenerated the local masks. Eight interface tests passed.
- Oracle and noise audit (f0bbeea, f8bff9b): diagnostic with author-clustered bootstrap, Train-only component audit, 6 tests. Findings in ORACLE_ANALYSIS_HE.md.
- Blind semantic-protector audit (EXP-SEM-001): 30 Train texts, AI span annotation, coverage-matched random baseline with 200 repetitions. The protector is not selective. Text is local only. Human validation pending.
- Human-labelling workbook built by experiments/neutralization/build_human_labeling_workbook.py (local/human_labeling/, git-ignored). Sheets: 106 unique external narrative texts (9 exact duplicates removed), 40 Train/Dev Original/Few-Shot pairs, 30 evidence-marking texts, and an empty Fixed Template sheet because no Test-free export exists. Eight Original texts in the pair sheet also appear in the evidence sheet. The external texts were partly seen in earlier blind labelling. No human annotation exists yet.
- AI-annotated review (GPT-6.2, not human): compared 106 external narrative labels with earlier L/R/A/U labels by source ID after a stated mapping. Agreement 37.7%, Cohen kappa 0.11 (`experiments/neutralization/ai_review_compare.py`, `results/ai_review_comparison.json`). Binary coverage: 34 AI-binary texts, 4 earlier-binary texts. No classifier evaluation was run because the overlap is too small.
- Protector re-check on 94 AI-marked evidence spans in 30 texts (EXP-SEM-002-RECHECK): F1 0.487 vs coverage-matched random 0.456; style-token protection 0.549 vs random 0.437, i.e. not narrative-selective (`experiments/neutralization/semantic_evidence_recheck.py`, `results/semantic_evidence_recheck.json`). Two tests added to `tests/test_human_labeling_workbook.py`.
- Preservation (40 AI pairs): 36 Preserved, 4 Partially, 0 Not Preserved. Fixed Template remains empty: no Test-free source export exists.
