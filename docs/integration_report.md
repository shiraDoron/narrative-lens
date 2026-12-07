# Research integration report — 2026-12-07

## Git scope

The integration starts at `46f2b97` and merges `efffe90` and `a02a38c`
without conflicts. `main`, `research/feature-noise-v2`,
`research/semantic-narrative`, `research/integrated-narrative-neutralization`,
`research/evaluation-and-reproducibility`, `research/oracle-and-semantic-noise`,
`research/semantic-evidence-followup`, and `origin/thesis-hardening` were
verified as ancestors. Subsequent research heads `1c307c6` (semantic catalog),
`2f1f7c0` (workbook reconciliation), and `743ab7d` (V2 diagnostic) were
also merged, retaining their histories. Later heads `0d5c12e` (noise
component catalog) and `5a5f735` (Fixed Template review and historical local
probe) were merged subsequently, followed by handoff and partial replay
checkpoint `a08104e`. The integration branch does not rewrite, delete or move
historical branches or tags. Backup/rewrite history branches were not merged:
their relationship to the cleaned baseline and publication rights require
separate review. The local pre-clean archive tag is not present on origin and
was intentionally not pushed without that review.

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
The later [reconciliation](../MODEL2_WORKBOOK_RECONCILIATION.md) verifies
94 spans and reports 40 Original/Few-Shot AI pair judgments; these are not
Original/Soft/Ultra Fixed Template pairs or human judgments. The
[V2 Development diagnostic](../artifacts/experiments/narrative_semantic_decomposition/advanced/SEMANTIC_PROTECTOR_V2.md)
abstained on all 86 texts and protected stylistic as well as narrative spans.
The later [Fixed Template review](../artifacts/experiments/narrative_semantic_decomposition/advanced/FIXED_TEMPLATE_REVIEW.md)
reports 278 local pair rows and AI qualitative decisions for 16 rows from
eight sources; 262 pair rows do not have qualitative review. Its initial
development pass streamed a mixed archive with records outside the approved
Train/Dev split. The final workflow was regenerated from prefiltered inputs;
whether final Test records were opened in the initial pass remains unverified.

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
The new reconciliation and V2 result files contain aggregate statistics and
input fingerprints rather than raw text on inspection; this is not a complete
privacy or rights assessment of the merged history.

The [Model 2 handoff](../HANDOFF_MODEL2.md) records that two arms of the
eight-source historical LLM probe matched the archived aggregate on replay;
the other three arms were not replayed to completion. The integration did not
repeat that resource-intensive run.

## Remaining work

Review the 307 local paths and ignored stores, classify rights and data
sensitivity, preserve permitted code and aggregates, and identify additional
experiment-level metadata. Verify the merged branch with the
[test report](integration_tests.md). Obtain human review and adjudication
of the existing Fixed Template pilot. Refresh the
manifest if other worktrees continue to change.

## Closure review update

After fetching all branches, all remote branch tips were ancestors of the
integration snapshot; six worktrees other than `final_project` had no
non-ignored changes. The latter still had 307 changed/untracked paths. The
[new per-path triage](local_artifact_triage.csv) compares 118 code/doc paths:
2 byte-identical, 30 equal after BOM/line-ending normalization, 7 different,
and 79 absent at the integration path. The other 189 paths were classified
from names without opening their contents, including three Test-named paths.
This is not a completed file-level publication review. The individually
reviewed historical export script is now preserved; its private inputs and
outputs remain local. The local older V2 code and protocol match `ce50eeb`
after normalization; the newer V2 remains in the integrated tree.

An existing preparation manifest records 70 Test corpus records read and
discarded before the Train/Dev files were produced. This says nothing by itself
about model use or human inspection. The separate Fixed Template mixed-archive
pass and the complete representations file used by the partial LLM replay
remain insufficiently characterized. See the [Test exposure assessment](test_exposure_assessment.md)
and [privacy assessment](privacy_rights_assessment.md).
