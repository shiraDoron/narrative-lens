# `artifacts/`

Start with the [research status](../FINAL_RESEARCH_STATUS_HE.md) for current
findings. This page is a historical artifact index, not a current work plan.

## Style follow-up navigation

The status labels in this table describe the historical style follow-up at the
time of its reports, not the current research state. Historical results remain
valid only for their original scope; some detailed artifacts are local-only.

The current disposition below classifies each entry as historical evidence;
pending reviews are described as reported then and are not independently
reverified here. Reproduction links are archival, not permission to run mixed
inputs. See [execution status](../docs/running.md#execution-status).

Some historical links point to files absent from a fresh clone. Private inputs
may be excluded; other references may be obsolete. Consult the
[reproduction limits](../docs/reproducibility.md) rather than assuming that a
missing link authorizes restoring or opening its target.

| Experiment | Status when reported | Current disposition | Purpose | Main human-readable result | Artifacts | Reproduction guide |
|---|---|---|---|---|---|---|
| Earlier normalization (§28) | Closed | Historical evidence | Test style normalization on unseen social-media authors | [Lab notebook §28](../docs/archive/root-history/EXPERIMENTS.md#28-style-normalization-intervention-does-removing-author-specific-formattingstyle-signal-improve-unseen-author-generalization) | [Outputs](experiments/narrative_style_normalization_author_signature/) | [Guide](../docs/archive/root-history/EXPERIMENTS.md#reproducibility) |
| Controlled author-style pilot | Superseded by bylined-writer follow-up | Historical evidence | Separate rewriting effects from original text | [Report](experiments/author_style_controlled_20261026/final_research_report_he.md) | [Pilot directory](experiments/author_style_controlled_20261026/) | [Guide](experiments/author_style_controlled_20261026/README.md) |
| Verified-bylined-writer follow-up | Superseded by V2 | Historical evidence; labels were machine proposals | Explore two-narrative, author-disjoint evaluation | [Results](experiments/verified_human_style_followup_20261026/RESULTS_HE.md) | [Outputs](experiments/verified_human_style_followup_20261026/) | [Guide](experiments/verified_human_style_followup_20261026/README.md) |
| Style intervention V2 | Parent study; human validation pending | Historical evidence; validation not reverified | Strengthen normalization with unchanged preservation checks | [Central guide](experiments/style_intervention_v2_20261026/EXPERIMENT_GUIDE_HE.md) / [Final report](experiments/style_intervention_v2_20261026/FINAL_REPORT_HE.md) | [V2 directory](experiments/style_intervention_v2_20261026/) | [Guide](experiments/style_intervention_v2_20261026/README.md) |
| First External LLM Review (Old Normalized) | Closed | Historical AI review, not human validation | Diagnose old rewrites | [Review summary](experiments/style_intervention_v2_20261026/external_llm_review_20261101/EXTERNAL_LLM_REVIEW_SUMMARY_HE.md) | [Review directory](experiments/style_intervention_v2_20261026/external_llm_review_20261101/) | [Guide](experiments/style_intervention_v2_20261026/external_llm_review_20261101/README.md) |
| Train prompt revision, 30 texts | Generation and screening completed | Historical evidence | Original-only rewriting on a train diagnostic cohort | [Original / Old / New](experiments/style_intervention_v2_20261026/train_prompt_revision_30_20261101/COMPARISON_30_HE.md) | [Run directory](experiments/style_intervention_v2_20261026/train_prompt_revision_30_20261101/) | [Guide](experiments/style_intervention_v2_20261026/train_prompt_revision_30_20261101/README.md) |
| External LLM Review — New Normalized | Review import completed | Historical AI review, not human validation | Compare semantic/style judgments with guards; keep Borderline separate | [Report](experiments/style_intervention_v2_20261026/train_prompt_revision_30_20261101/external_llm_review_20261101/REPORT_HE.md) | [Classifications](experiments/style_intervention_v2_20261026/train_prompt_revision_30_20261101/external_llm_review_20261101/discrepancy_classification_30.csv) | [Guide](experiments/style_intervention_v2_20261026/train_prompt_revision_30_20261101/external_llm_review_20261101/README.md) |
| Prompt v3 + external comparison | Closed; motivated repair follow-up | Historical evidence | More constraints in one prompt did not establish improvement | [Paired review](experiments/style_intervention_v2_20261026/train_prompt_revision_v3_30_20261102/external_llm_review_20261102/V2_V3_EXTERNAL_REVIEW_COMPARISON_HE.md) | [v3 outputs](experiments/style_intervention_v2_20261026/train_prompt_revision_v3_30_20261102/) | [Guide](experiments/style_intervention_v2_20261026/train_prompt_revision_v3_30_20261102/README.md) |
| v2 semantic verification + minimal repair | Run completed; external review pending | Historical evidence; review status not reverified | Train-only two-stage intervention on fixed v2; process failures preserved | [Report](experiments/style_intervention_v2_20261026/v2_semantic_repair_30_20261102/REPORT_HE.md) | [Outputs](experiments/style_intervention_v2_20261026/v2_semantic_repair_30_20261102/) | [Guide](experiments/style_intervention_v2_20261026/v2_semantic_repair_30_20261102/REPRODUCTION.md) |
| ChatGPT Style Rewrite, 30 TRAIN texts | Automatic screening complete; independent review pending | Historical evidence; review status not reverified | Alternative generator; preservation/style signals only | [Report](experiments/chatgpt_style_rewrite_30_20261102/REPORT_HE.md) | [Comparison](experiments/chatgpt_style_rewrite_30_20261102/COMPARISON_30.md) / [Blind package](experiments/chatgpt_style_rewrite_30_20261102/REVIEW_PACKAGE_BLIND_30.md) | [Guide](experiments/chatgpt_style_rewrite_30_20261102/REPRODUCTION.md) |

**External LLM Review ≠ Human Validation.** Automated guards measure operational risks; model-generated labels are proposals; external LLM ratings are a separate diagnostic; only an actual human reviewer can supply Human Validation. No LLM import changes `human_verified=False`.

## How this fits together with `experiments/`, `models/`, and `EXPERIMENTS.md`

Four related-but-distinct locations, each with one job:

- **`experiments/`** (repo root) - most historical *code* that runs an experiment: one script per
  experiment/tool, organized by theme (`experiments/{topic_modeling,feature_ablation,
  author_generalization}/`). Newer style studies also keep versioned orchestration code beside their artifacts; use the local guide in the table above.
- **`artifacts/experiments/`** (this directory's `experiments/` subfolder, below) - the
  *generated* outputs of running that code: raw results.json files, confusion matrices, run logs,
  per-experiment summary CSVs, local protocols/reports and imported external reviews. Numerical regeneration uses frozen inputs and local guides; live collection, model downloads and external judgments are not all reproducible from code alone.
- **`models/`** (repo root) - saved model/checkpoint artifacts (`.pth` files, saved BERTopic
  model directories) produced by training runs. Binary, not human-readable; `artifacts/experiments/`
  is where the human-readable metrics/results *about* those checkpoints live.
- **[Research status](../FINAL_RESEARCH_STATUS_HE.md)** summarizes current
  findings and limitations; the **[experiment index](../EXPERIMENT_INDEX.md)**
  locates experiment records and evidence. **[EXPERIMENTS.md](../docs/archive/root-history/EXPERIMENTS.md)**
  is the chronological historical narrative, not a universal authority over
  individual runs.

If accounts disagree, compare the dated protocol, manifest and available
results for the same experiment and cohort. Record unresolved discrepancies;
do not assume that any summary automatically overrides underlying evidence.

## Contents of this directory

Generated analysis outputs, split by purpose:

- **`tables/`** - curated, small comparison tables meant to be read directly (cross-model
  comparison, agenda-coverage counts). Produced by `narrative_lens.evaluation.compare_models` and
  `narrative_lens.evaluation.check_agenda_coverage`.
- **`agenda_profiling/`** - all output of `narrative_lens.features.analyze_agendas` (per-narrative
  agendas, rhetoric, ideology, style, keyword, similarity, and per-account diversity CSVs + 2 PNG
  charts + a text summary report).
- **`experiments/`** - raw, per-run/per-experiment result dumps: confusion matrices and split
  summaries from `narrative_lens.train`, run logs, and one subfolder per experiment/tool, named
  after its producing script (e.g. `narrative_ablation_loao/`, `narrative_entity_shortcut/`,
  `narrative_stance_entity/`, `profiler_prototype/` - see `experiments/*/*.py`'s
  `REPORT_DIR`/`OUT_DIR` constant for the exact mapping). Most come from a script under
  `experiments/<theme>/` (methodology documented in [`EXPERIMENTS.md`](../docs/archive/root-history/EXPERIMENTS.md) and
  `experiments/README.md`); the `narrative_audit/` folder instead comes from the label-quality
  audit scripts in `src/narrative_lens/data/audit_*.py` / `analyze_human_validation.py`
  (documented in [`docs/label_quality_audit.md`](../docs/label_quality_audit.md) and
  [`docs/narrative_definitions.md`](../docs/narrative_definitions.md)). This list is not
  exhaustive and grows as new experiments are run - check the scripts themselves for the
  authoritative mapping.

Do not regenerate historical inputs to navigate the repository. Detailed
reviews, model/runtime downloads, caches and checkpoints may be local-only.
Each local guide states the required inputs and reproduction limits.
