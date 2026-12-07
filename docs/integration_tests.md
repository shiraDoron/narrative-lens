# Integration checks — 2026-12-07

## Public-tree privacy and CI preparation

The closed-Test offline suite passed **148 tests and 4 subtests** after
filtering additional Train/Dev per-author and per-source results and review
identifiers. The selected changed Python files passed Ruff; the historical
mechanisms script retains pre-existing Ruff findings. Synthetic tests verify
that the publishers omit individual fields and keep aggregate metrics.
All **3,350** metric rows matched the previous registry exactly after CSV
serialization. Historical execution hashes were retained, with separate
current publication-replacement hashes. Private originals were copied and
SHA-256 verified before filtering; private checksum manifests record the copies.
No research experiment, Test data or mixed archive was opened or run.

GitHub CI at `165e08e` failed during collection because the workbook dependency
`openpyxl` was not declared in the dev extra. The dependency was added to the
project configuration and pinned requirements; four targeted workbook tests
passed locally. This is not a claim that the hosted CI rerun passed.

## Final Model 2 intake

The full closed-Test offline selection passed **145 tests and 4 subtests**;
Ruff passed on the intake code, registry publishers and changed tests. An
initial single-process run exposed a collision between unrelated historical
modules both named `run`; the evaluation test now confines the legacy import
to its own test context, and the complete suite passes together.

The 270 prior experiment rows and 3,233 prior metric rows were unchanged;
four distinct experiment IDs and 117 aggregate metric rows were added. The
new metric rows were compared exactly with the Model 2 handoff. The filtered
LLM aggregate was checked against the original with only `input_hashes`
removed; its manifest preserves both checksums. The current publisher emits
counts rather than individual prompt hashes, covered by a synthetic test.
The final nested-manifest execution code fingerprints matched; the preliminary
run references an earlier version, while the LLM publisher differs solely
from the historical execution version after privacy filtering. These are
integrity checks, not reruns of the research experiments or a rights clearance.
No Test data or mixed archive was opened.

## AI agreement privacy cleanup

The previously tracked AI agreement summary contained four groups of
individual duplicate identifiers. After a private checksum-verified backup,
the current tracked summary retains the count only and every other aggregate
field remains unchanged. Synthetic regression checks that future summaries do
not include duplicate-group IDs; the decision and disagreement files remain
local-only. The closed-Test offline suite passed **134 tests, 4 subtests**;
Ruff passed on the updated publisher and tests. This does not remove identifiers
from historical Git objects.

Two external-Development aggregate files were separately backed up and stripped
of per-author details; the remaining aggregate fields were compared exactly
with their originals. Their producers now write the per-author data only under
ignored local storage. Synthetic tests exercise both publishers and verify the
separate replacement hashes in the historical archive manifest. Historical
manifest hashes still describe the original archive tree, not the four modified
current files.

## Historical paired Train aggregate

The offline integration suite passed **133 tests, 4 subtests** using the
previously documented closed-Test selection. Ruff passed for the changed
exporter, inventory and registry scripts and their tests. The new exporter
was independently compared with the historical local result: retained
aggregate values matched, while author breakdowns, source identifiers and
input hashes were omitted. The registry has 270 entries and the metric
registry 3,233 rows, including 16 paired Train aggregate counts. No historical
experiment was rerun, and Train attribution follows the producer's check,
not independent revalidation of the private split.

## Train audit cleanup

The targeted synthetic audit, publisher and registry tests passed: **15
passed**. Ruff passed for the modified audit scripts, registry scripts and
tests. The full previously documented offline integration suite also passed:
**128 passed, 4 subtests**. The two Train per-text files were verified against separate local
backups; each aggregate-only JSON was checked for equality with its original
except for the omitted `per_text` field. The metric and experiment registry
source pointers were updated without changing numeric values. No experiment,
Test dataset or mixed archive was opened in this checkpoint.

## Restricted-source cleanup

The 21 owner-approved restricted inputs were copied as opaque bytes and their
SHA-256 hashes checked against the sources; no content was displayed, decoded,
analyzed or used in research. A separate local manifest records the hashes.
All 21 index removals match the per-path dependency manifest; the originals
remain in place and all 23 inventoried restricted paths match targeted ignore
rules. The 270-row experiment registry and 3,217-row metric registry remain
present, and none of their source fields points to the 21 removed files.
The offline integration suite passed **129 tests, 4 subtests** after correcting
a Windows newline issue in the new synthetic ignore-rule test. Ruff passed for
the inventory and registry code.

For the subsequent historical-code intake, 27 previously unreviewed code
paths were compared without reading dataset files. The distinct historical
LLM script was copied byte-for-byte, parsed as Python and not executed. The
other distinct version of `evidence_v2.py` was verified in an integration
ancestor commit. This does not certify unresolved local data or documents.
Each of these 27 paths was subsequently re-compared and individually linked to
its experiment and tracked or historical counterpart in the review ledger;
this is a partial comparison, not a full research or rights audit.
The fingerprinted historical eight-source Dev LLM result was also checked
against the stored aggregate; its per-example identifier hashes were not printed.

These are checks of the integrated working tree, not certification of every
historical experiment or its data permissions. The integration checks did not
open a final Test dataset. Synthetic tests include mock records named Test,
not real Test data. See the mixed-archive caveat below.

| Check | Result | Scope |
| --- | --- | --- |
| `tests/` plus V2 and Fixed Template tests | 117 passed, 4 subtests passed | Offline; synthetic fixtures and config files; Python 3.11 |
| New local-inventory and registry regressions | 3 passed | Included above; synthetic temporary files and Git repository |
| Core imports | Passed | `neutralization` loader, V3, semantic mask, structural module and `narrative_lens.config`; `PYTHONPATH=src` |
| Ruff | Passed | Changed indexing/inventory scripts, inventory test and archived LLM script |
| Structural manifests | 28 checks passed | Four manifests; normalized code hashes and metric path existence, not private-data hashes |
| Experiment registry | 243 distinct IDs; 0 missing local code paths | 210 records explicitly unverified |
| Metric registry | 3,188 entries; 24 latest entries match publisher output and aggregate source paths | Not a full numerical audit |
| Model 2 archive and new manifests | 83 distinct normalized hash checks passed | Historical code, aggregate files and handoff; BOM removed and CRLF normalized to LF; no private data hashes read |
| Model 2 tag updates | 8 annotated tag targets verified; 6 representative artifacts checked | Not full reproduction or privacy review |
| Remote tag objects | 27 research tags match origin; one local archive tag absent remotely | Pre-clean archive not published pending rights/privacy review |
| Research branch ancestry | 8 named/remote histories present | Local Git ancestry, not content-rights approval |
| Research tags | 17 representative artifact paths present | One representative artifact per annotated tag; not full reproduction |
| Raw data and review-key history | Paths found in public history | Content/rights not verified; main merge blocked |
| Historical Test access | Unsafe historical loaders identified | No complete loader audit; no full experiment replay |

Commands run from the integration worktree:

```powershell
$env:PYTHONPATH = (Join-Path (Get-Location) 'src')
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
python -m pytest -q tests artifacts\experiments\narrative_semantic_decomposition\advanced\test_evidence.py artifacts\experiments\narrative_semantic_decomposition\advanced\test_fixed_template_review.py
python -m ruff check experiments\evaluation_repro\inventory_local.py experiments\evaluation_repro\build_registry.py experiments\evaluation_repro\publish_metrics.py tests\test_inventory_local.py artifacts\experiments\narrative_semantic_decomposition\advanced\llm.py
```

Full reproduction was not attempted because
historical scripts can read combined Test inputs and private inputs are not
present in this worktree. Model weights and data were not downloaded.
The [LLM replay checkpoint](../artifacts/experiments/narrative_semantic_decomposition/advanced/llm_historical_replay_checkpoint.json)
reports two of five arms reproduced by the other workstream; this integration
did not rerun them.
The later Fixed Template report discloses an initial mixed-archive read outside
the permitted Train/Dev split. The final workflow used prefiltered inputs, but
whether that earlier pass opened final Test records has not been independently
verified; these checks did not inspect that archive.

## Closure review update

The targeted offline suite for inventory, registry, workbook, loader, V2 and
Fixed Template returned **24 passed, 4 subtests**. Ruff passed for the modified
inventory/registry code and their tests. Syntax parsing passed for the retained
historical export script; it was not run and its private inputs were not read.
All 25 identified Model 2 handoff experiment IDs were present, known registry
code paths existed, and CSV shapes and new documentation links passed. The
Pylance service could not access the separate integration worktree; Python AST
parsing and the targeted tests were used instead. No LLM replay was run.

The separate earlier preparation manifest establishes that 70 Test corpus
records were read and discarded. This is distinct from the integration tests
above, which did not open Test. See [exposure assessment](test_exposure_assessment.md).

## Artifact preservation milestone

### Closure review follow-up

From the follow-up worktree at `238cf8a`, the offline integration command above
completed with **119 passed, 4 subtests passed** in 165.36 seconds; Ruff
reported **All checks passed** for the listed files. These checks used the
repository's synthetic/offline suite. No experiment, historical loader, Test
record, or mixed archive was opened or executed. Earlier hash and replay
results below remain historical checkpoints, not fresh reruns. See the
[closure remainder](closure_remainder_20261207.md) for the unmatched 169
artifacts, reproducibility distinctions and release blockers.

The latest targeted offline run of inventory, registry, V2 and Fixed Template
tests returned **18 passed, 4 subtests**; Ruff passed for the inventory and
registry scripts and tests. The later Controlled Few-Shot aggregate JSON files
were parsed and their staged blobs matched the originals byte-for-byte; the
archived historical programs were not executed. The registry has 267 entries;
an entry with a local-only result pointer does not mean that result is public
or reproducible. The 79 code/document paths and 20 of 189 other paths are
individually recorded in [the review](artifact_review_20261207.csv); 169
other paths have not received individual review.

The document review additionally read two short quotations from a mixed
Validation/Test historical AI-audit report. Their individual split is unknown,
so exposure to Test text in this review cannot be excluded. No Test corpus or
split key was opened for this review. The report also describes historical AI
preservation assessment of 70 Test pairs; see the exposure assessment.

## Model 2 intake and metadata reconciliation

- Offline `tests/` plus Model 2 evidence, Fixed Template, Train diagnostic and
  separated-replay tests: **125 passed, 4 subtests**. No historical loader or
  final Test was run.
- Ruff passed for the changed registry, metric-publisher and local-inventory
  scripts and their tests. The inventory reads metadata and the prior manifest,
  not local artifact contents.
- The experiment registry has 270 unique IDs and no missing known tracked
  code paths. The metric registry has 3,217 rows, including 29 new aggregate
  rows for the three Model 2 follow-ups.
- All 30 local research tag objects match origin. Both Model 2's `f007d98`
  and `origin/thesis-hardening` are ancestors of the integration merge.
- The rebuilt local manifest has 307 snapshot paths, all currently present
  and in source-worktree Git status. This is path existence, not a byte,
  sensitivity, rights or ignored-store audit.

```powershell
$env:PYTHONPATH = (Join-Path (Get-Location) 'src')
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$p = 'artifacts\experiments\narrative_semantic_decomposition\advanced'
python -m pytest -q tests "$p\test_evidence.py" "$p\test_fixed_template_review.py" "$p\test_protector_train_diagnostic.py" "$p\test_replay_split.py"
python -m ruff check experiments\evaluation_repro\build_registry.py experiments\evaluation_repro\publish_metrics.py experiments\evaluation_repro\reconcile_local_inventory.py tests\test_build_registry.py tests\test_publish_followup_metrics.py tests\test_reconcile_local_inventory.py
```

## Candidate cleanup checkpoint — 2026-12-07

The candidate tree was filtered using the existing path inventories and a
conservative filename / file-type screen. The 43 paths explicitly marked
`not_individually_reviewed` were copied to an owner-local opaque backup,
SHA-256 verified, and removed from the candidate index. A further 397
sensitive-path/type matches were backed up; 394 were removed, while three
manifest-whitelisted aggregate replacements were restored. The backup
manifests and aggregate hashes are recorded in `privacy_rights_assessment.md`;
no file content is included here. The full local suite passed: 135 tests in
98.25 seconds with `PYTHONPATH=src;experiments`.

These removals reduce what the squash snapshot would publish; they do not
prove that every remaining item is rights-cleared. The 21 identified paths in
existing public `main` history and prior public Test-related exposure remain a
separate historical issue. Squash does not rewrite that history. No Test data
or mixed-split archive was opened in this checkpoint.



## Final main verification - 2026-12-07

PR #2 was squash-merged at `0020f67047d6ea712ec3e964ac2f2884634abfd6`. The post-merge documentation commit `c49375f5be80b795371d0081f4fe5df33d4bfdd8` passed GitHub Actions run `47909086178`; the complete CI job succeeded. The annotated central tag `thesis/consolidated-research-v1` points to `c49375f` and was verified on `origin`. The local suite passed 135 tests. Branch/worktree deletion followed verified opaque backups and a 100-ref pre-prune Git bundle; details and hashes are in `closure_remainder_20261207.md`.
