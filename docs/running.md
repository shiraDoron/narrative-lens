# Running the project

## Execution status

| Status | What is available | Requirements and limits |
| --- | --- | --- |
| Safe in a clean clone | Read [aggregate results](../results/metrics_registry.csv); run [synthetic controls](selective_neutralization.md#synthetic-controls-and-reproduction). | Reading needs no setup; tests need the installed Python environment. No private corpus, model, Test or training. The controls were checked in an existing checkout, not independently in a fresh clone; they do not reproduce real-text findings. |
| Requires approved local inputs | [Train-only combined comparison](algorithm_selection.md); [historical LLM aggregate replay](../artifacts/experiments/narrative_semantic_decomposition/advanced/LLM_FRESH_REPLAY_HE.md). | Supply the experiment-specific verified split-separated inputs, manifests and dependencies; availability and exact reproduction are not guaranteed. Keep individual outputs local. |
| Historical; do not run now | The [historical training and holdout commands](#historical-cli-commands--training-holdouts-and-data-collection) and the [original LLM loader](../artifacts/experiments/narrative_semantic_decomposition/advanced/llm_historical_checkpoint.py). | They can read mixed data, train, overwrite files, evaluate holdouts or call external services. They are not authorized while Test is closed. |

## Read and check without training

Read the [experiment index](../EXPERIMENT_INDEX.md),
[research status](../FINAL_RESEARCH_STATUS_HE.md) and
[aggregate metrics](../results/metrics_registry.csv) without running a model
or accessing private data. After setup below, the following exercises
synthetic fixtures only; it is not a research reproduction:

```powershell
python -m pytest -q tests\test_selective_neutralization.py
```

The final Test is closed. The historical commands below are preserved for
provenance, **not recommended next steps**: they can train models, overwrite
outputs, evaluate holdouts, read mixed-split data or contact external services.
Do not run them while Test is closed without first auditing their inputs and
obtaining the necessary authorization. See the [reproduction guide](reproducibility.md).

## Setup

Run commands from the **repository root** (the directory containing `pyproject.toml`), after cloning and entering it. Use Python 3.11 for the active style-study environment. Choose the setup block for your shell; after activation, `python` refers to this environment.

Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
$env:SETUPTOOLS_USE_DISTUTILS = "stdlib"
python -m pip install -e ".[dev]"
```

Linux/macOS Bash:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
```

Alternatively, `python -m pip install -r requirements.txt --extra-index-url https://download.pytorch.org/whl/cpu` installs the pinned dependency set validated on the original CPU-only Windows environment. It is not a portability guarantee for every platform. If activation is unavailable, invoke `.venv/Scripts/python.exe` (Windows) or `.venv/bin/python` (Linux/macOS) directly.

See `requirements.txt` for notes on the CPU-only `torch` build and the optional/Colab-only
extras (Gemini/Telegram/translation packages, `pip install -e ".[datacollection]"`), which are
only needed for the original data-collection scripts. See `pyproject.toml` for the full
dependency declaration and [`configs/README.md`](../configs/README.md) for the YAML config
philosophy.

## Reproduce the Train-only score-repair comparison

`EXP-SIGNAL-REPAIR-TRAIN-001` requires the approved private Train CSV and
manifest, AI evidence and AI role files; a public clone alone cannot reproduce
it. The runner checks the Train fingerprint, source IDs, spans and frozen
protocol. It does not open Development or Test. The recorded execution used
Python 3.11.9, NumPy 2.2.5, SciPy 1.17.1 and scikit-learn 1.9.0. Other versions
may differ. See the [design and success rule](selective_neutralization.md#prespecified-repair-comparison-exp-signal-repair-train-001)
before running. From the repository root in PowerShell, with authorized inputs:

```powershell
$env:PYTHONPATH = "src"
$env:OPENBLAS_NUM_THREADS = "1"
$env:OMP_NUM_THREADS = "1"
$base = "local\recovered\20261208"
$lock = "local\signal_repair_protocol_lock.txt"
# Create a fresh local protocol lock; Python's x mode refuses to overwrite it.
python -c "from pathlib import Path; from experiments.algorithm_selection.run_signal_repair import protocol_text; Path(r'$lock').open('x', encoding='utf-8').write(protocol_text(Path('docs/selective_neutralization.md')))"
if ($LASTEXITCODE -ne 0) { throw "Protocol lock creation failed" }
foreach ($seed in @(7, 19)) {
    $out = Join-Path $env:TEMP "signal_repair_seed_$seed.json"
    if (Test-Path $out) { throw "Choose a fresh output path: $out" }
    python -m experiments.algorithm_selection.run_signal_repair `
        --train "$base\converted\train_only.csv" `
        --manifest "$base\converted\train_only.manifest.json" `
        --evidence "$base\frozen_inputs\train_blind_roles\model1_ai_train96_evidence_adjudicated_for_runner.json" `
        --roles "$base\frozen_inputs\train_blind_roles\model1_ai_train96_roles_adjudicated_for_runner.json" `
        --protocol $lock --seed $seed --out $out
    if ($LASTEXITCODE -ne 0) { throw "Experiment failed for seed $seed" }
}
```

The two outputs are aggregates; inspect them for privacy before publication.
Never commit the inputs, annotations, source-level data or predictions.
The lock must match the prespecified section exactly. Results are exploratory;
AI evidence is not human validation.

## Historical CLI commands — training, holdouts and data collection

These are archival examples, not safe verification commands. In particular,
the random split trains and evaluates a test split; the generalization commands
train and evaluate held-out authors or topics. Some loaders may read mixed
inputs before splitting. Collection commands access external services.

Package entry points run **from the repository root** as modules (`python -m
narrative_lens...`); standalone experiment scripts use `python path/to/script.py`. Do not run from inside `src/` or `experiments/`, since internal paths
(`data/raw/...`, `models/...`, `artifacts/...`) are relative to the project root.

```bash
# Train (config.py's MODEL_TYPE by default, or pick one explicitly):
python -m narrative_lens.train --model baseline_fusion
python -m narrative_lens.train --model sbert_only
python -m narrative_lens.train --model hybrid

# Optional: reference a versioned config file + explicit seed (see configs/README.md):
python -m narrative_lens.train --config configs/default.yaml --seed 42

# Generalization splits (any --model works with any --split):
python -m narrative_lens.train --model hybrid --split random                                   # default
python -m narrative_lens.train --model hybrid --split leave_one_topic --held-out-topic 12      # LOTO
python -m narrative_lens.train --model hybrid --split leave_one_author --held-out-author IDF   # LOAO

# Build the cross-model comparison table (artifacts/tables/model_comparison_results.json):
python -m narrative_lens.evaluation.compare_models

# Fit/refresh the topic model (see --help for all flags; safe to inspect, never trains):
python -m narrative_lens.train_topics --help

# Omitting all flags preserves the original hardcoded behavior exactly (bare BERTopic(), no
# explicit seed) - matching the existing pinned saved_topic_model_soft_v2's provenance:
python -m narrative_lens.train_topics

# Optional: reproducible re-fit with an explicit seed/min_topic_size/embedding model/output path
# (see configs/topic_model.yaml) - NOT bit-identical to the default above (opts into a seeded UMAP):
python -m narrative_lens.train_topics --config configs/topic_model.yaml --seed 42 --output-path models/saved_topic_model_experiment

# Unsupervised agenda/rhetoric/ideology profiling (independent of the trained classifier):
python -m narrative_lens.features.analyze_agendas
python -m narrative_lens.evaluation.check_agenda_coverage

# Data collection (requires the relevant secret below):
python -m narrative_lens.data.build_twitter_dataset
python -m narrative_lens.data.build_telegram_dataset
```

## Historical reproduction examples — do not run while Test is closed

The historical project's research focus moved from "which architecture wins on a random split" to "does
the classifier generalize to an unseen author, or does it rely on an author-identity shortcut"
(see [`EXPERIMENTS.md`](archive/root-history/EXPERIMENTS.md)'s "Research storyline" table and §18–§28). These 3
examples illustrate that historical context. They are not a current reproduction
recommendation and require access to the original inputs:

1. **Random-split baseline** (fast, a few minutes on CPU):
   ```bash
   python -m narrative_lens.train --model sbert_only --split random
   ```
   Runs/overwrites: `data/cache/cached_features_sbert_only.pt`,
   `models/best_model_sbert_only.pth`. What it does: trains the plain-SBERT classifier on a
   standard random train/val/test split and prints test-set Accuracy/Macro-F1. Expected
   qualitative outcome: performance in the same range as the other `--model` choices
   in-distribution — this step alone does **not** show any generalization problem (see
   [`docs/results.md`](results.md) for the frozen, already-measured comparison numbers).

2. **Unseen-author (LOAO) evaluation** (slow — a full feature-extraction pass over the whole
   corpus is required per held-out author, documented at several hours wall-clock on a CPU-only
   machine; see [`EXPERIMENTS.md`](archive/root-history/EXPERIMENTS.md) §18 for the original timing note):
   ```bash
   python -m narrative_lens.train --model baseline_fusion --split leave_one_author --held-out-author IDF
   ```
   Runs/overwrites: a new `data/cache/cached_features_*_loao_IDF.pt`, a new checkpoint under
   `models/`. What it does: trains from scratch with every post by `IDF` held out entirely, then
   reports recall on that author's held-out posts. Expected qualitative outcome: recall well
   below the random-split Zionist F1 reported in `docs/results.md` — the generalization gap
   documented in [`EXPERIMENTS.md §18`](archive/root-history/EXPERIMENTS.md#18-narrative-classification-leave-one-author-out-loao-generalization-test).
   If you don't want to wait for a fresh training run, the already-computed, frozen numbers for
   this exact command are in `artifacts/experiments/narrative_ablation_loao/` and EXPERIMENTS.md
   §18-§19.

3. **Author-signature diagnostic** (fast — fits a Decision Tree on cached features, no
   SBERT/BERTopic re-inference):
   ```bash
   python experiments/author_generalization/narrative_author_signature_diagnostics.py
   ```
   Note: this script has no CLI flags - it runs its full analysis unconditionally when invoked
   (no `--help`/dry-run mode), per this project's convention for one-off research scripts; it
   does not modify any production model/checkpoint. What it does: tries to predict *which
   specific author* wrote a text using only surface-level style features (text length,
   punctuation, mentions), both globally and within each single fixed narrative. Expected
   qualitative outcome: author-identification accuracy far above the majority-class/chance
   baseline in every narrative — direct evidence that narrative labels partly encode *who wrote
   it*, not just *what it says* (frozen numbers in
   [`EXPERIMENTS.md §27`](archive/root-history/EXPERIMENTS.md#27-author-signature-diagnostics-does-the-text-itself-identify-its-author-decision-tree)
   and `artifacts/experiments/narrative_author_signature_diagnostics/`).

## Reproducing the experiments in `EXPERIMENTS.md`

Most historical experiments documented in [`EXPERIMENTS.md`](archive/root-history/EXPERIMENTS.md) have code under
`experiments/{topic_modeling,feature_ablation,author_generalization}/`.
These scripts require the same input and split-safety review as the examples above. See
[`experiments/README.md`](../experiments/README.md) for the full list and what each folder covers.

## Historical style follow-up reproduction

Start with the [research status](../FINAL_RESEARCH_STATUS_HE.md); select the
historical version in the [artifact index](../artifacts/README.md#style-follow-up-navigation).
Reading committed reports requires no model runtime. Historical reproduction
requires authorized inputs and a split audit; it is not an instruction to run.

| Task | Required inputs | Output / guide |
|---|---|---|
| Audit the latest external review | Committed new-review CSV, frozen `comparison_30.csv`, earlier external-review `summary.json`; standard Python only | Per-row classifications, separate Borderline CSV, `summary.json`, audit and reports in the new-review directory; command below |
| Recompute prompt/style reports | Frozen generated rewrites, old/new comparison inputs, saved automatic scores, original train feature reference; existing study ML environment | [30-train local guide](../artifacts/experiments/style_intervention_v2_20261026/train_prompt_revision_30_20261101/README.md) lists each stage and outputs |
| Reproduce generation / semantic screening | Pinned Qwen GGUF + llama.cpp runtime from the predecessor, cached MPNet/DeBERTa/NER models, protocol settings, Python/ML dependencies | [V2 guide](../artifacts/experiments/style_intervention_v2_20261026/README.md) and [runtime setup](../artifacts/experiments/verified_human_style_followup_20261026/README.md); keep a new versioned directory for fresh generation |

The historical import command below writes derived review tables and documentation.
Its required detailed inputs may be local-only; do not run it without checking
their authorization and preserving existing outputs. It makes no LLM call,
generates no text and performs no training:

```bash
python artifacts/experiments/style_intervention_v2_20261026/train_prompt_revision_30_20261101/external_llm_review_20261101/import_review.py
```

Expected checks: 30 unique matching IDs, all train; meaning 10 Yes / 15 Borderline / 5 No; style 30 Yes; TP 19 / FP 5 / TN 5 / FN 1 relative to this LLM. Inputs and existing human-review fields remain unchanged. [Import contract and provenance limits](../artifacts/experiments/style_intervention_v2_20261026/train_prompt_revision_30_20261101/external_llm_review_20261101/README.md).

Model weights, runtime binaries, publisher HTML snapshots, embeddings, NLI resume caches and checkpoints are not all committed. Existing generation orchestration was executed on Windows with its recorded llama.cpp executable; Linux/macOS generation is **not verified as copy-and-run**. Reproducing imported ratings means recomputing their summaries, not recreating the external model's judgments. **External LLM Review ≠ Human Validation**; Human Validation of this follow-up is Pending.

## Environment variables (secrets)

No secrets are hardcoded in the source code. Set the following environment variables before
running the relevant script:

| Variable | Used by | Purpose |
|---|---|---|
| `GEMINI_API_KEY` | `data/build_ai_dataset.py`, `topic_modeling/llm_topic_refiner.py` | Google Gemini API access |
| `TWITTER_AUTH_TOKEN` | `data/build_twitter_dataset.py` | X/Twitter `auth_token` cookie for scraping |
| `TELEGRAM_API_ID` / `TELEGRAM_API_HASH` | `data/build_telegram_dataset.py` | Telegram API credentials |

PowerShell example:

```powershell
$env:GEMINI_API_KEY = "<your-key>"
$env:TWITTER_AUTH_TOKEN = "<your-auth-token-cookie>"
$env:TELEGRAM_API_ID = "<id>"
$env:TELEGRAM_API_HASH = "<hash>"
```
