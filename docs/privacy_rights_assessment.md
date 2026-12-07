# Privacy and publication assessment

The GitHub repository was public at the 2026-12-07 inspection. This is a
path-based and selected-artifact review, not a legal opinion, exhaustive secret
scan, or determination that a leak occurred. Do not interpret absence of
credential-like filenames as proof that no credentials are embedded in files.

## Already in remote history

The [path inventory](privacy_path_inventory.csv) identifies 23 candidate
paths in remotely reachable branch/tag history: four `data/raw` CSVs, 17
review/label key-named files and two AI audit JSONs with per-text blind-ID and
count metadata. Twenty-one of these paths occur on `origin/main`: the four raw
CSVs and 17 key-named files. The two audit files occur on research branches.
Their names and existence do not establish the nature of the data, consent,
actual exposure of identities, or distribution rights. Content was not
reopened for this assessment. Other sensitive paths may exist.
Separately, a tracked historical AI agreement summary contained four groups
of individual duplicate IDs. Its current version retains the group count only;
the original remains in public Git history and in a restricted local backup.
Two external-Development summaries also contained per-author breakdowns.
Their current tracked versions omit these details; original values remain in
restricted local backups and historical public Git objects.
The final Model 2 branch also contains an LLM pilot summary with individual
prompt hashes. The integration intake omits those hashes from the current
aggregate and changes the publisher to emit counts only. The original remains
in the Model 2 branch and its public Git history; its history was not merged
as a new parent during this intake.
Four research summaries additionally contained individual review identifiers,
duplicate mappings or per-item decisions. Their originals were backed up under
the restricted local audit backup with verified checksums; the current tracked
copies retain aggregate findings without those details. Previous public
commits still contain the original documents.
The current Train/Dev diagnostic, structural and V3 summaries were also
filtered to remove per-author tables, per-source logits and identifiable
review examples. Their originals and the corresponding report versions were
checksum-verified in restricted local backups; the producers retain detailed
results only locally. Historical public commits still contain the originals.
An additional 190 tracked model checkpoints and parameter files were removed
from the current index after verified local backup; they remain in Git history.
Metadata-only filename review found additional candidate rewrites, individual
predictions, review packets and a feature cache in the current tree. Those
paths have not all been reviewed, and may include mixed-split material; no
such data or archives were opened. Their presence blocks public-tree clearance.

## Local material and publication decisions

- All 23 inventoried paths have been removed from the current integration
  index and ignored, with local originals and verified separate backups. The
  four mixed-split source files and 17 keys were copied opaquely with owner
  approval, without displaying or analyzing their content. The
  [dependency manifest](privacy_path_dependencies.csv) records their
  per-path disposition and candidate script references. This does not clear
  other artifacts or remove these files from public history.
- The [307-path triage](local_artifact_triage.csv) lists every current
  non-ignored change in `final_project`, with conservative category, source
  snapshot, safe code/document hash where applicable, and comparison to the
  integration tree for code/documents only. Comparison is not a content,
  copyright, credential or privacy clearance.
- The [ignored-root manifest](local_ignored_manifest.csv) gives file counts
  for eight known research stores. It is not a complete inventory of all
  ignored paths, runtimes, caches, models or notebooks. Data and Test-named
  files were not opened or hashed for these inventories.
- Workbooks, paired texts, source data, review keys, per-item decisions,
  predictions, traces, weights, unreviewed notebooks and logs remain local.
  Their publication requires individual rights and sensitivity decisions.
- The historical `controlled_few_shot/export_versions.py` was individually
  inspected and preserved without data; its required inputs and outputs remain
  local. The script is an archive, not permission to publish its output.
  Later individual decisions are recorded in [the artifact review](artifact_review_20261207.csv).
  Partial and metadata-only decisions are not full content reviews or publication
  clearance.
  A `.py`, `.md` or `.json` extension alone is not permission to publish.
- The [current snapshot reconciliation](local_artifact_current.md) identifies
  114 snapshot paths without individual review records, including a
  category-derived set of 102 remaining data and related paths. This does not
  exhaust ignored stores. Nine known later Model 2 files are listed in
  [its local manifest](local_model2_20261207.csv).

## Recommended handling

Keep the PR in draft and do not merge until the owner and data steward review
the current tree, relevant historical revisions, original source licenses,
consent and review-key exposure. Preserve a restricted forensic copy and
assess whether access controls or notifications are required. If remediation
is needed, agree on its scope and consequences before changing visibility,
deleting anything, rotating credentials, rewriting history, or asking users to
replace clones. No such change is authorized or performed by this report.
The local pre-clean archive tag remains unpushed pending that review.
See the [concrete main publication path](main_publication_path.md) for the
current-tree workflow. The owner requires the existing repository to remain
public and has not authorized a second repository or a history rewrite.

## Consolidation cleanup checkpoint — 2026-12-07

An opaque local backup was created outside the repository before candidate-tree
cleanup. It contains 1,113 files totaling 3,785,882,790 bytes from the dirty
Feature Noise V2 and integration worktrees, plus candidate-tree blobs identified
by the existing local-only/unreviewed inventories and a conservative pathname /
file-type screen. The source files were copied as bytes and checksum-verified;
no text, Test record, or mixed-split archive was opened. The primary backup
manifest SHA-256 is `e19d082eb167786266ffb53de81d3e58ecd365d09aaf5a7df8db5a214dcc5b86`.

Before filtering, 43 candidate paths matched the existing explicit
`not_individually_reviewed` inventory (39 artifact paths and four root
work-log/state paths). Their exact Git blobs were backed up and verified under
a separate manifest (`7aef1559faeca4724d28a6067b411a315a43c50ee4ee73bed757c0b568378e3e`),
then removed from the candidate index. A further 397 candidate data/artifact paths matching sensitive pathname or
binary-weight/cache patterns were backed up opaquely. Of these, 394 were
removed; three aggregate publication-replacement files were restored because
the existing publication manifest and regression test whitelist their exact
hashes. The backup manifest SHA-256 is
`e00afe45ffc8a67c4861448dbd6a531d0239a5caf3b0390738a4cb86362cdeb0`.
These are conservative metadata filters, not content review or rights
clearance. Code, protocols outside the filtered data paths, aggregate registries,
and reviewed research documentation remain in the candidate.

The 23 paths in `privacy_path_inventory.csv` are absent from the candidate
snapshot. The old public `main` history still includes 21 identified paths;
squash merge does not remove or rewrite old public commits, tags, clones or
copies. Current-tree cleanup therefore does not settle the historical rights
question. No history was rewritten.
