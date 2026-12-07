# Narrative Lens: Meaning-Preserving Style Interventions and Unseen-Author Generalization

The [selective neutralization protocol](docs/selective_neutralization.md)
records synthetic controls and a blocked Train-only pilot. It does not claim
real-text preservation or successful author-style neutralization.

Current preservation/release status is documented in
[the integration closure remainder](docs/closure_remainder_20261207.md).
PR #2 was squash-merged to `main` on 2026-12-07 as `0020f67047d6ea712ec3e964ac2f2884634abfd6`.
The merged snapshot passed GitHub CI on candidate `60ec893` and the local suite
passed 135 tests. The candidate was filtered after checksum-verified local
backup; the separate historical-rights issue below remains unresolved.
The [current local manifest](docs/local_artifact_current.md) reconciles the
307-path source snapshot and records the scope of subsequent reviews. A
[concrete publication path](docs/main_publication_path.md) addresses both the
current tree and already-public history.

The 23 inventoried source, key and per-text-audit paths are absent from the
current `main` snapshot and retained in local-only backups; the two Train audits
have aggregate-only published replacements. Twenty-one of those paths were
already reachable in older public `main` history, which this squash did not
rewrite. The [per-path dependencies](docs/privacy_path_dependencies.csv)
and [recovery guide](docs/reproducibility.md#restricted-historical-inputs)
describe remaining local requirements. Other publication questions and public
history remain unresolved.
Another AI agreement summary now retains only the count of duplicate groups;
its previously tracked per-item identifiers remain in public history.
Two external-Development summaries now also omit per-author details, with
originals privately backed up; their historical Git versions remain public.

## Research integration snapshot — 2026-12-07

Start with the [final research status](FINAL_RESEARCH_STATUS_HE.md),
[privacy and rights assessment](docs/privacy_rights_assessment.md), and
[Test exposure assessment](docs/test_exposure_assessment.md).
An earlier preparation manifest records 70 Test corpus records read and
discarded before Train/Dev output; downstream model use is not established.

The current integration combines the histories of the evaluation, semantic,
noise and oracle research branches; it is **not yet a validated release**.
The [experiment index](EXPERIMENT_INDEX.md), [integration report](docs/integration_report.md),
[limitations](docs/known_limitations.md), [versions](docs/git_tags.md), and
[reproduction guide](docs/reproducibility.md) are the current entry points.
Historical sections below describe their own protocols and may no longer be the
current next step. AI review is not human validation; the final Test remains closed.

| Study | Dataset and evaluation | Result | Interpretation |
| --- | --- | --- | --- |
| Original and Fixed Template Soft | 96 Train sources, 9 authors, 24 held-author-pair folds | mean within-fold AUC .652 vs .711 | Descriptive comparison, not proof of meaning preservation |
| Filled/missing fields | Same Train cohort, nested selection | mean within-fold AUC .689 | Predictive structure; real evidence versus extractor effect not separated |
| Semantic mask audit | 30 Train texts, AI-marked spans | token F1 .523 vs matched-random mean .509 | AI reference is incomplete and not human gold |
| Local LLM preservation controls | 6 synthetic cases, no corpus | 6/6 in two matching runs | Smoke test only; not real-pair accuracy |
| AI workbook reconciliation | 106 labels; 40 Original/Few-Shot pairs | 40/106 label agreement; 36/40 pairs marked preserved | AI-vs-AI, partial prior exposure; not human validation or Fixed Template review |
| Semantic Protector V2 coverage | 43 Development sources and their 43 Few-Shot rewrites | 0 edits; all 30 AI-panel evidence texts broadly protected | No demonstrated selectivity, classification gain, or human verification |
| Fixed Template qualitative AI review | 8 sources, 16 Soft/Ultra pairs | 72/144 axis judgments agreed between two AI reviews | Partial prior exposure; small sample, no human gold |
| Additional Train AI review | 3 more sources, 6 renderings, 39 field cells | Direct, inferred and unsupported field support distinguished | AI only, small sample; source evidence stays local |
| V2 Train gate | 96 Train originals | 0 candidates; 96 abstentions; all 5,893 tokens protected | Wrapper-only candidate generator; no matched intervention |
| Historical LLM aggregate replay | 8 Development sources, five arms | All archived aggregate F1 and accuracy values matched | Fresh representations; historical per-source and input equality unverified |
| Combined method, linear classifier | 96 Train sources, nested LPAO | Macro-F1 .593; mean-fold AUC .683 vs Soft .711 and nested Content and Mask .718 | No consistent improvement; mask weight positive in 22/24 folds |
| Combined prompt-level LLM pilot | 8 Train sources, one LPAO fold, local Qwen 0.5B | Combined macro-F1 .200 vs Original .365 | Very small local pilot; not the linear feature-weighting method |
| Additional Fixed Template AI review | 3 Train sources, 6 renderings | Claim omission and meaning change in all six | Exploratory AI review, not human verification |
| Paired rewrite QC | Historical 75-source Train cohort, automated paired checks | Joint preservation and style check: Style 39/75, Paraphrase 6/75 | Automated checks, not human verification or classification performance; split attribution not independently reverified |

Use the [metrics registry](results/metrics_registry.csv) for the corresponding
estimands; pooled AUC, mean within-fold AUC and LOAO results are not interchangeable.
Publication and data-rights review and human adjudication remain open.
The [Model 2 final intake](docs/algorithm_selection.md) imports reviewed code and
aggregate findings from `7f22ac7`, not its Git ancestry: the original branch
contains per-source prompt hashes in public history. They are omitted from the
current aggregate and its publisher. The remote research branch was retired after preserving its commits in a local pre-prune bundle; existing tags still reference historical public objects. This does not remediate public history.
The later [Fixed Template workbook](artifacts/experiments/narrative_semantic_decomposition/advanced/FIXED_TEMPLATE_REVIEW.md)
remains local; its AI judgments are not human validation.

The [Model 2 catalog](MODEL2_SEMANTIC_CATALOG.md), [workbook reconciliation](MODEL2_WORKBOOK_RECONCILIATION.md)
and [V2 diagnostic](artifacts/experiments/narrative_semantic_decomposition/advanced/SEMANTIC_PROTECTOR_V2.md)
record the latest archived follow-ups. Historical human-validation descriptions
below are reported as originally documented; annotator provenance has not been
independently verified in this integration.
The Fixed Template report also discloses an initial development pass streaming
a mixed archive containing records outside the permitted split; the final
workflow was regenerated from prefiltered inputs. Whether that pass opened
final Test records has not been independently established.

## Repository workflow (Production policy)

- `main` is the stable, public Production branch and the source of truth.
- Do not create a branch for an experiment, algorithm, or ordinary task. Use
  `develop` only when genuinely parallel work is needed; at most one `develop`
  branch may exist, so the intended maximum is `main` plus `develop`.
- Finish, test, review, and document work before committing it to `main`.
  Push each completed task; do not leave finished work only on a workstation.
- Keep incomplete experiments, failing code, unreviewed results, private data,
  and materials whose distribution rights are unclear out of `main`.
- Preserve public history with commits and annotated Git tags. Never overwrite
  tags or force-push.
- Before retiring a legacy branch or worktree, check its working-tree status,
  unique commits, untracked files, and any restricted inputs. Preserve eligible
  work in `main` or a tag before removing a reference; do not discard uncommitted
  work. A tag must not be used to publish restricted content.
- Keep raw/private source text, row-level labels and predictions, matching keys,
  credentials, and unapproved material out of Git. Follow the task's frozen
  split rules; do not inspect Test data unless specifically authorized.

This policy is effective immediately. The legacy research branch refs and linked worktrees were retired after checksum-verified backup of uncommitted/ignored artifacts and a complete local Git refs bundle. Only `main` remains locally and remotely; no `develop` branch exists. Existing tags and old commits remain public; historical rights issues are documented and unresolved.

> Current working scope (2026-11-10): text-level Left/Right is provisional, not broad narrative classification. Author-ID predictability does not establish classifier reliance on author style or improved unseen-author generalization. See [task scope, proposed human criteria and training handoff](WORKING_TASK_AND_TRAINING_HANDOFF_HE.md). Historical results below are retained unchanged.


**Central research question: Can meaning-preserving author-style interventions improve political narrative classification generalization to unseen authors?**

The candidate contribution is empirical and methodological: compare Original, Paraphrase, Style Rewrite and matched augmentation on common source IDs, evaluating Original texts from unseen authors. Author-style shortcuts are a hypothesis, not an established mechanism. Style Pooling, CATO and Shortcut Maze already study closely related ideas; we do not claim to invent style transfer or to be first to test style shortcuts.

Historical work uses seven broad labels (`Zionist`, `Resistance`, `Western`, `Russian`, `Ukrainian`, `Right-wing`, `Left-wing`), largely assigned by account/channel. The current bylined-opinion follow-up is restricted to **Left/Right machine proposals at text level**, pending human gold. These label spaces and datasets must not be conflated. Prior interventions did not establish a stable generalization recovery; few-shot adaptation helped with labeled target-author support in its separate historical protocol.

## Current work / Active follow-up

The five-arm main experiment is **prepared but not ready to train**: 105 eligible train sources (55 Left/50 Right), ordinary Paraphrases for all, and 30 existing Style Rewrites; **75 Style Rewrites are missing**. The pipeline, 25 configs and reproducible fixed-budget batch schedules are prepared. No A–E training or new test evaluation was run. Human templates remain blank on disk; the complete per-ID ratings currently available are Claude's **External LLM Review**, not Human Validation. Original ChatGPT prompt/model/parameters are unknown, so no additional rewrites were generated. See [CURRENT_STATE.md](CURRENT_STATE.md).

Start with [Thesis research direction](THESIS_RESEARCH_DIRECTION_HE.md), [Main training protocol A–E](MAIN_TRAINING_EXPERIMENT_PROTOCOL_HE.md), [Deep Related Work: 18 papers](RELATED_WORK_DEEP_REVIEW_HE.md), [comparison matrix](RELATED_WORK_COMPARISON.md), [possible contribution](RESEARCH_GAP_AND_CONTRIBUTION_HE.md) and [BibTeX](REFERENCES.bib).

## Suggested reading path

If you are new to the project (5–10 minutes):

1. [README.md](README.md) — research question and headline findings.
2. [CURRENT_STATE.md](CURRENT_STATE.md) — what is active, established and still unproven.
3. [EXPERIMENTS.md: Research storyline](EXPERIMENTS.md#research-storyline-start-here) — the research history; stop before the lab notebook unless you need details.
4. [data/README.md](data/README.md) — datasets, label provenance and frozen holdouts.
5. [docs/running.md](docs/running.md) — setup, inputs, outputs and reproduction routes.
6. [artifacts/README.md](artifacts/README.md) — experiment outputs, status and local guides.

For the scientific evidence: [Evidence Matrix](EVIDENCE_MATRIX_HE.md) and [frozen sensitivity pilot](STYLE_SENSITIVITY_PILOT_HE.md). The older [technical TST review](docs/style_transfer_related_work_he.md) and [architecture proposal](docs/semantic_style_intervention_design_he.md) remain historical background, not the current contribution or an implemented new system.

## Research questions

Derived from EXPERIMENTS.md Sections 18 to 35. Full arc: [EXPERIMENTS.md](EXPERIMENTS.md#research-storyline-start-here).

- **RQ1 (in-distribution vs. LOAO gap):** does classification accuracy hold when the test author was excluded from training (Leave-One-Author-Out)? (Sections 18, 19)
- **RQ2 (entity shortcut):** is the LOAO drop driven by memorized named-entity identities, and does training-time entity masking close the gap on fresh authors? (Sections 21 to 25)
- **RQ3 (style shortcut):** can surface author style alone identify the author within a fixed narrative, and does normalizing that style improve unseen-author generalization? (Sections 27, 28)
- **RQ4 (what explains the gap):** to what extent can label noise, event/topic confounding, entity dependence, and robustness interventions explain or mitigate the degradation observed for unseen authors? (Sections 29 to 34)
- **RQ5 (few-shot recovery):** how much labeled data from a previously unseen author is needed to recover performance, and how effective is few-shot adaptation compared with zero-shot generalization? (Sections 35, 36)

## Dataset snapshot

- **16,510 texts** across 7 narratives: **10,330 human-authored** (Telegram 6,877 + Twitter 3,453) and **6,180 synthetic** (Gemini 5,600 + GPT 580). Source files and producing scripts: [data/README.md](data/README.md).
- **Caveat:** human-authored labels come from the source account/channel roster, not text-level annotation. A 300-text blind human-validation pilot checks whether labels are text-supported: [docs/label_quality_audit.md](docs/label_quality_audit.md).
- Narrative definitions, account rosters, borderline cases: [docs/narrative_definitions.md](docs/narrative_definitions.md).

## Headline findings

Details: [docs/results.md](docs/results.md). All numbers below trace to that file or the EXPERIMENTS.md storyline table.

- **Random split: plain SBERT baseline wins.** `sbert_only` reaches 0.732 accuracy / 0.730 macro-F1, ahead of `hybrid` (0.722 / 0.717) and `baseline_fusion` (0.671 / 0.664). Engineered features add no measurable value here. (Background, Sections 15-20.)
- **RQ1: held-out-account performance is weak.** Initial LOAO recalls were 53.5%, 31.0% and 28.0%; 2 of 3 accounts were often misrouted to `Right-wing`. The older “20–38pp gap” subtracts random per-class F1 from LOAO recall, so it is not a clean recall effect size (Sections 18, 19; [evidence audit](EVIDENCE_MATRIX_HE.md)).
- **RQ2: entity masking does not generalize.** Exploratory masking helped one author and hurt two (Sections 23, 24); the pre-registered test on 14 fresh authors returned `NON-INFERIOR = FALSE` (Section 25).
- **RQ3: style predicts author identity; the tested normalization did not improve generalization.** A decision tree predicts the author within a fixed narrative far above chance (`Western`: 85.1% vs. about 20% baseline, Section 27). Normalizing style cut that measured signal (about minus 15 points macro-F1) yet fresh-author recall regressed for 13 of 14 authors (mean minus 6.4pp, median difference -10.8pp of group medians, Section 28). This does not establish that removing author style caused the regression.
- **RQ4: label noise, event confounding, entity causality, and Group-DRO don't explain or close the gap.**
  - Labels are text-supported but noisy: a 300-text blind validation agrees with provenance labels at 0.7727 accuracy (kappa 0.7348); the hard-disagreement (noise) rate is 0.1988 (Section 29).
  - Removing 202 noisy rows shows no systematic effect across seeds 42/43/44 (Bernie mean delta +0.0017, sign flips; Section 34A).
  - The gap is not an event confound: the event-matched LOAO gap is -36.3pp, showing no shrinkage versus -30.9pp mismatched (Section 31).
  - Fresh single-author training collapses harder (recall 0.006, gap -73.4pp; Section 34B).
  - Entity identity correlates but does not cause errors: the entity-swap ACE is +0.043, barely above placebo (Section 32).
  - Group-DRO confirmatory: `NOT_SUPPORTED`. Mean recall 33.3% vs 39.0% baseline, median 30.8% vs 38.8%, guardrail 3/14 (Section 33).
- **RQ5: few-shot adaptation recovers recall; zero-shot fixes do not.** Labeling 10 rows from a new author recovers recall to 64.9% mean (median 65.0%) with no retraining, vs 39.0% zero-shot (Section 35A). A multi-seed re-test (5 independent sampling seeds per k, Section 36) confirms the k=10 magnitude (65.7% mean) but shows the curve is not monotonic: a single example (k=1) is unreliable and underperforms zero-shot for 9 of 14 authors, k=5-10 is where adaptation becomes reliable (12-13 of 14 authors improve), and one author with an already-strong zero-shot baseline (`United24Media`) resists adaptation at every k tested.

## Repo map

```
src/narrative_lens/     # package: features, models (fusion.py), train, configs
configs/                # YAML configs
tests/                  # pytest suite
experiments/            # one-off research scripts by theme
data/                   # raw datasets, caches, profiles
models/                 # checkpoints + saved topic models
artifacts/              # comparison tables, run logs, profiling output
docs/                   # architecture, results, running, label audit
EXPERIMENTS.md          # full chronological experiment log (see Research storyline table)
```

Pipeline stages and model variants: [docs/architecture.md](docs/architecture.md).

## Quickstart

```bash
pip install -e ".[dev]"
python -m narrative_lens.train --model sbert_only --split random
pytest tests/ -q
python -m narrative_lens.train --model hybrid --split leave_one_author --held-out-author IDF
```
Run `python -m narrative_lens.evaluation.compare_models` for the headline table.

The smoke test above only confirms the pipeline runs. For setup, all `--model`/`--split` combinations, and how to reproduce each experiment, read [docs/running.md](docs/running.md). Note on architectures: Section 18 uses the original `fusion.py` pipeline (`baseline_fusion`); Sections 19-28 primarily use the dedicated `AblationDetector`-based generalization/ablation pipeline under `experiments/author_generalization/` and `experiments/feature_ablation/`; later experiments (Sections 29-35) each use a task-specific script instead of a shared architecture, for label-quality analysis, matched-event evaluation, entity attribution, Group-DRO, few-shot adaptation, and selective prediction respectively.

## Further reading

- [EXPERIMENTS.md](EXPERIMENTS.md): every experiment, methodology, and conclusion
- [docs/results.md](docs/results.md): headline model comparison and generalization results
- [docs/architecture.md](docs/architecture.md): pipeline stages and fusion models
- [docs/running.md](docs/running.md): setup and CLI reference
## Current bylined-opinion study

The active follow-up asks whether a targeted edit can reduce a model's reliance on presentation cues while preserving claim, stance and attribution. The 209-source historical Few-Shot experiment and the later Controlled Few-Shot pilot are separate from the legacy seven-label study. The current reproducibility map records metrics, comparison groups, limitations, failed experiments and which inputs are required locally. See [research workflow](docs/research_workflow.md).

The matched Train-only author-pair evaluation, historical experiment inventory, and reproduction instructions are linked from the [experiment index](EXPERIMENT_INDEX.md).

## Template structure study

The matched Train ablation compares field presence, extracted text, ordering,
length, lexical frequency, and source-grounded evidence. The historical
predictions are reused unchanged. [Hebrew report](results/template_structure/REPORT_HE.md) · [Reproduction](docs/template_structure.md)

## Structural Shortcut Bias

The Train-only follow-up measures field-fill associations with authors, narrative labels and decisions. It includes the preservation audit and local Model 2 annotation export. [Experiment index](EXPERIMENT_INDEX.md#structural-shortcut-bias-follow-up) ? [Reproduction](docs/structural_shortcut.md)

The prototype measures both narrative classification and field-fill recovery. [Comparison](results/structural_shortcut/NEUTRALIZATION_HE.md) ? [Algorithm](ALGORITHM_HE.md)

The extractor pilot tests prompt and model changes on paired Train sources. [Extractor results](results/structural_shortcut/EXTRACTOR_HE.md) ? [Literature](docs/structural_shortcut_literature_HE.md)
