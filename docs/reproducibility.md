# Reproducing the evaluation

## Historical operational files

Superseded workflow notes, handoffs and run logs were copied to the ignored
`local/research_operations_archive/`, retaining their original relative paths.
The local `checksums.csv` records SHA-256 values; the directory is restricted
to the current Windows user and SYSTEM. The archive is not included in fresh
clones. Historical manifests and Git commits retain their original execution
provenance; a later archived document version need not match a historical hash.
The research methods and aggregate results remain in the tracked reports.

## Local model artifacts

The [model manifest](local_model_weights_manifest.csv) lists 190 historical
model checkpoints and parameter files removed from the tracked publication
tree. Originals remain at their relative paths in the integration worktree and in a restricted
checksum-verified backup. Restore an authorized file from that backup to the
same relative path after verifying its SHA-256 against the private backup
manifest. These model artifacts remain in public history; removing them from
the current tree does not revoke historical access.
Historical topic-model comparison and matched-event scripts, including
`experiments/topic_modeling/experiment_a_min_topic_size.py` and
`artifacts/experiments/matched_event_eval/build_suites.py`, reference these
model directories. Their runs require the corresponding authorized local
artifacts and other historical inputs; availability is not a license to run
them against Test or mixed-split data.

## Audit metadata and aggregate outputs

The semantic audit and evidence recheck scripts write per-text metadata under
`local/semantic_audit/` by default. Keep these files private; their two
historical `results/` paths are also ignored. To produce a publishable
aggregate in addition to the local detail, pass `--aggregate-out` with
`results/semantic_audit/semantic_audit_aggregate.json` or
`results/semantic_evidence_recheck_aggregate.json`, respectively. The
aggregate excludes the entire `per_text` field; it does not convert an AI
annotation into human validation. These commands require the local Train-only
audit inputs and do not authorize reading a mixed dataset. Do not select an
output path for the detailed file outside private storage.
For this cleanup, the original two result files also remain in their ignored
historical paths and were backed up, with matching SHA-256, under the sibling
directory `thesis-private-backups-20261207/train-semantic-audits/` preserving
their repository-relative paths. The original hashes are
`3F48DE7531D657519005F4DB99B455DECC627CF03DD31FD4DB0F97CD358354D8`
and `125F2F0250271F763877C4EC1D51B615DAB09EA7A82D7F4E5EB3E89C2B184F55`,
respectively. This local backup is not a public release; its directory and
files now permit only the current Windows account and SYSTEM.

The historical Train/Dev author diagnostics, structural audit and V3 report
now publish aggregate fields without per-author or per-source records. The
corresponding producers retain detailed outputs under ignored `local/` paths;
they refuse to overwrite the newly introduced private summaries. To repeat a
run, preserve or rename the previous private summary first. The original
outputs and review documents are retained outside Git with checksum manifests
under `thesis-private-backups-20261207/train-semantic-audits/model2-blind-agreement/`.
The historical archive and structural manifests retain original execution
hashes separately from current publication-replacement hashes. No historical
experiment needs to be rerun to reproduce the filtered aggregate.

## Historical paired Train sensitivity aggregate

`train-paired75-local` has an aggregate-only result under
`artifacts/experiments/train_paired_sensitivity_20261129/extension75_aggregate.json`.
Its detailed `extension75_results.json` and `extension75_by_source.json`
remain local and ignored because they contain or may contain source identifiers
and per-author or per-source records. The historical producer checks that its
75 sources are Train, but neither the split key nor historical execution was
independently reverified. The checks are automatic, not human validation.

With the authorized local historical result and no mixed archive or key access,
the aggregate can be regenerated with:

```powershell
python experiments\evaluation_repro\publish_paired75_aggregate.py --source <private-extension75-results.json> --out <aggregate-output.json>
```

The exporter retains allowlisted aggregate fields and removes per-author
breakdowns, excluded source identifiers and input hashes. Never publish the
detailed input or use the historical analysis runner in a closed-Test session.
The output path must not already exist; the exporter refuses to overwrite it.

The historical Controlled Few-Shot `export_versions.py` reads and writes
local blind-review texts, rewrites and mapping keys. These five files are
ignored and remain local; obtain them only with the owner's authorization.
The producer was inspected, but the files themselves were not opened, so
their exact contents and current reproducibility remain unverified.

FS96 and FS209 detailed outputs are also local-only and ignored. Their
producers write individual predictions and source-linked numeric checks; the
FS209 producers additionally process mixed splits, including Test. Do not run
those historical producers or open their outputs during a closed-Test session.
The historical Fixed Template corpus, detailed reviews, predictions and QC
inputs are local-only as well; its original loaders may read mixed Test data.
Template-repair pilot cards, mappings, rewrites, individual predictions and
numeric traces are also local-only. Historical FS209 rewrite inputs include
mixed holdout data and must not be opened during a closed-Test session.
Uniform Style review packets, diagnostic pairs and detailed predictions also
remain local. Its historical loader reads mixed splits before filtering.
Method-development review packets, mappings, candidate texts and individual
selection predictions are local-only; their historical reports contain the
publishable aggregate context.

The historical AI label-agreement summary previously included four groups of
individual duplicate IDs. The tracked summary now retains only the group
count; all other aggregate fields are unchanged. The original is backed up
under `thesis-private-backups-20261207/train-semantic-audits/model2-blind-agreement/`,
with SHA-256 verified and access limited to the current Windows user and
SYSTEM. AI decision files and the disagreement queue remain local and ignored.
Previous Git commits still contain the original identifiers; this cleanup
does not rewrite history or establish human validation.
Two further historical external-Development summaries originally contained
individual author breakdowns. Their originals were backed up in the same
restricted directory as `external100_results.json.original` and
`supplementary_selection.json.original`; all remaining aggregate values are
unchanged. Current producers write author breakdowns only under the ignored
semantic `local/` directory. The [archive manifest](../artifacts/experiments/narrative_semantic_decomposition/model2_archive_manifest.json)
keeps the original archival hashes and separately records current replacement
hashes. These changes do not erase the old public Git objects.

## Restricted historical inputs

The four mixed-split raw CSVs and 17 review keys are local-only. The originals
remain in their historical paths in the integration worktree and are ignored;
their individually verified opaque backups are in the sibling directory
`thesis-private-backups-20261207-21/`, preserving the same relative paths.
`backup_manifest.csv` in that restricted directory records the source commit,
Git blob ID and SHA-256 for each backup. Access is limited to the current
Windows account and SYSTEM. The [path and dependency manifest](privacy_path_dependencies.csv)
lists candidate Python references; basename matches are not proof that each
script reads a particular key, and dynamic dependencies may be missing.

For an authorized fresh checkout, obtain the local-only inputs from the owner
and preserve their original relative paths. Do not publish them. In particular,
the original raw files contain mixed Train/Dev/Test data; their presence does
not authorize opening them or running historical loaders. Closed-Test research
requires physically separated Train/Dev data and audited loaders. Scraped
sources and prior annotation keys are not reproducible from code alone.

**Closed-Test warning:** some historical preparation scripts and the archived
template paths below read combined files before filtering. The commands below
are historical reproduction instructions, not verified safe commands for a
closed-Test session. Do not execute them until inputs are physically separated
and every loader has been audited. Automated checks are in `tests/`.

Use Python 3.11 and the software versions recorded alongside the results.
Run from the evaluation worktree root. Supply the existing private sanitized
integration data and optional historical rewrites by path.

```powershell
python -m pip install -r experiments/evaluation_repro/requirements.txt
python -m pytest -q tests/test_evaluation_repro.py
New-Item -ItemType Directory -Force local/evaluation
python experiments/evaluation_repro/legacy.py ../integration_wt/local/neutralization local/evaluation/legacy.json --nested --cache-discrete-mi
python experiments/evaluation_repro/parse_train.py --derived ../integration_wt/local/neutralization
python experiments/evaluation_repro/run.py --syntax-cache local/evaluation/syntax.json --derived ../integration_wt/local/neutralization --historical ../final_project/artifacts/experiments --legacy-cache local/evaluation/legacy.json
python experiments/evaluation_repro/build_registry.py
python experiments/evaluation_repro/publish_metrics.py
python experiments/evaluation_repro/diagnose_pooling.py
```

| Private input | Role |
| --- | --- |
| local/neutralization/cohort_train_dev.csv | Sanitized integration handoff, historical split, author group and labels. |
| local/neutralization/corpus_train_dev.jsonl | Original and frozen Few-Shot texts bound by source ID. |
| local/neutralization/representations.jsonl | Cached semantic claims and feature representation bound by exact text. |
| artifacts/experiments/style_intervention_v2_20261026/generated_rewrites.jsonl | Historical Paraphrase and Uniform text. |
| artifacts/experiments/fixed_template_20261130/corpus.jsonl | Fixed Template outputs bound by original-text SHA-256. |

See the base branch's preparation code at experiments/neutralization/prepare_data.py
for the sanitized handoff. The expensive V3 stage saves a private reusable
fold-prediction checkpoint. Use a separate checkpoint or regenerate after changing
any input or grid. The runner verifies source, label, author and fold coverage.
Row predictions and per-author scores are written under ignored local/evaluation.

Install spaCy 3.8.15 and the English transformer pipeline en_core_web_trf when
reproducing POS and dependency controls. The results record the pipeline version.
Those controls run on local CPU. To replay only the archived inner selections and
refit on each outer fold, add
`--frozen-v3-choices results/feature_noise_v3/aggregate.json`. This shortcut checks
all archived pooled V3 AUC values against the replay. The default path computes
the nested inner selections from scratch when its private cache is absent.

The legacy MI optimization reuses the archived sklearn score for equal
binary contingency tables. Omit its flag to run the original implementation.
The known-author probe uses an explicit one-versus-rest wrapper because the
legacy binary liblinear helper rejects multiclass labels in this sklearn version.

To verify the independent fits after reproducing the main table, keep the full
nested V3 calculations in local/evaluation/v3.json and rerun with
`--frozen-v3-choices results/feature_noise_v3/aggregate.json --v3-cache local/evaluation/v3_archived_replay.json`.
For the legacy check, use `--nested` without the MI cache for
local/evaluation/legacy_nested.json and with the cache for
local/evaluation/legacy_nested_fast.json. Then run
`python experiments/evaluation_repro/verify_reproduction.py`.
