# Practical path to a rights-cleared central repository

The integration branch has the research histories, including all commits from
`origin/thesis-hardening`, and the reviewed Model 2 follow-up. It is not a
publication-cleared tree. The [path inventory](privacy_path_inventory.csv)
identifies 23 candidate restricted paths originally in the integration tree: four raw
corpora, 17 review-key-named files and two per-text audit metadata files.
The first 21 are already on public `main`. These are path-based findings, not
an exhaustive content or rights audit. Removing a path from the latest commit
does not remove access to older public commits, tags, clones or downloads.

1. The owner classified the 23 identified paths as local-only. The owner and
   data steward should review all remaining candidate source texts, rewrites, quotations, review data and
   per-item outputs using an explicitly authorized process that does not
   reopen Test. Produce a file-by-file allowlist of publishable code,
   documentation, prompts, configurations and aggregate results.
2. The 23 identified paths are removed from the current Git index and covered
   by targeted ignore rules; originals and verified copies remain local.
   The [per-path manifest](privacy_path_dependencies.csv) lists candidate
   Python dependencies; dynamic and indirect references are not exhausted.
   Historical loaders still require authorized local inputs and must not be
   run on mixed-split data while Test is closed. This is not historical cleanup.
3. If the owner accepts the remaining public-history exposure after review,
   merge only the verified clean tree. If that exposure cannot be accepted
   without rewriting history or changing visibility, neither action is
   authorized here. A practical alternative is an owner-approved **new private
   repository with a fresh history**, populated only from the reviewed
   allowlist; make its `main` the canonical research source. Keep the present
   repository as a restricted historical reference after a separately
   authorized visibility decision. This avoids publishing old history into
   the new repository and does not rewrite it.
4. Verify current-tree content, permissions, safe offline tests, manifests
   and branch/tag ancestry before merge or release. Only after a safe merge
   create `thesis/consolidated-research-v1`. Do not delete worktrees or
   branches merely because their commits are ancestors: ignored local
   artifacts and other uncommitted changes must also be preserved.

## Audit-output cleanup checkpoint

The two Train audit outputs were separately copied outside Git and their
SHA-256 hashes verified against their original worktree files. Their original
paths remain local and ignored, while aggregate-only replacements retain the
same summary values; their per-text metadata is excluded. See
[reproduction instructions](reproducibility.md#audit-metadata-and-aggregate-outputs).
The other 21 paths were subsequently copied opaquely with owner approval to a
separate access-controlled local directory; each copy matched the source's
SHA-256 before and after copying. Checksums and Git blob IDs are in the private
backup manifest. The files remain present locally, but are removed from the
index and ignored. Their content was not displayed, decoded or analyzed.
Another historical AI agreement summary contained individual duplicate IDs;
its original is privately backed up and its current tracked replacement contains
only the duplicate-group count. Old commits still retain the original.
The repository and historical commits remain public; this cleanup does not
resolve historical exposure or prove the rest of the tree is cleared.

No new repository, visibility change, history rewrite or merge was performed.
Those actions remain subject to the owner's decision and data-steward clearance.
