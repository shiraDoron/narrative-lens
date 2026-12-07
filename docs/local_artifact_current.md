# Current local artifact reconciliation

The [current manifest](local_artifact_current.csv) joins the existing
307-path source snapshot to the 99 individual review records by worktree and
relative path, then checks current non-ignored Git status and file existence.
No artifact contents, Test files, mixed archives or new content hashes were
read. Snapshot hashes are historical, not evidence that current bytes match.
The [builder](../experiments/evaluation_repro/reconcile_local_inventory.py)
fails on unexpected rename/copy status and on unmatched review records.

All 307 snapshot paths still exist and are present in current Git status. Of
these, 74 have prior full reviews marked preserved, 22 have prior full reviews
marked local-only, two have metadata-only reviews and one has a partial review.
The other 208 do not have a row in the individual review ledger; this does not
mean all are unique or necessarily unpublished. Some have earlier byte or
line-ending comparisons in the snapshot; those are not publication approval.

The 189 entries whose original category was data/results, possible private
data, runtime/figure, Test-named or unclassified form a reproducible
snapshot-based candidate set. Twenty have review rows and 169 do not. This
reconstructs a path set with the earlier totals; the old report did not
preserve the selection expression, so identity with its exact historical
denominator is not independently proved. Three are Test-named and were not
opened. No reviewed status is inferred from filenames or matching counts.

The snapshot covers `final_project` non-ignored changes only. Other ignored
stores are not exhaustively enumerated. The [ignored-root inventory](local_ignored_manifest.csv)
is an earlier root-level snapshot, while [Model 2's local manifest](local_model2_20261207.csv)
records nine later known artifacts. These private review files and physically
separate Train/Dev inputs remain in the Git-ignored `oracle_wt/local/` store.
The listed split checksums are from Model 2's recorded run, not newly computed.
There may be other ignored work or external copies not represented here.

To refresh without reading source contents, run:

```powershell
python experiments\evaluation_repro\reconcile_local_inventory.py
```

Recheck existing review decisions if files change; presence or a Git status
does not establish content identity, authorization or reproducibility.
