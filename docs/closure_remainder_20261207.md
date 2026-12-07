# Integration closure remainder — 2026-12-07

**Later reconciliation:** The snapshot and individual review ledger can be
joined by path, yielding a reproducible 189-path category-based candidate set
with 169 unreviewed entries. The old selection expression was not preserved,
so identity to the earlier exact set remains unverified. See
[current local manifest](local_artifact_current.md).

## Scope and result

This is a preservation and release-readiness pass from integration commit
`238cf8a`. It does not run historical experiments, open Test or mixed-split
archives, or alter Model 2's active worktree.

The prior review records 79 code/document paths individually reviewed and 74
preserved, plus 20 of 189 other artifacts examined (16 preserved, four kept
local). The remaining 169 are not individually cleared. The extant
`artifact_review_20261207.csv` has 99 rows (79 code/document and 20 other
items); it is not a row-level ledger of the 169. The 307-row
`local_uncommitted_manifest.csv` inventories a different set of current
uncommitted paths. It is not safe to infer a one-to-one mapping between these
sets. No paths are marked reviewed by inference, and no content hashes are
claimed for uninspected artifacts.

The ignored-path manifest enumerates eight selected local research stores and
their file counts, not a complete ignored-file inventory. It explicitly leaves
Test-named files, text, keys and per-source artifacts unopened. Expand it only
after the data steward identifies the permitted roots and a split-safe
inventory procedure.

## Experiment index and reproducibility

The registry contains 267 unique records and the metric registry contains
3,188 rows. The catalog additions improve path attribution where known; they
do not establish that all records are distinct experiments. Historical
records with `unknown` paths or metadata remain unknown. The current checks
distinguish:

- code archived in Git;
- historical aggregate outputs archived in Git;
- normalized artifact hashes checked against available manifests;
- the two-arm historical replay checkpoint observed in a prior workstream;
- runs not reproducible because inputs, model dependencies, provenance or
  permission are missing.

The previous integration record reports 83 normalized Model 2 artifact hash
checks, 28 structural-manifest checks, 24 latest metric rows tied to publisher
outputs, and two of five historical LLM replay arms reproduced. These are
the recorded checkpoints, not fresh executions in this pass. No new metric
rows are added because no experiment was run. See `integration_tests.md`,
`known_limitations.md`, and `test_exposure_assessment.md`.

## Branch and PR disposition

At the final follow-up, `research/full-thesis-integration` is at `e6699d4` and
PR #2 targets `main` at `2f26588`. Branch tips observed in the local/remote
refs were:

| Ref | Tip | In integration ancestry? | Disposition |
| --- | --- | --- | --- |
| `main` / `origin/main` | `2f26588` | yes | Existing baseline; do not merge PR until blockers clear. |
| `research/feature-noise-v2` | `e582453` | yes | Preserved history. |
| `research/evaluation-and-reproducibility` | `46f2b97` | yes | Preserved history. |
| `research/integrated-narrative-neutralization` | `d03914b` | yes | Preserved history. |
| `research/oracle-and-semantic-noise` | `0d5c12e` | yes | Preserved history. |
| `research/semantic-narrative` | `1c307c6` | yes | Preserved history. |
| `research/semantic-evidence-followup` / origin | `f39238e` | no | Active Model 2 update; newer than integrated `a08104e`, leave untouched. |
| `research/full-thesis-integration` / origin | `e6699d4` | yes | Current PR head. |
| `origin/thesis-hardening` | `5ed9ef5` | yes | This tip is an ancestor of integration; no unique commits remain. |
| `backup-original-history` | `255cac6` | no | Legacy data-bearing history; rights review required. |
| `clean-main` | `5c9562a` | no | Historical baseline; review unique history before retirement. |
| `rewrite-tmp` | `6f8debf` | no | Rewrite/reorganization history; preserve pending review. |

All seven worktrees shown at inspection remain in place. The six research
worktrees outside integration were not deleted. An ancestry check does not
prove every uncommitted artifact was preserved, and the newer Model 2 branch
has unique work not in this PR. Do not merge it without coordinating with
Model 2. No branch or worktree is proposed for deletion on ancestry alone.

At this earlier checkpoint, PR #2 was still open and the historical privacy/rights blockers had not been resolved. The final post-merge and tag state is recorded in the final checkpoints below. In
particular, public history already contains raw-data paths and review-key-named
files whose contents and licenses have not been established. Historical Test
exposure is documented and cannot be undone by this inventory. No branch,
worktree, history, or existing tag was deleted, rewritten, or force-pushed.

## Owner actions required

1. The data steward or rights holder must provide written distribution status
   (or an explicit no-publication decision) for each source corpus, derived
   text, rewrite, quote and image collection implicated by public history and
   the remaining artifacts.
2. The owner and data steward must identify which historical review keys,
   blind decisions, predictions and per-source outputs are sensitive, and
   authorize a scoped forensic/privacy review of those already-published
   revisions. No key contents were opened in this pass.
3. The owner must identify the exact 169-path inventory represented by the
   earlier `189 other paths` denominator, or authorize rebuilding that
   denominator from the originating worktree snapshot. The current manifests
   do not uniquely identify it.
4. A custodian must attest which physically separate source files are
   Train/Dev-only before any future reproduction. Existing preparation and
   audit reports record prior Test access; no rerun can restore a closed-Test
   history.

At this earlier checkpoint, PR #2 remained unmerged pending the owner actions above. The final consolidation status is recorded below. Do not delete local source material;
preserve it under the existing access controls pending review.

## Candidate cleanup and preservation checkpoint — 2026-12-07

- PR #2 head before cleanup: `8bbec1a8c10f99701613babe12cf4aa7cde446d3`;
  hosted CI was green (`test`, GitHub Actions run 47903955855) before the
  cleanup-only candidate changes.
- All 307 modified/untracked Feature Noise V2 paths and ignored local artifacts
  were included in the opaque local backup; all files in the applicable backup
  manifest matched source SHA-256 values. The backup does not publish file
  contents or claim content/rights clearance.
- The candidate had 43 paths in the existing not-individually-reviewed
  inventory and 397 additional sensitive-path/type matches removed after
  checksum-verified local backup. The current candidate is being revalidated;
  no Test data or mixed-split archive was opened.
- This checkpoint is preservation and tree hygiene, not a research rerun or
  semantic audit. Previously reported historical test results remain historical
  and are not represented as new results.


## Final consolidation checkpoint - 2026-12-07

- PR #2 was marked ready and squash-merged to `main` at `0020f67047d6ea712ec3e964ac2f2884634abfd6`. The source branch was not used as a merge parent.
- Candidate CI passed at `60ec893` (GitHub Actions run `47908086132`); local tests passed 135/135. The candidate cleanup checkpoint and backup hashes are in `privacy_rights_assessment.md` and `integration_tests.md`.
- The merge removes the inventoried and filtered artifacts from the current `main` tree. It does not rewrite `main`'s older history. The 21 identified paths already in public `main` history and previously documented Test-related exposure remain historical rights questions.
- The repository workflow policy is present in both `README.md` and `AGENTS.md`. Branch and worktree retirement was completed after verification of the local ref bundle and worktree backups, as detailed below.



## Final branch and backup verification - 2026-12-07

- Final `main` before this documentation update: `c49375f5be80b795371d0081f4fe5df33d4bfdd8`, confirmed equal to `origin/main`. The annotated tag `thesis/consolidated-research-v1` points to that commit; remote tag object `3106270716ecb2882218961ea91678108f748683` and peeled target were verified.
- GitHub CI passed on the merged candidate (`60ec893`, run `47908086132`) and on `main` (`c49375f`, run `47909086178`). Local suite: 135 passed.
- The all-refs pre-prune bundle verified with 100 refs; SHA-256 `eeb0de60061cea219db779d0cd7663af263e0cf643e5f9ad93d4bdd9e017b232`. Its checksum sidecar SHA-256 is `590e03f43b6870a3eaaabc57c94450f640efe1790133f0b784f1329150a86ec8`.
- The seven worktrees were inventoried. Every modified, untracked or ignored file was covered by the opaque local backups; the final coverage check found zero unbacked status files. The additional ignored-file manifest has 17 files / 2,728 bytes and SHA-256 `c8b357d576936d4b78cec49579b29eb57055faa519e7588249d77e767160a987`.
- Six linked worktrees were removed after backup verification. The primary `final_project` checkout was retained and switched to `main` after clearing only backed-up modifications and ignored/untracked material. Exactly one worktree remains.
- All local and remote non-main branch refs, including `thesis-hardening`, were deleted after bundle verification. Only `main` remains locally and on `origin`; no `develop` branch exists. No tag was overwritten and no history was rewritten.

### Historical-rights decision still required

The owner/data steward must decide whether continued public availability is authorized for the 21 identified source/key paths already reachable from earlier public `main` commits, the two per-text audit records on prior public research refs, and the previously documented Test-related history. Confirming distribution rights permits the repository to remain public with existing history. If distribution is not authorized, a separate explicit approval is required for a scoped history-rewrite/removal plan; that would require rewriting/pushing new history, may invalidate existing commit IDs/tags, and cannot recall clones, caches or prior downloads. The current squash did not change any historical objects.
