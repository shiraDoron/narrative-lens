# Research integration report — 2026-12-07

## Git scope

The integration starts at `46f2b97` and merges `efffe90` and `a02a38c`
without conflicts. `main`, `research/feature-noise-v2`,
`research/semantic-narrative`, `research/integrated-narrative-neutralization`,
`research/evaluation-and-reproducibility`, `research/oracle-and-semantic-noise`,
`research/semantic-evidence-followup`, and `origin/thesis-hardening` were
verified as ancestors. The integration branch does not rewrite, delete or move
historical branches or tags. Backup/rewrite history branches were not merged:
their relationship to the cleaned baseline and publication rights require
separate review.

The six pre-existing worktrees were inspected. Five had no tracked or
non-ignored untracked changes; `final_project` had 2 modified and 305 untracked
paths. Of 305 untracked paths, 27 were byte-identical to the merged tree, 36
differed, 238 were absent, one was present but not compared and three
Test-named paths were not opened. These are path-level checks, not a completed
review of every experiment. The [manifest](local_uncommitted_manifest.csv)
records all 307 paths, conservative categories and hashes for eligible code
and documentation. It must not be used as automatic approval to publish.
The Controlled Few-Shot protocol and historical semantic LLM pilot script were
individually inspected and preserved. The latter uses a loader that can open
Test and must not be run while Test is closed; its per-item outputs stay local.

## Local and ignored materials

Paths are relative to the parent directory containing the worktrees. Version
and provenance are the current local working-tree snapshot; unknown unless a
separate manifest establishes them. Counts below are file metadata only.

| Local path | Role | Files observed | Publication |
| --- | --- | ---: | --- |
| `oracle_wt/local/human_labeling/` | Workbook, AI review and keys | 6 plus runtime directory | Local only; AI is not human gold |
| `oracle_wt/local/semantic_audit/` | Evidence-review materials | 3 | Local only |
| `evaluation-repro-wt/local/evaluation/` | Evaluation caches and predictions | 11 | Local only |
| `evaluation-repro-wt/local/structural_shortcut/` | Paired extraction and audit inputs | 38 | Local only |
| `evaluation-repro-wt/local/template_structure/` | Template inputs and derived material | 51 | Local only |
| `integration_wt/local/neutralization/` | Train/Dev derived inputs | 8 | Local only |
| `final_project/artifacts/experiments/narrative_semantic_decomposition/advanced/local/` | Masks, labels and predictions | 15 | Local only |

Local model binaries and weights, caches, data, review keys, text and per-item
decisions were not copied. Some local work was changing during inspection;
counts are a snapshot. Checksum is `unknown` for data and Test-named paths:
their contents were not opened for this inventory. No local data should be
published without individual provenance and rights review.

The separate AI-labelled workbook was found in the local human-labeling folder.
Metadata-only inspection found 94 evidence rows with spans and an empty Fixed
Template pair sheet. The original workbook has 30 unmarked evidence rows.
Earlier aggregate results relate to the AI-labelled workbook; none is a human
adjudication or a field-level determination of extractor bias.

## Publication safety

The remote repository is public. Existing tracked `data/raw/` files and
review/key-named CSVs already appear in Git history, including on `main`.
The presence of these names does not itself prove a leak or establish rights.
Two already-published semantic audit JSON files also contain per-text blind
identifiers and token counts. They contain AI audit records, not human gold;
their publication suitability needs individual review.
Content and distribution permission were not audited, so a safe main merge
is blocked pending review. Do not remove historical material or rewrite Git
history without explicit authorization. Other candidate local reports may
include source excerpts and likewise need review before publication.

## Remaining work

Review the 307 local paths and ignored stores, classify rights and data
sensitivity, preserve permitted code and aggregates, and identify additional
experiment-level metadata. Verify the merged branch with the
[test report](integration_tests.md). Obtain human review and a verified
Train/Dev-only pair export before a real Fixed Template audit. Refresh the
manifest if other worktrees continue to change.
