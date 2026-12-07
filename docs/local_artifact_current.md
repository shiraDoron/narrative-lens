# Current local artifact reconciliation

## Historical code preservation follow-up

The 27 research-code paths in this snapshot were individually recorded after
comparison against the integration worktree: two were byte-identical,
23 differed only by UTF-8 BOM or line endings, and two had substantive
differences. This is code comparison, not a Test-data review or publication
clearance for other local files.

- The local historical `advanced/evidence_v2.py` matches the version already
  reachable at commit `ce50eeb`; the integration version retains later numeric
  cues, threshold validation and a different wrapper-output behavior.
  Both versions are preserved, not treated as identical.
- The local `advanced/llm.py` matches an otherwise unmerged host checkpoint and
  differs from the integration copy by its `OLD` import. The reviewed source
  is preserved separately as
  [`llm_historical_checkpoint.py`](../artifacts/experiments/narrative_semantic_decomposition/advanced/llm_historical_checkpoint.py)
  for `EXP-LLM-HISTORICAL-DEV-001`. Its historical loader may read mixed Test
  data: **do not run it in a closed-Test session**. No weights or experiment
  outputs were copied or executed.

The [current manifest](local_artifact_current.csv) joins the existing
307-path source snapshot to 193 individual review records by worktree and
relative path. The original reconciliation checked non-ignored Git status
and file existence without reading artifact contents, Test files or mixed
archives. Snapshot hashes are historical, not evidence that current bytes match.
The [builder](../experiments/evaluation_repro/reconcile_local_inventory.py)
fails on unexpected rename/copy status and on unmatched review records.

At the latest metadata-only refresh all 307 snapshot paths existed and were
present in Git status. Of
these, 74 have prior full reviews marked preserved, 22 have prior full reviews
marked local-only, 67 have metadata-only reviews and 30 have partial reviews.
The 27 code comparisons are marked partial: byte and normalized-text matches
confirm preserved counterparts, not independent rights or full run audits.
The other 114 do not have a row in the individual review ledger; this does not
mean all are unique or necessarily unpublished. Some have earlier byte or
line-ending comparisons in the snapshot; those are not publication approval.

The 189 entries whose original category was data/results, possible private
data, runtime/figure, Test-named or unclassified form a reproducible
snapshot-based candidate set. Eighty-seven have review rows and 102 do not. This
reconstructs a path set with the earlier totals; the old report did not
preserve the selection expression, so identity with its exact historical
denominator is not independently proved. Three are Test-named and were not
opened. No reviewed status is inferred from filenames or matching counts.
The three latest metadata-only decisions keep Controlled Few-Shot feature
caches and quotation-check output local because their producers may write
source text or quotation data; the output files themselves were not opened.
Five further Controlled Few-Shot files remain local and ignored: their producer
reads or writes source/candidate texts or mapping keys. Those files were not
opened.
The historical eight-source Dev LLM result was separately fingerprinted and
its aggregate matched against the stored archive. Its per-example identifier
hashes were not displayed and the detailed file remains local-only.
The historical paired 75-source sensitivity result was inspected for aggregate
export only; per-author values, identifiers and input hashes remain local. The
separate per-source file was classified from its producer and not opened. The
Train split attribution follows the historical producer, not an independently
verified split key.
Ten FS96/FS209 output paths are kept local and ignored based on their producer
or unverified provenance. FS209 producers use mixed splits including Test;
none of those outputs was opened for this classification.
Eight historical Fixed Template inputs and detailed outputs are likewise
kept local and ignored after inspection of their producers and consumers; the
files were not opened, and their actual contents remain unverified.
Fifteen further template-repair inputs and outputs are local-only and ignored:
their producers or consumers identify individual texts, keys, predictions or
numeric traces. One is used for mixed holdout rewrites. The files were not opened.
Seven Uniform Style outputs are also local-only and ignored, based on their
producer-defined text, mapping, per-source prediction or mixed-split roles;
their actual files were not opened.
Nine independent AI-decision and disagreement files are local-only and ignored;
their roles were determined from the consumer or path metadata, not by opening
the files. AI decisions are not human validation.
Seven method-development artifacts are also local-only and ignored, based on
their producer-defined individual review, text, mapping and prediction roles;
the files themselves were not opened.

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
