# Practical path to a rights-cleared central repository

> Historical checklist: current-tree cleanup and the approved squash merge have since been completed; the unresolved historical-rights decision is recorded in the final checkpoint below.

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
3. The owner requires this repository to remain public and has not authorized
   a new repository or history rewrite. A standard merge would make the
   integration history, including previously removed per-item outputs, reachable
   from `main`. A squash merge could publish the reviewed current tree without
   adding those integration commits as `main` ancestors; it does not rewrite
   existing `main` history. It also does not remove existing exposure through
   old commits or public tags and is not, by itself, a rights clearance. Before
   using it, review the entire candidate tree and establish how every unique
   historical commit will remain recoverable without publishing restricted tags.
   An owner-approved, narrowly scoped history cleanup may still be necessary
   for already-public data; no history rewrite is authorized by this document.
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
The owner's explicit preference is to keep this repository public and not
create a second one. Rights and remaining tree review remain open.

An additional metadata-only check found 190 tracked model-weight and parameter files, now
untracked and backed up with verified checksums; see the
[local model manifest](local_model_weights_manifest.csv). It also found
filenames indicative of rewrites, individual predictions and review packets,
as well as a feature cache. These findings do not establish the contents or
split of each file, but prevent clearing the candidate tree. Review and retain
restricted files locally without opening Test or mixed archives; clean the
current tree before considering the squash merge. Existing public history
requires a separate owner decision and cannot be cleaned merely by squashing.


## Post-merge status - 2026-12-07

PR #2 was squash-merged into public `main` at `0020f67047d6ea712ec3e964ac2f2884634abfd6`. The candidate current tree excluded the 23 inventoried paths and the additional backed-up unreviewed/sensitive artifacts described in `privacy_rights_assessment.md`. Candidate CI passed at `60ec893`; the local suite passed 135 tests. The merge did not rewrite history.

A separate owner/data-steward decision remains for the identified material already reachable from public history: confirm that public redistribution may continue, or explicitly authorize a scoped history rewrite/removal plan. Without that decision, the repository's current snapshot is cleaner, but historical rights clearance cannot be claimed. A history rewrite would not recall clones, downloads, or caches and would require a separate operation after explicit approval.



The legacy branch/worktree retirement has since completed after the pre-prune
bundle and opaque artifact backups were verified. The public repository now has
only `main`; no history was rewritten. The open decision is strictly about
continued public availability of historical objects already reachable through
older commits/tags, not the sanitized current snapshot.
