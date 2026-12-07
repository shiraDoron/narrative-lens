# Reproducing the Train-only algorithm selection

All commands run from the repository root in the existing Python 3.11 environment.
The source-bearing Train join and per-source outputs live under ignored
`local/algorithm_selection/`; they must not be committed. The join is verified by
its manifest before use and contains 96 Train sources only. Do not substitute a
mixed archive or open Test.

## Nested linear comparison

The experiment uses `EXP-ALG-COMBINED-001`. Its frozen configuration is
`configs/algorithm_selection_combined.json`. The input prep script accepts only
the previously fingerprinted Model 1 Train export and physically filtered
Train/Dev artifacts; it rejects unexpected hashes, split labels or schemas.
After the 96-source local file and manifest have been prepared, run:

```powershell
$env:PYTHONPATH = "src"
python experiments/algorithm_selection/run_nested.py `
  --train-only local/algorithm_selection/train_only.csv `
  --manifest local/algorithm_selection/train_only.manifest.json `
  --out results/algorithm_selection/combined_method_nested_fold_auc.json `
  --local local/algorithm_selection/reproduction_run
```

Use a fresh local output directory for each reproduction. The script verifies
the Train-only hash, exact schema and 96 unique source IDs. It runs 24 outer
Leave-Pair-of-Authors-Out folds. Candidate selection is nested inside each
outer fit partition, with C fixed at 1 and Combined parameters selected by
inner pooled Macro-F1, breaking ties by Brier. No Development or Test metric
enters selection.

The JSON reports two AUC estimands: AUC on probabilities averaged for a source
across overlapping held-out folds, and unweighted mean AUC across the 24 outer
folds. Use `mean_fold_auc` when comparing to the prior Model 1 headline. The
row-level and fold-level predictions are written only to the local directory.

## Author and mask recovery

```powershell
$env:PYTHONPATH = "src"
python experiments/algorithm_selection/run_author_probe.py `
  --train local/algorithm_selection/train_only.csv `
  --manifest local/algorithm_selection/train_only.manifest.json `
  --nested results/algorithm_selection/combined_method_nested_fold_auc.json `
  --out results/algorithm_selection/combined_method_author_probe.json
```

The author probe uses five stratified Train folds where the author classes are
shared across fit and held rows. It is a closed-set identity diagnostic, not
unseen-author generalization. The explicit mask is directly observed, so its
perfect reconstruction score is tautological; only the separate content-only
mask probe tests whether the presence pattern can be inferred from content.

## Local LLM pilot

`EXP-LLM-COMBINED-001` uses an already available local Qwen 2.5 0.5B Instruct
Q8_0 GGUF and llama.cpp server. Pass local binary paths using the same existing
runtime; the script starts a loopback-only server, writes prompts and
source-level predictions only under the ignored local directory, and shuts the
server down in a `finally` block. It uses one fixed outer Train fold and two
shared fit examples. The public aggregate includes model/server/template hashes
and counts of distinct prompts and representations, not individual input hashes,
prompt text or source identifiers. This is a prompt-level portability pilot;
it does not implement continuous TF-IDF
feature weighting.

## Tests and integrity

```powershell
$env:PYTHONPATH = "src"
python -m pytest -q tests/test_anchored_evidence.py tests/test_algorithm_selection.py
ruff check experiments/algorithm_selection tests/test_algorithm_selection.py
```

The nested-fit feature cache is keyed on both fit and held IDs. This prevents
test-side transforms and mask arrays from being reused across distinct nested
folds that share a fit set. Its regression test exercises different held-set
sizes for the same fit IDs. Exact code, input, configuration, aggregate output
and private-output hashes are in each `EXP-*.manifest.json` under
`results/algorithm_selection/`.
The preliminary pooled result used the earlier code commit recorded in its
manifest. For the LLM pilot, the manifest retains the execution-time publisher
hash and original result hash separately from the current privacy-filtered
publisher and aggregate hashes. The original Model 2 branch contains
individual prompt hashes and is not merged as a parent by this intake.
