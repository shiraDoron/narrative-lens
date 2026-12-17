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

## Frozen protocol: EXP-EVIDENCE-VIEWS-TRAIN-001

This exploratory protocol is committed **before** its results. It uses only
the verified 96-source Train join, the existing blind AI evidence/role bundle
and AI topics, never Development or Test. The existing split is unchanged.
Annotations were created outside the evaluation folds; they are source-anchored
AI assessments, not independently human-validated or guaranteed available at
deployment. Exact offsets establish provenance, not semantic completeness.
All article text, span decisions, identifiers and predictions stay local.

**Previous comparisons, not new arms:** use the saved 24-fold `Original`,
`Few-Shot`, `Fixed Template Soft`, rule-based `Evidence Only`, extracted
`Field Values Only`, and feature-weighted Noise/Signal/Carrier results.
`EXP-CORPUS-CONFOUNDING-TRAIN-001` already measured AI Signal-span-only
with a different logistic solver and reports mean-fold, not pooled, F1.
Do not rerun these as identical experiments or treat the two distinct
Evidence Only definitions as interchangeable.

**New representations.** Construct (1) `AI Signal+Carrier`: source-ordered,
deduplicated union of overlapping or adjacent blind AI Signal and Carrier
spans, joined with a space, no generated text, field names, labels or missing
markers; (2) `Original+AI Signal`: separately fitted word/bigram TF-IDF blocks
for the Original and the AI Signal span union, horizontally concatenated with
unit block factors and no extra row normalization. The second representation
retains the Original block and adds a view, not a new neutralization formula.
Include (3) `Random excerpt`: a contiguous excerpt of the Original of the
same character length as Signal+Carrier, chosen with seed 7 in source order;
its boundary can cut a word and it is not an expert evidence annotation.
Require known present, nonempty Signal and Carrier spans on all 96 sources and
exact source alignment; stop explicitly otherwise, not substitute negatives
for Unknown. If the Signal+Carrier view equals the Signal-only view on every
source, report that it duplicates the existing representation and do not fit
that arm; likewise do not fit Original+Signal when every Signal view equals
Original. Do not infer semantic preservation from exact source substrings:
omitted context or relations may change the meaning.

**Classification and leakage controls.** Use the exact existing 24
author-pair folds and the historical balanced `liblinear` logistic regression
with `C=1`, seed 7. Fit TF-IDF vocabulary and IDF on each fit partition only
(`min_df=2`, word 1–2 grams, sublinear TF); no parameters are selected.
Report macro-F1, balanced accuracy and pooled AUC on one mean held probability
per source, plus unweighted mean within-fold AUC. Compare to the historical
Original/Few-Shot/Soft and Noise/Signal/Carrier from the same 96 sources and
folds, and to the new random excerpt. Do not reinterpret a historical mean
fold F1 as pooled F1.

Probe explicit political labels using the existing `POLITICAL_LABEL` regex:
remove its matches independently in fit and held text for the two new
representations, refit with the same splits, and report how many source views
contain a match and all changes in performance. If no source matches, mark
the control inapplicable and do not refit an identical arm. The regex is a
limited exact-label ablation, not a complete list of political or topic cues.
Inspect whether the source itself contains a template-field header using a
fixed line-start field-name pattern; the representation injects no such header.
This does not prove that field names or semantics cannot act as shortcuts.

Using the same 24 folds, fit separate standardized logistic probes on
Signal+Carrier character length alone and on extraction geometry only:
Original length, selected length, number of merged segments and selected
fraction. These controls can reveal length and selection-pattern signals but
cannot identify why they arise. For missingness, fit a field-presence probe
to each new representation using only fit masks and report the mean held-fold
field AUC where both held classes are present; report valid supports. No mask
or role status is supplied as a classification feature.

Use the existing five author-stratified closed-set folds (seed 7) for
multiclass author and AI-topic probes on the two new representations;
vectorizers fit on each probe's fit partition. Topic excludes the five Unknown
labels, reports coverage and fold-fitted majority baselines; the taxonomy is
transductive and the topic probe is exploratory, not a new-topic evaluation.
Closed-set author accuracy is not performance on unseen authors, nor a
causal measure of reliance on author. The extractor selects verbatim spans;
its selection pattern and the shared AI reviewer may introduce shortcuts even
without synthetic wording. Record the absence of an independent human
Signal/Carrier preservation audit, and report existing uncertainty separately.

**Interpretation fixed before evaluation:** a descriptive classification
advantage requires both pooled macro-F1 and mean-fold AUC to exceed Original,
the existing direct Noise arm, and the random-excerpt control, with balanced
accuracy at least Original; report the two views separately without choosing a
winner or changing thresholds after the results. Author recovery, length,
label ablation and mask/topic probes are separate diagnostics, not automatic
proof that shortcuts are absent. Even if the numeric comparison passes, the
combined claim of better classification, less author dependence and semantic
preservation remains **unsupported** without independent human review and a
better crossed corpus. Nine authors and overlapping folds preclude a robust
inferential or causal claim. Record all results, including failure, and do
not rerun or retune based on outer-fold outcomes.

### Results: evidence-centered representations

`EXP-EVIDENCE-VIEWS-TRAIN-001` ran once after the frozen protocol commit
`36f4de644bca1e4740ab8a599f81944cd9b8172b`. The AI Signal and Carrier
annotations were present and anchored for all 96 sources; both new views were
distinct from their frozen duplicate checks. No Development or Test was used.
The average selected character fraction for Signal+Carrier was .569, including
join spaces; this is not semantic coverage.

| Representation | Pooled macro-F1 | Mean-fold AUC | Pooled AUC | Balanced accuracy |
| --- | ---: | ---: | ---: | ---: |
| Original (existing) | .480 | .652 | .499 | .485 |
| Few-Shot (existing) | .583 | .649 | .547 | .585 |
| Fixed Template Soft (existing) | .541 | .711 | .593 | .543 |
| Rule-based Evidence Only (existing) | .499 | .597 | .450 | .499 |
| Field Values Only (existing) | .546 | .688 | .571 | .548 |
| Direct Noise weighting (existing) | .477 | .633 | .489 | .484 |
| AI Signal+Carrier (new) | .396 | .547 | .383 | .397 |
| Original+AI Signal (new) | .476 | .631 | .485 | .477 |
| Length-matched random excerpt (new) | .520 | .626 | .503 | .526 |
| Selected length only (new) | .516 | .554 | .522 | .526 |
| Extraction geometry only (new) | .527 | .494 | .485 | .536 |

Neither new view passes any of the three predeclared descriptive gates: pooled
macro-F1 above Original, Noise and random; mean-fold AUC above all three; and
balanced accuracy at least Original. The random excerpt is one seeded contiguous
character-matched control, not token-, topic- or extraction-pattern-matched.
The full Original block is retained in Original+AI Signal, but adding a second
TF-IDF block changes model fitting and regularization; its information retention
does not guarantee equal classification performance.

The existing rule-based Evidence Only view uses lexical sentence cues, not the
AI spans. A separate [AI Signal-span probe](../results/algorithm_selection/EXP-CORPUS-CONFOUNDING-TRAIN-001.json)
reported mean **fold** F1 .493 and mean-fold AUC .577 with `lbfgs`; that F1 is
not the pooled F1 in the table. The earlier
[structural comparison](../results/structural_shortcut/NEUTRALIZATION_HE.md)
also reports source evidence AUC .666/F1 .447 and an anchored structured view
AUC .658/F1 .438. Their construction differs from both new views; they must
not be treated as repeated measurements of the same evidence representation.
Field Values Only and the anchored structured view provide existing semantic or
structured candidates, not independently validated semantic representations.

**Shortcut checks.** No source or Signal+Carrier view contained a literal
template-field header at the start of a line. The regex for explicit
left/right-wing labels matched 6 Originals and 2 Signal+Carrier views. Removing
matches and refitting gave Signal+Carrier F1 .396, mean-fold AUC .543, pooled
AUC .383 and balanced accuracy .397; Original+Signal gave .464, .623, .473 and
.466, respectively. This narrow regex misses political synonyms and implicit
stance. Geometry and length controls show what can be predicted from selection
properties alone, not that those properties cause the text model's predictions.
The matched excerpt also lacks generated field names, but its extraction
pattern is deliberately different.

The linear field-presence probes had mean per-field held-fold AUC .525 for
Signal+Carrier and .513 for Original+Signal, across 12 fields with valid held
folds; field `claim` alone reached .838 and .813 over 13 folds. Some supported
folds have a constant fit target and hence a constant prediction; per-field
support and all scores are in the aggregate. These are averages of per-field
fold AUCs, not the historical pooled-mask estimator: Soft's .835 mask
recovery used a different aggregation and is not directly comparable. A low
mean does not establish that no field-presence information is accessible.

In the matched five closed-set, author-stratified probe folds, author accuracy
was .304 for Signal+Carrier and .335 for Original+Signal, versus .438 for the
existing Original full-text probe. AI Signal spans alone previously scored .157
under the same closed-set family. These are descriptive classifier
accessibility, not conditional author information or a causal measure of
author dependence. AI-topic prediction accuracy was .354 and .354 on 91
known-topic sources, versus the fold-fit majority baseline .177. The topics
were defined transductively, with AI-only and sometimes uncertain labels;
the probe does not establish topic independence or unseen-topic performance.
Both text content and the extraction geometry can retain shortcuts.

**Interpretation.** These Train-only results do not support a classification
advantage for either new evidence view over both Original and the direct Noise
arm under the fixed rule. Soft has the highest mean-fold AUC in the displayed
historical comparisons, while Few-Shot has higher pooled F1; neither result
proves that meaning is preserved or that a shortcut was removed. Evidence
selection may decrease closed-set author predictability in a particular probe,
but author, narrative and topic remain strongly confounded (only one of nine
authors has both labels; Cramér's V .949), and the 24 overlapping author-pair
folds are not 24 independent replications. Thirty sources also have at least
one evidence facet marked Unknown. Exact quotation and AI role tags cannot
verify that negation, attribution, scope, force or other relations survived
extraction. No independent human Signal/Carrier preservation audit exists:
classification, author dependence and semantic preservation remain separate
claims, and a combined success is not established.

The [aggregate](../results/algorithm_selection/EXP-EVIDENCE-VIEWS-TRAIN-001.json)
contains only metrics, hashes and software versions; the
[runner](../experiments/algorithm_selection/run_evidence_views.py) writes no
source-level output. To reproduce locally with the verified, non-distributable
Train artifacts and a fresh output path, run in PowerShell from the repository
root:

```powershell
python -m experiments.algorithm_selection.run_evidence_views `
  --train 'local\recovered\20261208\converted\train_only.csv' `
  --manifest 'local\recovered\20261208\converted\train_only.manifest.json' `
  --evidence 'local\recovered\20261208\frozen_inputs\train_blind_roles\model1_ai_train96_evidence_adjudicated_for_runner.json' `
  --roles 'local\recovered\20261208\frozen_inputs\train_blind_roles\model1_ai_train96_roles_adjudicated_for_runner.json' `
  --topics 'local\recovered\20261208\corpus_confounds\blind_topics_original_ai.json' `
  --historical 'results\algorithm_selection\combined_method_nested_fold_auc.json' `
  --signal-history 'results\selective_neutralization\EXP-SIGNAL-TRAIN-001.json' `
  --out 'local\evidence_views_reproduction.json'
python -m pytest -q tests\test_evidence_views.py tests\test_corpus_confounding.py tests\test_signal_train.py tests\test_contextual_train.py
python -m ruff check experiments\algorithm_selection\run_evidence_views.py tests\test_evidence_views.py
```

Validation in this environment: 30 targeted tests passed (32 existing
single-class metric warnings), Ruff passed, and Pylance reported no runner
syntax errors. Reproduction requires the same private inputs and compatible
software versions; the runner refuses to overwrite an existing output.

### Why did reduced author recoverability not improve narrative classification?

This is a **post hoc analysis of existing results**, not a new experiment or
an explanation established by intervention. The narrative comparisons reuse
the same 96 Train sources and 24 held-author-pair folds; author recovery uses
five different, author-stratified **closed-set** folds. A lower accuracy in
that particular known-author probe does not show lower conditional author
information, nor show what the held-author narrative classifier uses.

| Existing result | Pooled macro-F1 | Mean-fold AUC | Pooled AUC | Closed-set author accuracy |
| --- | ---: | ---: | ---: | ---: |
| Original | .480 | .652 | .499 | .438 |
| Few-Shot | .583 | .649 | .547 | .532 |
| Fixed Template Soft | .541 | .711 | .593 | Not compared with the same full-text probe here |
| Direct Noise weighting | .477 | .633 | .489 | Not compared with the same five-fold probe |
| Signal+Carrier | .396 | .547 | .383 | .304 |
| Original+Signal | .476 | .631 | .485 | .335 |
| One length-matched random excerpt | .520 | .626 | .503 | Not measured |

Soft and Noise have other author-probe results in other protocols; their
omission here avoids treating different folds and estimands as matched. The
random excerpt has the same selected character count per source as
Signal+Carrier but is a single seeded contiguous excerpt, not a match for
which sentences or relations were retained. Signal+Carrier is .124 lower in
pooled F1 and .078 lower in mean-fold AUC than that random control. These are
descriptive differences, not causal effects or significance tests. AUC after
averaging predictions per source and mean within-fold AUC are different
estimands; folds have different author composition and score scales, and their
divergence cannot by itself diagnose why a representation fails.

| Proposed explanation | What existing evidence supports | What remains a hypothesis |
| --- | --- | --- |
| Shortening loses useful information | The selected view is on average .569 of Original character length, including join spaces. The random excerpt retains the same character count per source and performs better on both displayed classification measures. Thus length alone, in this one control, does not account for the difference. | Which omitted words contain narrative evidence, how much narrative information was lost, and whether shortening caused the performance decrease are not measured. One contiguous random excerpt is not a matched distribution of information or boundaries. |
| Relations between evidence are lost | The implementation joins distinct source intervals with spaces; it can omit intervening attribution, negation, referents and links, and create adjacent words that were not adjacent in the source. Word/bigram TF-IDF has no explicit long-distance relation or original-gap representation. The contiguous random excerpt can preserve nearby context. | Neither the rate of broken relations nor their effect on the predictions was measured. Different evidence choice, excerpt position, topic, length in tokens and model fit also differ. |
| Signal identification is incomplete or imprecise | In a separate 20-source AI-only review, Signal span micro-Jaccard was .506 and Carrier .447; reviewers differed in span extent, and independence was declared rather than verified. On 96 sources, an AI adjudication found 36 cases of Signal claims missing from the separate 12-facet evidence bundle. | The 36 cases concern the earlier facet bundle, **not** demonstrated omissions from this experiment's Signal+Carrier union. There is no human reference to estimate the union's precision, recall or relation preservation, or link such errors to classification outcomes. |
| Author and topic are confounded with narrative | Only one of nine authors has both narrative labels; descriptive author–label Cramér's V is .949. AI topic can be predicted from both new views at .354 accuracy versus a .177 fold-fit majority baseline on 91 known-topic sources. The earlier transductive AI-topic-only arm attained mean-fold narrative AUC .697 on the same author folds using `lbfgs`. | These associations do not identify causal topic or author reliance. The AI taxonomy was refined on the corpus, the AI topic labels are not human gold, and the topic-only model has a different solver from the present `liblinear` classifier. Results do not establish topic-held-out generalization. |
| Representation and classifier are mismatched | Original+Signal includes the entire Original TF-IDF block but changes the feature space and L2-regularized fit; its F1 .476 and mean-fold AUC .631 are below Original's .480 and .652. Access to an Original block alone therefore did not guarantee improved fitted performance. | The present results do not isolate regularization, finite-sample variance, duplicate or correlated features, vocabulary coverage, or the absence of relation-sensitive modeling. They cannot establish that a different classifier would recover narrative content. |
| Narrative information overlaps stylistic features | In the separate controlled AI-screened pilot, five of seven narrative-targeted edits changed at least one lexical or normalized surface proxy; surface proxies also responded to Carrier edits. This supports possible overlap, not a clean style/content partition. | It does not show that this experiment removed a particular narrative-bearing style feature or that its classifier used it. The edits and judgments are not independently human validated, and style proxies are not semantic role labels. |

The distinction is mathematical as well as empirical. In a toy distribution
let independent fair bits `Y` and `U` represent the narrative and an
irrelevant factor, and let author `A=Y`. For `Z=(Y,U)`, both author and
narrative are perfectly predictable; for `Z'=U`, both have chance accuracy.
Marginal author information drops from one bit to zero, but so does narrative
information. Moreover `I(A;Z|Y)=I(A;Z'|Y)=0` because `A` is already
determined by `Y`. This is an illustrative limiting case, **not** an estimate
for this corpus: reducing marginal author predictability can erase legitimate
narrative information and does not by itself establish removal of *additional*
author information conditional on narrative and topic.

**Prediction availability.** The evidence-view runner accumulates held-fold
probabilities in memory and publishes aggregate metrics only; it did not save
source- or fold-level predictions. The documented historical
`local/algorithm_selection/nested_predictions.jsonl` and
`nested_fold_predictions.jsonl` paths are absent in this workspace. The
corresponding known Train result directories contain no matching prediction
files. Consequently, this analysis cannot identify shared errors, calculate
paired source- or author-cluster uncertainty, or relate losses to omissions
without reconstruction. No classifier was rerun to fill that gap. Even if
predictions were reconstructed later, overlapping training folds and nine
authors would severely limit inferential claims.

**One focused follow-up, proposed only.** If the 96 sources and derivatives
are rights-cleared for authorized reviewers, preregister a paired
context-restoration study before preparing or scoring its new views:

1. Retain the existing Original, Signal+Carrier and random-excerpt results as
   references. For each eligible source, construct two new source-ordered,
   exact-character-budget views containing the **same Signal+Carrier union**:
   one adds adjacent original context, the other adds seeded nonadjacent
   original context. Freeze the shared budget and deterministic allocation
   before inspection; match selected character counts including separators.
   Prespecify a common eligibility rule and report any sources for which both
   views cannot be constructed, rather than silently changing the budget.
   Include a contiguous random excerpt at that same budget. Match token count
   only if feasible under a rule frozen in advance; record mismatches.
2. Before revealing predictions, two independent authorized human reviewers
   compare each view with its Original using hidden method labels and randomized
   presentation. Separately record omitted material propositions and broken
   attribution, negation, referents, modality, causal links and scope, with
   `unknown` allowed and adjudication retained separately. Presentation length
   can reveal clues to the method, so blinding is not guaranteed. The current
   AI-only tags are not human ground truth. Keep source text, decisions and
   matching keys local; verify rights before any distribution.
3. Use the same frozen author-pair folds and the fixed original classifier for
   new views, with vectorization fit only inside each fold. Compare paired
   aggregate metrics and preservation findings by source and author; do not
   treat 24 overlapping folds as independent. If the absent baseline
   predictions must be reconstructed for a prespecified paired comparison,
   use the unchanged historical code and inputs, verify all frozen aggregate
   metrics first, and retain predictions only locally. No outer-fold result
   may select representations or hyperparameters.
4. Interpret adjacent-context gains over the same-union, same-budget
   nonadjacent control together with human-confirmed relation restoration as
   **evidence consistent with** missing context; gains in both added-context
   arms with restored propositions are more consistent with missing content.
   No gain leaves both explanations unresolved. Differences in words still
   prevent a clean causal decomposition. A separately prespecified
   same-representation comparison of a relation-sensitive model against the
   existing linear model, with any tuning confined to inner author folds,
   would probe model mismatch but cannot recover information omitted from its
   input. Style-bearing narrative information additionally requires reviewed,
   meaning-preserving style contrasts; these views alone cannot identify it.

Because these hypotheses and candidate contrasts follow observed outcomes,
any study on the same 96 sources remains exploratory; a larger author–topic–
narrative crossed corpus and independent human review are required for
confirmatory conclusions. No new weights, thresholds, training run, Development
or Test access were introduced in this analysis.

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

### Controlled author-recovery feature-family comparison

`EXP-AUTHOR-REPRESENTATION-ABLATION-TRAIN-001` compares author recovery from
66 explicit surface proxies, word/bigram TF-IDF content, the 12-field mask,
and a row-normalized concatenation of all three blocks. It uses the verified
96-source Train join and one shared five-fold split stratified by author, so
all nine known authors occur in each fit and held partition. Every arm uses
the same balanced Logistic Regression (`C=1`); TF-IDF and the style scaler are
fit separately inside each fold. The script writes only aggregate metrics.
This protocol differs from the earlier 47.9%/52.1% author probe, which used
folds stratified by narrative label and full-text TF-IDF. The historical
35.4%/20.0% result used a style-only 66-feature family; its archived runner
dependency and exact classifier implementation are unavailable, so it is not
an exact replication. None of these author-ID scores isolates style from
topic, stance, entities or narrative content.

On a controlled comparison with one shared five-fold author-stratified split,
66 surface proxies identify authors at 40.6% for Original and 24.0% for
Few-Shot, while content TF-IDF reaches 43.8% and 53.1%, respectively. The
style+content+structure block reaches 43.8% and 34.4%; the shared structure
mask alone reaches 8.3%, below the 17.7% majority baseline. Thus Few-Shot
reduces recoverability through these style proxies while author identity
remains recoverable (and is higher) through lexical content. This is
consistent with remaining content cues, but does not prove that Few-Shot
caused a style-only change: the proxies are not pure, and topic, stance,
entities and narrative can identify authors. The 96-source, nine-author
closed-set diagnostic is small and is not unseen-author generalization.

```powershell
$env:PYTHONPATH = "src"
python -m experiments.algorithm_selection.run_author_representation_ablation `
  --train local\recovered\20261208\converted\train_only.csv `
  --manifest local\recovered\20261208\converted\train_only.manifest.json `
  --out local\recovered\20261208\author_representation_ablation_reproduction.json
```

The report is [the aggregate result](../results/algorithm_selection/EXP-AUTHOR-REPRESENTATION-ABLATION-TRAIN-001.json).
The nine-author sample and closed-set protocol are diagnostic only; see its
manifest for the exact feature definitions, input fingerprint and limitations.
For a Hebrew explanation of Signal-only weighting, the Probe variants,
protocol differences, reproducibility checks and limits on interpretation, see
[the theoretical foundations](theoretical_foundations_he.md#העצמת-signal-ו-probe-הגדרה-מימוש-וגבולות-ההסקה).

### Blind Few-Shot preservation diagnostic

`EXP-FS-PRESERVATION-TRAIN-PILOT-010` examines the first 10 source IDs from
the existing frozen, author-balanced `select_train_pilot` selection. The AI
reviewer first saw only anonymous Original/Few-Shot pairs; author identities,
narrative labels, model predictions and style metrics were withheld. Only after
the semantic decisions were saved locally were the paired texts measured with
the existing 66-feature `style_features` extractor. No classifier was retrained.
The review is AI-only, not human validation. Private source-level decisions,
IDs and feature vectors remain under ignored `local/`.

| Evidence | Result |
|---|---|
| Semantic risk, 10 pairs | 2 low; 2 low-to-moderate; 3 moderate; 1 moderate-to-high; 2 high. The high-risk cases involved changed conditional scope and a potentially flattened/reassigned irony. |
| Surface changes, paired means | Character count +32 (320.5 to 352.5); words +3.5 (56.3 to 59.8); words per sentence +1.29; mean word length +0.26; sentence-length SD decreased by 1.01; moving type-token ratio decreased by 0.025. |
| Direction across pairs | Character count rose in 9/10; word count in 7/10; words per sentence in 6/10; moving type-token ratio fell in 8/10. |
| Existing author probe, separate 96-source analysis | Author accuracy from style proxies .406?.240, while content TF-IDF accuracy .438?.531 (Original?Few-Shot). |

The juxtaposition is consistent with changed channel balance: surface proxies
recover author identity less often, while lexical content retains or increases
author information. The ten-pair review also found examples of stance distance,
stronger causal attribution, conditional-scope change and irony risk amid
substantial regularization toward complete third-person prose. It does **not**
show a stable, causal trade-off between style reduction and preservation. The
semantic sample is small and AI-reviewed; the style proxies are not style-pure;
and the author probe is closed-set, not unseen-author generalization.

See the [aggregate](../results/algorithm_selection/EXP-FS-PRESERVATION-TRAIN-PILOT-010.json)
and [manifest](../results/algorithm_selection/EXP-FS-PRESERVATION-TRAIN-PILOT-010.manifest.json).

### Paired author and narrative channel diagnostic

`EXP-AUTHOR-CHANNEL-DIAGNOSTIC-TRAIN-001` expands the same shared five
author-stratified folds to predefined surface groups, POS/dependency rates,
word and character n-grams, lemmatized content words, entity strings and the
field-presence mask. It fits a separate author classifier and a separate
existing-label classifier for each representation and arm. The narrative
classifier measures whether a feature family predicts the existing binary
label; it does not identify semantic relevance or isolate topic and stance.
The active spaCy model is `en_core_web_trf` 3.8.0. The public JSON includes
aggregate fold scores and paired fold differences only. Folds are dependent,
so no inferential interval is reported; all text, IDs and predictions remain
local.

```powershell
$env:PYTHONPATH = "src"
python -m experiments.algorithm_selection.run_author_channel_diagnostic `
  --train local\recovered\20261208\converted\train_only.csv `
  --manifest local\recovered\20261208\converted\train_only.manifest.json `
  --model en_core_web_trf `
  --out local\recovered\20261208\author_channel_diagnostic_local.json
```

Use a fresh local output path for a rerun. Results are in the [aggregate](../results/algorithm_selection/EXP-AUTHOR-CHANNEL-DIAGNOSTIC-TRAIN-001.json) and [manifest](../results/algorithm_selection/EXP-AUTHOR-CHANNEL-DIAGNOSTIC-TRAIN-001.manifest.json).

### Corpus confounding: matched Train probes

`EXP-CORPUS-CONFOUNDING-TRAIN-001` is an exploratory diagnostic of the same
96 verified Train originals and their Few-Shot rewrites. Nine author groups
are available, but only one has both existing binary labels. Author–label
Cramér's V is **.949** (uncorrected, descriptive); this design cannot cleanly
identify author, stance and narrative effects separately.

One AI reviewer assigned a broad primary topic to each shuffled Original while
the author metadata and narrative labels were withheld. Ninety-one have a
topic and five are Unknown; the reviewer recorded source-anchored phrases.
The taxonomy was refined after seeing the blind corpus. Text can itself reveal
political affiliation or author cues, and the subjective labels are neither
independently validated topics nor human annotations. On the 91 known-topic
sources, uncorrected Cramér's V is .575 for topic–label and .559 for
topic–author. Sparse cells, many topic categories, small sample and author–label
confounding can inflate or explain these associations; they are not independent
effects or significance tests.

The following fixed-`C=1`, balanced logistic probes use identical source folds:
five author-stratified closed-set folds for author and narrative accuracy, and
24 held-author-pair folds for mean within-fold narrative AUC and mean fold
Macro-F1. Vectorizers, IDF and scalers are fitted within each fit partition.
Topic is a one-hot AI judgment; Unknown is all-zero. Signal uses the union of
the existing blind AI Signal spans, available for all 96 originals and
averaging 41.8% of original characters. These spans are not independently
verified evidence and need not capture all narrative information. They were not
re-annotated on Few-Shot; topic and Signal results therefore apply only to
Original. Style comprises 66 surface proxies, content is word/bigram TF-IDF
after English stopword removal, and full text uses word/bigram TF-IDF without
that removal. None is a pure semantic factor. The topic taxonomy was developed
on the full blind corpus, so this arm is transductive, not a fully independent
future-topic benchmark. No hyperparameters were selected on the held folds.

| Representation | Text | Known-author accuracy | Known-author narrative accuracy | Held-author narrative Macro-F1 | Held-author mean-fold AUC |
|---|---|---:|---:|---:|---:|
| Style proxies | Original | .406 | .667 | .478 | .552 |
| Style proxies | Few-Shot | .240 | .550 | .499 | .547 |
| Content words | Original | .458 | .772 | .594 | .647 |
| Content words | Few-Shot | .564 | .762 | .545 | .653 |
| Full text | Original | .438 | .771 | .497 | .654 |
| Full text | Few-Shot | .532 | .740 | .509 | .624 |
| AI topic | Original | .303 | .709 | .561 | .697 |
| AI Signal spans | Original | .157 | .468 | .493 | .577 |

Known-author majority accuracy is .177 and narrative majority accuracy is .521
over all 96 sources; these are global descriptive baselines, not fold-fitted
classifiers. Closed-set author identification is not a measure of identifying
a new author. Few-Shot reduces recoverability through these particular style
proxies while lexical/full-text author recoverability rises. This does not
establish that overall author dependence increased, that a narrative model
actually used author features, or that rewrites preserved meaning. The apparent
topic AUC advantage is exploratory, depends on held-source AI annotation and
the transductive taxonomy, and is not evidence that topic alone generalizes
better. Probe scores and previous studies with different models are not
interchangeable.

Word/bigram TF-IDF cosine, fit descriptively on all Train originals (not used
for prediction), averages .072 for 1,738 different-author/same-label pairs
and .083 for 24 same-author/different-label pairs. The latter all come from the
single mixed-label author; repeated texts make pair observations dependent.
The comparison is lexical, not a semantic similarity or causal estimate, and
has unequal groups, authors and topics.

**A discriminating future design.** Without changing the frozen split or
opening unapproved data, plan a corpus with several authors per narrative,
multiple independently observed narratives per author where feasible, and
shared topics across both authors and narratives. Obtain independent blinded
human topic and narrative reviews with explicit uncertain/multiple labels;
don't derive narrative from byline or force unclear cases into binary classes.
Group by author, article and near-duplicate family before assigning disjoint
authors; hold topics out separately when the sample permits. On a
pre-specified crossed, topic-matched corpus, compare Original, Few-Shot and a
matched no-op/paraphrase control using the same model and author-held-out
folds, alongside known-author probes and blinded human meaning-preservation
review. Improvement on the crossed set but not the current confounded set
would support a data-structure explanation; failure on both remains compatible
with algorithm or other dataset limitations. This is a future proposal, not a
new claim about the existing frozen holdout.

The existing public inventory reports 429 unique collected excerpts and 19
authors, with no completed human source-label verification at its audit date.
Those counts do not guarantee the necessary crossed cells, distribution rights
or usable labels. The 429-source inventory and external-author pool are
planning inputs only here; no non-Train texts were used in this analysis and
no split assignments were changed.

Reproduce the numeric probes only if the private, frozen Train inputs, the
original AI topic judgments and the blind AI Signal roles are available:

```powershell
$env:PYTHONPATH = "src"
python -m experiments.algorithm_selection.run_corpus_confounding `
  --train local\recovered\20261208\converted\train_only.csv `
  --manifest local\recovered\20261208\converted\train_only.manifest.json `
  --topics local\recovered\20261208\corpus_confounds\blind_topics_original_ai.json `
  --evidence local\recovered\20261208\frozen_inputs\train_blind_roles\model1_ai_train96_evidence_adjudicated_for_runner.json `
  --roles local\recovered\20261208\frozen_inputs\train_blind_roles\model1_ai_train96_roles_adjudicated_for_runner.json `
  --out local\recovered\20261208\corpus_confounds\fresh_aggregate.json
```

The output path must not already exist. Topic judgments and their source
anchors remain local; the [aggregate](../results/algorithm_selection/EXP-CORPUS-CONFOUNDING-TRAIN-001.json)
contains no source-level predictions or identifiers. A different AI reviewer
or re-annotation is not an exact reproduction. The recorded run used Python
3.11.9, NumPy 2.2.5, SciPy 1.17.1 and scikit-learn 1.9.0; the aggregate records
the input and execution-code SHA-256 fingerprints.

### Topic shortcut audit on Train

`EXP-TOPIC-SHORTCUT-TRAIN-001` investigates, but does not establish, the
topic-shortcut hypothesis. The earlier .697 topic-only versus .654 full-text
mean-fold AUC used AI topics assigned to the held texts as well as a taxonomy
refined on the complete blind corpus. Thus the topic arm has access to a
manually inferred feature unavailable to the full-text classifier and is
transductive; it is not an independently validated subject-only benchmark.

The same AI reviewer revisited all 96 assignments in a reshuffled packet
without author or narrative metadata, **after seeing the previous aggregate
results**. In this subjective self-audit, 54 were considered plausibly concrete
subjects, 37 broad, mixed, stance-adjacent or underspecified, and five
remained Unknown. This is not a second independent review, human validation,
or an estimate of topic-label accuracy. Some categories mix institutional
actors, events, policy areas and cultural objects: a candidate may be grouped
as an election when the excerpt discusses foreign policy, while “government”
may name an official or a stance rather than a specific issue. A value-laden
subject such as rights or an economic ideology can itself contain legitimate
narrative information. An exact anchor verifies source alignment, not that
the chosen category is neutral, primary or complete.

All comparisons below are exploratory fixed-`C=1` balanced logistic probes
using the existing 24 author-pair folds. Each TF-IDF vocabulary, IDF and
classifier is fit on the current fit rows only. A category is eligible when it
has at least 12 sources and, for each label, at least three sources from two
authors; each fit subset must also have three sources from two authors per
label, and each held subset at least two sources per label and two authors
overall. These support rules are feasibility checks, not guarantees of
statistical power or of author–label separation. Unknown topics are excluded
from both sides in these subset and held-topic analyses.

| Same-cohort author-held-out comparison | Sources | Valid overlapping folds | Topic-only mean AUC | Original mean AUC | Few-Shot mean AUC |
|---|---:|---:|---:|---:|---:|
| Known AI topic | 91 | 24 | .713 | .623 | .630 |
| Self-audit “plausible” subset | 54 | 20 | .782 | .568 | .590 |

These are paired within each row, not comparable as a randomized intervention
across rows. The second subset was selected by the original annotator with
knowledge of the previous aggregate result; the larger gap does not validate
the labels or prove a shortcut. Topic is annotated on Original and reused to
group Few-Shot; topic preservation in rewrites was not reviewed.

Three broad categories meet the full-cohort support rule, but only **elections**
has supported within-topic author-held-out folds: 20 sources, six authors,
seven overlapping folds, Original AUC .540 and Few-Shot .315. Government and
economy have no supported folds under the rule. In the 24 original folds, 20
support an AUC for held texts with an AI topic seen in fit, only two support it
for an unseen topic, and just **one** supports both; no meaningful paired
known-versus-new-topic estimate is reported. The 59 new-topic source
occurrences are repeated fold occurrences, not 59 independent documents.

Leave-one-topic-out is possible as a **topic-held-out, not author-held-out**
exploration on these three categories. For elections, government and economy
respectively, Original AUC was .717, .725 and .729; Few-Shot AUC was .717,
.900 and .771. The held sources whose authors were present in fit were
20/20, 14/14 and 5/19, respectively. Removing all held authors leaves
insufficient class/author support in every case. The results therefore mix
known- and new-author cases and do not establish joint generalization to a
new topic and new author. All three groups were defined by the transductive
AI taxonomy.

As a lexical descriptive check within the three supported categories,
different-author pairs with the same label versus different labels had
mean TF-IDF cosine .075 versus .072 for elections, .084 versus .072 for
government, and .082 versus .074 for economy. These are repeated, dependent
document pairs; similarity does not distinguish shared subject from author,
stance or other lexical overlap.

For the formula connection, each author-pair fit partition recomputes the
existing V3 **conditional author** feature rank, then measures conditional
topic mutual information on held authors, separately within each narrative
label. Top-quartile author-associated features are compared with other
features matched on held document frequency within each label. Across 24
overlapping folds the mean matched difference is +.0086 nats and mean
Spearman correlation on the matched-feature set is .091. This small,
exploratory association is compatible with some author/topic overlap but does
not establish feature use, causality or statistical significance. Small samples
and correlated features bias MI; held labels often have only one author, so conditioning on
label cannot isolate topic from author. A topic-associated feature is **not
automatically noise** and may contain essential narrative evidence. The
weighting formula was not modified.

### Prospective cross-classified corpus plan

This is a prospective design. It does not change the frozen 96-source Train,
43-source Development or existing Test split. The current Train diagnostic has
nine author groups, only one author with both existing narrative labels, and
a descriptive author-label Cramer's V of .949. The broader 429-excerpt
inventory has 19 authors; its documented audit reports no human source-label
verification. These data do not yet separate author, topic, style and narrative.
The topic-label and topic-author associations previously reported are exploratory
and came from AI topic annotations, not independent human ground truth.

#### Topic taxonomy to freeze before annotation

Proposed codebook: `topic-taxonomy-v1.0`, dated 2026-12-10. The taxonomy is
set before collecting labels for this cohort. Freeze the file in the study
protocol before reviewers start; a later revision gets a new version.

Use one topic for the main subject and up to two secondary topics. Topic means
the policy area, event or object discussed. It does not mean the writer's
position, the narrative label, the source's identity or the side mentioned.
Annotators select the subject of the central claim or requested action. They
do not infer a topic from a byline, channel, platform or political label.

| Code | Topic family | Include | Do not use this code for |
| --- | --- | --- | --- |
| T1 | Elections and political participation | Elections, campaigns, candidates, parties, voting and participation rules | General government action with no election focus |
| T2 | Governance and public institutions | Government administration, institutional decisions, public-sector powers and governance processes | A substantive policy area that fits T3-T8 |
| T3 | Armed conflict, security and foreign relations | War, military or intelligence activity, terrorism, defense, diplomacy and international relations | Domestic elections or general rights claims without a security focus |
| T4 | Economy, work and public finance | Employment, labor, business, trade, prices, taxation, budgets and economic policy | A general social-policy dispute with no economic subject |
| T5 | Law, rights and justice | Courts, legislation, civil liberties, human rights, criminal justice and legal process | A value or political stance that is not itself a legal subject |
| T6 | Health, education and social services | Health care, public health, schools, universities, welfare and social-service delivery | A budget or labor question whose main subject is economic policy |
| T7 | Environment, science and technology | Climate, environment, scientific research, digital systems and technology policy | A political argument that only mentions a technical tool in passing |
| T8 | Society, culture and identity | Religion, cultural practice, demographic groups, social norms and identity | The writer's political position standing alone |
| T9 | Other specific subject | A clear subject outside T1-T8; name it in the note | Missing or unreadable evidence |
| T10 | Equally multi-topic | Two or more subjects are equally central and no primary subject is defensible | A text with one clear primary and secondary subjects |
| T11 | Unknown or insufficient text | The text does not support a reliable subject decision | A merely unfamiliar but identifiable topic |

Freeze this taxonomy and examples before the next annotation batch. Record any
later change as a new codebook version. Do not split or merge categories after
seeing narrative-class metrics. A topic-only classifier is a diagnostic, not a
replacement for the text label.

#### Separate annotation protocols

**Topic pass.** Two human reviewers independently label only exact Original
text. Each receives a random topic-specific ID, not a source ID. The packet
omits author, publication, platform, date where it can identify the source,
existing narrative labels, prior AI topic proposals, rewrites and predictions.
The reviewer records primary topic, up to two secondary topics, confidence,
one short verbatim evidence quote, and a brief reason. If T10 is selected,
record the competing topics and why neither is primary. If T11 is selected,
record the uncertainty. Do not browse the text to identify its author.

**Evidence pass.** This is a third, independent packet with its own random IDs.
Reviewers see only exact Original text and the evidence codebook. They do not
see author or source metadata, Topic decisions or taxonomy, Narrative decisions,
model predictions, or rewrites. Annotate atomic evidence units with exact
source spans and zero-based Unicode-code-point offsets. Record a controlled
unit type and an evidence-context signature `U` built from the claim/event
context and relation, not an author name or narrative label. Add a short neutral
context summary so an adjudicator can reconcile equivalent codes without
seeing Topic or Narrative decisions. Freeze the signature codebook from the
training-author portion before evaluating held-out authors; unmatched contexts
remain `NEW/UNKNOWN` and are not merged by guesswork.

For each source, assess all 12 facets required by the current evidence runner:
facts, stance, entities, attribution, values, responsibility, causality,
numbers, negation, modality, intensity and irony. Use `present`, `absent`,
`unknown` or `unreviewed` separately. A present facet requires one or more exact
anchored spans; absent has no span; unknown means reviewed but unresolved;
unreviewed means no assessment was made. Do not turn an unmarked span into
negative evidence. On each evidence span, Signal and Carrier may overlap and
receive the same four-state assessment. Record a possible text-level noise
candidate only as a hypothesis with a rationale; it is not confirmed noise
without a reviewed contrast that preserves topic and evidence. Statistical
style proxies such as sentence length and function-word rates are computed in a
separate feature channel from Original text. They are not span labels and are
not declared noise merely because they predict author.

`U` is a deliberately coarsened context key for support checks, not a claim that
two full evidence structures are semantically identical. It records recurring
claim/event context and relation while the full evidence spans and facets remain
in `E`. Freeze it before held-out evaluation. A coarse signature can leave
author information in `Z`; a fine signature can make every `(U,T)` cell unique
and make conditional information unestimable. Report both coverage and the
share of texts with unknown facets/signatures.

**Narrative pass.** Use a separate packet with independently randomized IDs.
It contains no topic labels or topic decisions, author metadata, source labels,
model output or rewritten versions. Apply the frozen two-class codebook
(`narrative-label-v1.0`, dated 2026-12-10; Left-wing and Right-wing for this
study) to expressed framing in the text.
Record status as clear, mixed/ambiguous, neutral/no clear framing, or
insufficient text. For a clear or mixed decision, record the primary and, when
mixed, secondary narrative, the speaker whose position is expressed, a short
verbatim evidence quote, confidence and rationale. A quoted position alone is
not attributed to the author unless the text adopts or endorses it. Topic,
entities, source reputation and writing style alone are not evidence of a
narrative. Do not force neutral or unclear texts into either class.

Use different reviewer pools for topic and narrative when practical. If the
same people must do both, separate the tasks, randomize IDs independently, and
withhold completed sheets from the other pass. Two reviewers label every item;
a third reviewer adjudicates disagreements without seeing classifier results.
Retain both original judgments, uncertainty and the adjudicated record. The
adjudication does not erase disagreement or turn an AI review into human
validation. Do not treat unmarked secondary topics or narrative evidence as
negative evidence.

The topic and evidence tabs are in the [topic review template](templates/topic_annotation_blind.xlsx).
The [narrative review template](templates/narrative_annotation_blind.xlsx)
remains a separate task. These are master templates, not participant packets:
make an access-controlled task copy before sending it out. The Evidence copy
must contain only Evidence Guide and Evidence, not the Topic review sheet or
taxonomy. The Topic copy contains its Guide, Review and hidden Lists sheet, but
neither Evidence sheet. Use
independent random IDs for all three passes. Keep source/author/article IDs and
the cross-pass mapping in a separate local provenance ledger. Do not put author
IDs in blind workbooks.
Keep filled workbooks and the key out of Git.

The evidence table is a human-entry schema, not a runner input file. A local
converter must group rows by the private source crosswalk and facet. For a
present facet it collects all anchored spans; absent, unknown and unreviewed
must have no spans, and duplicate rows for the same source/facet must agree on
status. Signal and Carrier spans are collected separately from their role
columns. An empty role is `absent` only when the source and its relevant spans
were fully reviewed; otherwise keep `unknown` or `unreviewed`. The current
[`run_signal.py`](../experiments/algorithm_selection/run_signal.py) loader is
bound to the verified frozen Train join and is not a loader for a prospective
corpus. Do not pass new-corpus annotations to it or change the frozen data.
A local converter now joins the three passes using only the private crosswalk. It validates annotation states, anchored spans, source-text equality, IDs, and author/article disjointness across Train, Development and evaluation; it refuses a Test split. It is an input-preparation tool for prospective data only, not a loader for `run_signal.py` and not a route for modifying the frozen corpus.

The annotation inputs are split across the three blind passes: `E`, `U` and
Signal/Carrier in Evidence; `T` in Topic; `Y` in Narrative. The private
provenance ledger supplies `A`, article family, frozen split/overlap status and
rights evidence after the blind passes. Versioned feature code produces `Z`.
Thus the templates capture the required annotation fields. The initial
`context-u-v1` codebook and local converter are implemented; the private
author/article/provenance crosswalk, rights clearance and real-data validation
remain prerequisites to computation. They must not be inferred from the blind
workbook.

#### Initial context codebook and local annotation conversion

`U` is represented by six independent categorical fields: `domain` (broad subject area), `event_type` (decision/action/condition/outcome and related proposition types), `relation` (causal, attribution, contrast, etc.), `participant_pattern` (abstract roles without names), `target_type` (coarse target class), and `scope` (interpersonal through international). `other` captures a supported value outside the listed categories; `unknown` records missing or unresolved context. `new` is reserved for an adjudicated codebook extension using training-author material before any held-author evaluation, followed by a version increment. Evaluation authors cannot define or extend `U`. No field uses narrative labels, author identity, source identity, or classifier output. Evidence `E` remains the full anchored spans/facets and is not replaced by the coarse `U`. The six-value signature JSON and meanings are in the existing Evidence Guide sheet.

The converter is `neutralization.data.corpus_schema` in `src/neutralization/data/corpus_schema.py`. It joins independently blinded Topic, Narrative and Evidence workbooks through a private local crosswalk; validates all 12 facets and their four states, Signal/Carrier/Noise states, quote offsets, identical Original text, IDs and author/article split separation; then emits the prospective schema plus input and content fingerprints. It refuses unknown split names, including `Test`, and writes private output only under a `local/` path. Example invocation (replace local paths with the custodian-approved files):

```powershell
$env:PYTHONPATH = "src"
python -m neutralization.data.corpus_schema `
  --topic local/prospective/topic_review.xlsx `
  --narrative local/prospective/narrative_review.xlsx `
  --evidence local/prospective/evidence_review.xlsx `
  --crosswalk local/prospective/private_crosswalk.json `
  --out local/prospective/validated_annotations.json `
  --coverage-out local/prospective/ut_coverage.json
```

The converter does not create or infer missing annotations and is not the frozen `run_signal.py` loader. Signal, Carrier and textual-noise decisions are preserved per evidence unit and span; their overlap is allowed. `absent`, `unknown` and `unreviewed` remain distinct. The audit reports sparse `(U,T)` cells, author/article support, annotation-profile diversity and singleton-signature rates. A high singleton rate flags a potentially over-fine `U`; the audit is descriptive, thresholds are design warnings rather than power calculations, and status-profile diversity is not a semantic similarity measure. The converter was exercised only on synthetic workbooks. It has not been run on prospective-corpus materials; candidate rights and the sealed overlap registry remain unresolved.

#### Frozen Train compatibility audit

`EXP-CONTEXT-U-CORPUS-FIT-TRAIN-001` checks the existing Train-only annotations without fitting a classifier. The frozen Train CSV, AI Evidence, AI Signal/Carrier and AI Topic artifacts all match the same 96 `pair_id`s and exact Train hash; all 96 Evidence/Signal/Carrier spans pass source-quote/offset validation. The audit opens no Development or Test file. Evidence, Topic and Signal/Carrier are AI annotations; the binary narrative labels are the existing frozen labels, not independent human validation.

The AI role review marked Signal and Carrier present for all 96 sources, removable text noise absent for all 96, and statistical feature-level shortcut candidates unreviewed for all 96. This means the annotation does not establish an absence of statistical shortcuts; that channel was not reviewed.

The existing source-level facet states/spans and Signal/Carrier states/spans can be carried over without changing their annotations. A complete conversion to the new evidence-unit schema is not possible without adding unsupported structure: the runner bundle has no atomic evidence-unit IDs or types, no U signature, and no per-unit link among U, facets, Signal and Carrier. The verified Train export also has no article-family ID, so repeated sources cannot be counted as independent articles.

| Candidate signature | Distinct signatures / singleton signatures | `(U,T)` cells | Multi-author cells | Cells with both frozen labels | Interpretation |
| --- | ---: | ---: | ---: | ---: | --- |
| Full `context-u-v1` | Not computable | — | — | — | None of its six fields is present as an independent U annotation. |
| Six fields explicitly `unknown` | 1 / 0 | 13 | 9 | 8 | Honest missingness encoding, but it contributes no context information; cells reduce to Topic cells. |
| `domain` only, coarsened from AI Topic | 8 / 1 | 13 | 9 | 8 | 91 topics map to a broad domain and 5 remain unknown. Since domain is a deterministic function of `T`, conditioning on it alongside `T` adds no information. |
| Evidence facet-status profile (not U) | 60 / 45 | 89 | 3 | 1 | Retains only the 12 present/absent/unknown states plus Signal/Carrier status; 45 profiles occur once. |
| Full anchored Evidence payload (not U) | 96 / 96 | 96 | 0 | 0 | Exact spans make every source distinct; this is a high-cardinality stress test, not a proposed context signature. |

There are 13 Topic categories including Unknown, 21 occupied Topic–narrative cells, and 8 Topic categories with both frozen labels. Six of those eight have at least two authors represented under each label. However, only 1 of 9 authors contributes both labels (10 sources); Author–label Cramér's V is .9486. The 13 domain-proxy `(U,T)` cells include just 9 cells with multiple authors, and none reaches even the weaker floor of 5 authors with 2 distinct sources per author. Article-family independence is not established by this source-count diagnostic.

Reducing a real six-field U signature to `domain` would discard event type, relation type/direction, participant pattern, target type and scope, and would collapse within-domain distinctions. Setting all six fields to `unknown` discards all six context dimensions. The Evidence-status profile is a different object: it discards the actual proposition, participant roles, relation direction and wording while retaining only whether facets were marked. The exact anchored-E signature preserves more detail but yields no repeated contexts. None of these alternatives is a valid substitute for independently reviewed U.

**Conclusion:** the current corpus supports a coverage-only sensitivity pilot with the Topic-derived domain proxy, but that is equivalent to conditioning on Topic and does not test `context-u-v1`. A meaningful conditional-information estimate is not supported: full U is absent, the domain proxy is redundant with T, author and narrative are strongly confounded, and the available Evidence-status profiles are sparse. Before a bounded U-based pilot, independently review `event_type`, `relation`, `participant_pattern`, `target_type` and `scope` for all Train sources and adjudicate `domain` in a blind pass; keep all six fields independent of Topic labels, narrative labels and author identity. The exact aggregate and audit runner are [here](../results/algorithm_selection/EXP-CONTEXT-U-CORPUS-FIT-TRAIN-001.json) and [here](../experiments/algorithm_selection/audit_context_u_corpus_fit.py).

#### Blind AI evidence-unit pilot

`EXP-CONTEXT-U-ANNOTATION-PILOT-020` applies the frozen source-keyed sampler to the verified 96-source Train set before opening text. The selected 20 sources cover 9 authors. A blind AI pass produced 29 anchored evidence units, each with the six `context-u-v1` fields, Signal and Carrier status/spans, a textual-noise judgment, and uncertainty where needed. The decisions were made from Original text alone; author identity, frozen narrative labels, topic labels, rewrites and predictions were not part of the annotation packet. The exact model build is not exposed by the runtime. Existing AI Topic labels and frozen narrative labels were joined only after the decisions were saved, for aggregate coverage diagnostics.

All 29 evidence and role spans match their exact Original text and offsets. All units have at least four known U fields; 168 of 174 U values are known and 6 are `unknown`. Signal is present for 28 units and unknown for one context-poor quotation; Carrier is present for all 29. Textual Noise is absent for all 29 reviewed units. Statistical/style-feature noise remains unreviewed and is not implied absent. Eight schema-only adjudications are kept separately from the original decisions: seven unsupported `society_culture` domain values and one `condition` relation value use the codebook's defined `other` category, while their rationales remain unchanged. No codebook value was added and no evidence span was changed.

| Pilot diagnostic | Result | Interpretation |
|---|---:|---|
| Sources / authors / evidence units | 20 / 9 / 29 | Prespecified Train pilot only |
| Distinct full U signatures / singleton signatures | 28 / 27 | 27 of 29 units (93.1%) have a signature seen once |
| Signatures recurring across sources / authors | 0 / 0 | The lone repeated signature occurs twice within one source |
| Occupied `(U,T)` cells | 28 | No cell spans multiple sources or authors |
| Cells containing both frozen narrative labels | 0 | No within-cell narrative contrast in this sample |
| Span and schema validation | 100%; 0 schema errors after separate fallback mapping | Technical validity does not establish semantic validity |

The predeclared expansion gate failed: it required at least three signatures recurring across distinct sources, at least two recurring signatures spanning authors, and no more than 70% singleton units. This pilot misses the first two counts entirely and has 93.1% singleton units. The one within-source repeated signature groups two related allegations, but it does not show that different authors express a shared context signature; cross-source semantic convergence therefore remains untested. We stopped after the 20-source pilot and did not annotate the remaining 76 sources.

The high cardinality makes `(U,T)` coverage unsuitable for a conditional mutual-information estimate. Every observed cell is single-source, so author and narrative variation within context cannot be separated. This is a descriptive pilot with AI annotations, not a human audit or a test of the algorithm. The blind human workbook has only opaque IDs, Original text and empty response fields; decisions, source keys and row-level input remain under ignored `local/context_u_pilot_20261210/`. The public aggregate and manifest are [here](../results/algorithm_selection/EXP-CONTEXT-U-ANNOTATION-PILOT-020.json) and [here](../results/algorithm_selection/EXP-CONTEXT-U-ANNOTATION-PILOT-020.manifest.json).

#### Hierarchical context representation pilot

`EXP-CONTEXT-U-HIERARCHY-PILOT-001` compares three prespecified representations on the same 29 AI-annotated units. The group maps were frozen from the codebook semantics before calculating coverage. No narrative labels, topic labels or classifier outputs were used to define groups. Author identities were joined only after grouping to count support.

The intermediate level maps `governance` and `law_rights` to public institutions; `economy`, security, environment/science, health/services and media/communication remain separate domains. It maps decision/proposal to policy intervention, action/interaction to occurrence, condition/outcome to state or result, and allegation/evaluation to assertion or assessment. It groups actor-to-group with institution-to-public, policy-to-outcome with event-to-cause, person/group/institution targets, policy/claim targets, and resource/place targets. Relation and scope stay exact. The reduced level keeps only the domain parent, event parent and exact relation. Any unit containing `other`, `unknown` or `new` stays unclustered at parent levels; these codes do not assert that two contexts are alike.

| Level | Representation | Groups / singleton units | Units with `other`/`unknown` left unclustered | Multi-source groups | Multi-author groups |
|---|---|---:|---:|---:|---:|
| Full | Exact six-field equality | 28 / 27 (93.1%) | 0 | 0 | 0 |
| Intermediate | Domain and event parents; exact relation and scope; participant and target parents | 26 / 23 (79.3%) | 13 | 2 | 2 |
| Reduced | Domain parent, event parent and exact relation; participant, target and scope omitted | 24 / 20 (69.0%) | 13 | 4 | 3 |

Only 16 of the 29 units have six fields that can safely take part in parent-level grouping; the other 13 contain at least one catch-all or unresolved value. Within those 16 units, the singleton share falls from 87.5% at the full level to 62.5% at intermediate and 43.8% at reduced. These lower rates come from only three and four merged groups, respectively; the largest group has two authors. The count increase is therefore limited and does not establish a usable population-level context distribution.

Manual review found that the intermediate level groups a monetary/fiscal explanation for inflation with a political tax-cut outcome. These share a broad economic policy-to-result frame, but their mechanisms and outcomes differ. It also groups a contemporary diplomatic statement about Iran with a historical literary quotation about a military execution. The security and attribution frame is shared, but the propositions and settings are not interchangeable. The reduced level additionally groups election-rule restrictions with an election-theft claim, and a general party-truth evaluation with specific allegations about endorsing violent or conspiratorial content. These are related broad contexts, but the reduced key removes distinctions in action, target and evidential content.

The tested parent maps keep the relation code exact, so support, opposition, contrast, causality and attribution do not collapse into one class. That choice prevents direct directional merges but limits compression. Collapsing support, opposition and contrast into a single rhetorical-relation parent would erase orientation and could combine opposed evidence. The `other` value is also not a semantic class: it pools heterogeneous domains because `context-u-v1` has no `society_culture` code. Thirteen units with `other`, `unknown` or `new` therefore remain individual singletons at parent levels rather than being falsely grouped.

The literature supports hierarchies as explicit abstractions, not as automatically valid semantic equivalence. Resnik's taxonomy-based similarity uses shared information in a taxonomy and documents false matches from ambiguous senses. The Information Bottleneck literature offers hard and soft clusters but optimizes preservation of a chosen relevance variable; using narrative labels to build this hierarchy would violate the required independence. Runge's nearest-neighbor conditional-information evaluation covers sample sizes from 50 to 2,000 in its experiments; our 29 nested units from 20 sources fall below that range and are not independent observations. The hierarchy is therefore a descriptive representation audit, not an estimator or evidence of improved classification. See [Resnik (1995)](https://ijcai.org/proceedings/1995/59), [Slonim and Tishby (1999)](https://proceedings.neurips.cc/paper/1999/hash/be3e9d3f7d70537357c67bb3f4086846-Abstract.html), [Runge (2018)](https://proceedings.mlr.press/v84/runge18a.html), and the [review of hierarchical text classification by Zangari et al. (2024)](https://doi.org/10.3390/electronics13071199).

For full context $U$, author $A$, narrative $Y$, and a deterministic coarsening $C=g(U)$, conditioning on the parent is a different estimand:

\[
I(A;Y\mid C)=I(A;Y\mid U)+I(A;U\mid C)-I(A;U\mid Y,C).
\]

The two additional terms need not cancel. Coarsening can mix contexts that differ in author and narrative composition, increasing or decreasing the conditional association. It is not an unbiased approximation to exact conditioning. A hierarchy should report $I(A;Y\mid U_\text{full})$, $I(A;Y\mid U_\text{mid})$, and $I(A;Y\mid U_\text{reduced})$ as distinct targets when the sample supports them.

Semantic similarity or clustering could connect paraphrased contexts that differ in wording. Embedding similarity can also be high for contradictory or differently attributed claims, so a usable distance must preserve relation direction, negation, attribution, target and temporal setting. Soft conditioning could weight nearby contexts, for example $w_{ij}=K_\tau(d(U_i,U_j))/\sum_k K_\tau(d(U_i,U_k))$, but the bandwidth changes the bias-variance trade-off and the effective support $n_{\mathrm{eff},i}=1/\sum_j w_{ij}^2$. A fuzzy membership variable defines yet another conditioning target. None of these methods was fit here: the pilot lacks independent human similarity judgments and enough cross-author repetitions to choose a metric or bandwidth without tuning to this development sample.

The pilot supports keeping the full evidence and six-field U at the leaf, with the intermediate parents shown only as a descriptive sensitivity view. The reduced representation creates more overlap but loses material context; it is not selected for downstream conditioning. No expansion, classifier training, Development access or Test access occurred. All 29-unit semantic decisions remain local and AI-only. Aggregate metrics, mappings and code are [here](../results/algorithm_selection/EXP-CONTEXT-U-HIERARCHY-PILOT-001.json), [here](../results/algorithm_selection/EXP-CONTEXT-U-HIERARCHY-PILOT-001.manifest.json), and [here](../experiments/algorithm_selection/compare_context_u_hierarchies.py).

#### Controlled role perturbation pilot

`EXP-CONTEXT-ROLE-CONTROLS-PILOT-029` reuses the 20-source, 29-unit Train pilot to examine whether style cues can be changed independently from narrative meaning. It creates 29 synthetic source-anchored pairs: 8 target style change with narrative preservation, 7 target narrative change with style held close, 7 target a meaning-bearing Carrier change, and 7 change style and narrative together. These are controlled stimuli, not original publications or factual corrections.

The feature review found three practical groups:

| Feature group | Examples | Interpretation |
|---|---|---|
| Surface-form cues | Contractions, sentence segmentation, punctuation, dialect spelling and lexical repetition | Useful style proxies, but not automatically meaning-free. Dialect spelling can characterize a speaker; punctuation can change quotation scope; sentence length and repetition can shape emphasis. |
| Narrative content | Actors, propositions, stance, values, event details, numbers, attribution, negation, certainty and causal claims | These directly state or qualify the narrative and must remain protected unless a counterfactual change is intended. |
| Context-sensitive cues | Metaphor, irony, rhetorical questions, quantifiers, evaluative labels, quoted language and contrastive structure | Their function depends on context. A metaphor may be decorative in one passage and carry the author’s evaluation in another. Negation, a quoted label or a causal connective can determine who is asserting what and with what force. |

The AI-only feature inventory marked surface-form, narrative-content and Carrier cues in all 29 selected evidence units; it marked an explicitly overlapping or context-sensitive cue in 28. The units were selected as narrative evidence, so these counts describe this pilot’s review and do not estimate prevalence in the corpus. No lexical span was designated Noise solely because it looked stylistic.

The edits were screened by the same AI that drafted them. This is self-review, not independent blind review. Seven of eight style-targeted pairs passed the AI screen; the eighth contains a replacement-character encoding artifact and is excluded from clean comparisons. Seven narrative-targeted pairs passed. Six of seven Carrier-targeted pairs passed; one added an agent and motive not established by the source. Seven joint-change pairs passed. Passing this screen does not establish semantic preservation.

| Intervention | Pairs | AI self-screen | Pairs changing raw form counts | Pairs changing lexical or normalized proxies |
|---|---:|---:|---:|---:|
| Style target | 8 | 7 pass; 1 encoding exclusion | 8 | 8 |
| Narrative target | 7 | 7 pass | 3 | 5 |
| Carrier target | 7 | 6 pass; 1 unintended drift | 6 | 7 |
| Style and narrative together | 7 | 7 pass | 7 | 7 |

Raw form counts cover sentence count, function-word count, punctuation count and contractions. Lexical/normalized proxies cover token count, mean sentence length, function-word share, type-token ratio and punctuation per token. The narrative-only edits had median change zero on each proxy, yet several individual pairs changed raw counts or normalized/lexical measures. This shows that common author-style statistics can move when the narrative word changes, even when the sentence frame is held constant. It does not show that a classifier uses those differences or that the edits preserve meaning.

Before using these pairs to evaluate a Noise/Signal/Carrier detector, the protocol requires at least six rights-cleared pairs per condition after human review, two independent reviewers, at least 0.80 agreement on intended and critical preservation decisions, and no unresolved critical drift. The blind workbook is prepared locally with randomized A/B order and without intervention classes, source IDs, AI decisions or predictions. It has not been reviewed by people. Rights and derivative-use permissions are not recorded per source, so the workbook and all row-level source-derived material remain local and must not be distributed until that review is complete. The aggregate, code and this description contain no source text or row-level decisions.

This pilot is suitable for organizing a future human audit, not for estimating detector accuracy. No classifier was trained, no Development or Test data was accessed, and no U signature work was extended. The [aggregate result](../results/algorithm_selection/EXP-CONTEXT-ROLE-CONTROLS-PILOT-029.json), [manifest](../results/algorithm_selection/EXP-CONTEXT-ROLE-CONTROLS-PILOT-029.manifest.json) and [local packet builder](../experiments/algorithm_selection/build_controlled_role_pairs.py) record the design and reproduction limits.

#### Feature sensitivity follow-up

`EXP-CONTEXT-ROLE-SENSITIVITY-PILOT-029` applies the feature-sensitivity estimand in the theoretical protocol to the frozen 29 pairs. It does not change the variants, screen decisions, or protocol. The initial AI screen remains self-review: 27 pairs passed, one style pair was excluded for an encoding-integrity problem, and one Carrier pair failed after an unintended agent/motive change. The two excluded records and their reasons are preserved separately in the ignored local freeze.

The numerical estimates use only nine excerpt-level surface proxies. For each proxy, the scale is the sample SD of its original excerpt-level mean across the 20 Train sources. Within each source, eligible unit deltas are averaged; source means are averaged within author; author means receive equal weight. This follows the proposed nesting order, but it is **not** the protocol's confirmatory estimator: edits were not independently approved, the scales come from evidence excerpts rather than full documents, and the only eligibility screen is the same AI self-review that drafted the variants. The table reports mean absolute change divided by the pilot scale. Signed means, author-level variances, exact support, zero-change counts, and unavailable values are in the aggregate CSV/JSON. No inferential interval or significance test is warranted at this size.

| Surface proxy | Style only | Narrative only | Carrier only | Joint style and narrative |
|---|---:|---:|---:|---:|
| Token count | .062 | .032 | .141 | .981 |
| Sentence count | .920 | .081 | .470 | .644 |
| Mean tokens per sentence | .993 | .131 | .728 | .856 |
| Function-word count | .337 | .043 | .242 | 1.181 |
| Function-word share | 1.235 | .351 | .617 | 1.328 |
| Type-token ratio | .465 | .194 | .056 | .877 |
| Punctuation count | .313 | .000 | .215 | .593 |
| Punctuation per token | .548 | .076 | .560 | .666 |
| Contraction count | .850 | .317 | .198 | .476 |

The accepted-screen support is 7 pairs/7 authors for style, 7/5 for narrative, 6/4 for Carrier, and 7/5 for joint edits. These conditions have different samples and edit strengths, so their magnitudes are descriptive rather than a controlled ranking. Sentence length, function words, punctuation and contractions respond to style changes, while function-word share, type-token ratio and contraction counts also move in some narrative-only edits. Several surface proxies move under Carrier edits. The observed sensitivities therefore do not cleanly separate stylistic from narrative or Carrier roles. The AI reviewer marked the intended narrative-content field unreviewed in all seven joint edits; changes in stance were marked as intended, but this does not substitute for a separate review of narrative evidence.

The supported measurement map is narrow:

| Requested feature family | Measure in this pilot | Support and limit |
|---|---|---|
| Form and punctuation | Sentence count, punctuation count and punctuation per token | Measured on evidence excerpts; punctuation and segmentation may carry emphasis or scope. |
| Lexical | Token count and type-token ratio | Excerpt-level proxies only; vocabulary, named entities and topic features are not measured. |
| Function words | Fixed-list count and share | Computable proxy; list membership is not a semantic or stylistic gold label. |
| Syntax | Sentence count and mean tokens per sentence | Length proxies only; dependency and constituent structure are unsupported. |
| Negation, attribution, modality, claim strength, responsibility, causality and values | Existing AI pair-review statuses for some dimensions | Pair-level self-review only; no feature-level sensitivity values. Negation and modality are not separately structured in the frozen review. |
| Signal, Carrier and Noise candidate | AI feature-role inventory and pair-screen notes | Qualitative AI cues only; no independent spans or validated role-sensitivity measure. |
| Original formula components N and Q | Historical aggregate/rank summaries | No auditable same-source, same-feature score join to the 29 pairs. One raw pair component can be recomputed on the separately verified full-text Train Original/Few-Shot pairs; this does not validate historical composite N or Q. |

#### Formula-to-pilot compatibility audit: EXP-FORMULA-PAIR-COMPAT-TRAIN-001

The frozen 27-pair pilot is an excerpt-level controlled-edit study. The historical
formula is document-by-feature: it builds a word/bigram vocabulary on full
Original documents, represents each term by binary presence, and aggregates
across paired documents (and, for author/error components, author-held folds).
The nine existing pilot proxies are not substitutes for those features. In
particular, function-word share is not author association, punctuation count is
not structure-mask mutual information, and a change in a proxy is not a value
of historical `N` or `Q`.

| Component / version | Exact computation and unit | Inputs required | Valid on the 27 controlled pairs? | Full-text Train support and limit  | Full-text requirement | Multi-author / repeated-example requirement |
| --- | --- | --- | --- | --- | --- | --- |
| Vocabulary and `B` (V1-V3) | `B_ij=1[X_ij>0]`; word unigrams/bigrams from `TfidfVectorizer(ngram_range=(1,2), sublinear_tf=True, min_df=2)`. Unit: full document by vocabulary feature. | Full Original text; rewrite transformed with the same fitted vocabulary. | **No exact alignment in the published pilot output.** Its nine scalar proxies are a different feature space and are excerpt-level. Raw local variant text could be reprocessed, but would still be an excerpt-level diagnostic, not the historical document-level input. | Yes, on separated Train full texts. Feature vocabulary and IDF depend on the fit rows; fold vocabularies differ from a full-Train fit. | Yes; historical unit is a full source document. | At least two source documents for each feature to enter `min_df=2`; cross-author diversity is not required by the vectorizer. |
| `A` / `author_mi` (V1) | `rank(MI(B_j; author))`; empirical MI per feature, ranked across `p` features as `rankdata/p`. | Repeated full documents, author IDs, fit vocabulary. | **No.** The controlled edits do not form repeated author-level observations for this statistic. | Computable from Train documents and author IDs, but estimates author association, not style; the 9-author corpus is sparse and confounded. Not recomputed in this audit. | Yes. | Yes; repeated documents from multiple authors are required to estimate author association. |
| `label_mi` protection (V1-V3) | `rank(MI(B_j; Y))`; thresholded with stability to define protected features. | Full documents, narrative labels, vocabulary. | **No.** The 27 interventions are not a labeled feature-by-document training matrix for this purpose. | Train labels exist, but computing the protection mask is a separate fit-derived statistic and does not provide independent semantic validation. Not recomputed. | Yes. | Both narrative labels and repeated feature observations are required; multiple authors are not mathematically mandatory. |
| `pair_sensitivity` / `pair` (V1-V3) | `R_j=mean_i abs(B_ij-B^FS_ij)`, then rank across features. Unit: feature across paired full documents. | Original and Few-Shot full texts, one shared Original-fitted vocabulary. | **No for the 27 edits:** they are style/narrative/Carrier/joint excerpt contrasts, not the historical Original/Few-Shot contrast; their sample and unit differ. | **Yes for the raw component:** the existing separated 96-source Train Original/Few-Shot pairs were processed with the frozen V3 vectorizer settings, with no classifier or labels. Result: 916 features; 615 (67.1%) changed at least once; mean raw `R=0.0242`, median `0.0104`, 90th percentile `0.0521`, range `[0,0.4583]`. This is a fresh all-Train fit-vocabulary diagnostic, not a source-row join to the 27 pairs or a historical composite `N`. | Yes. | Paired full documents; multiple authors are not required for the raw mean, but the formula was used within fit partitions. |
| Conditional author association `author_cond` (V2-V3) | `sum_y P(Y=y) MI(B_j; author conditional on Y=y)`, then ranked. | Repeated authors within each narrative label; full text, labels and author IDs. | **No.** No such strata are created by the controlled edits. | Data fields exist in Train, but there is only one mixed-label author; single-author strata contribute zero by implementation and do not establish absence of association. Not recomputed. | Yes. | Yes; more than one author in a label stratum. Single-author strata return zero in the implementation. |
| `unstable` (V1-V3) | Rank of `1-stability_j`; stability is agreement of coefficient signs across author-held fits (V1 compares with a full-fit sign; V2/V3 use fold sign voting). | Full text, labels, multiple authors, fitted classifier per fold. | **No.** Pair edits contain no fold coefficient estimates. | Requires fitting classifiers; this audit did not train one. Not supported by the 27-pair measurements. | Yes. | Yes; several authors and successful author-held fits are required. |
| `error` (V1-V3) | Rank of positive feature contribution toward wrong OOF predictions; V1 uses full-fit coefficients, V2/V3 use the predicting fold's coefficients. | Full text, labels, fold predictions and coefficients. | **No.** Existing surface deltas are not errors or model contributions. | Requires classifier training and OOF prediction; not recomputed, as requested. | Yes. | Yes; multiple held-author folds and sufficient errors are needed; no-error folds yield tied zero raw values. |
| `helpful` (V3) | `1-rank(mean positive contribution toward correct OOF predictions)`. | Full text, labels, fold predictions and coefficients. | **No.** | Requires the same unavailable classifier-derived artifacts; not recomputed. | Yes. | Yes; multiple held-author folds and correct predictions are needed to estimate helpful contribution. |
| Reliability `q_j` (V3/Contextual) | `df_j/(df_j+3)`, where `df_j=sum_i B_ij`. | A defined fit corpus and its feature-presence matrix. | **Not as a matching pilot value.** Excerpt-level DF would change the unit and vocabulary support. | Computable on a specified full-text Train fit, but it is a frequency shrinkage factor, not evidence that a feature is reliable or semantic. Not separately interpreted as a pilot finding. | Yes for document-frequency values. | Repeated documents are required; author diversity is not required for `df`. |
| Semantic protection `P_ij` (V3/Contextual) | Token overlap between a feature and reviewed, source-anchored protected evidence; unknown evidence protects the row. | Exact source text, offsets/spans, tokenizer and fitted vocabulary; reviewed role states. | **Not supported by the aggregate 27-pair artifact.** The AI target labels for edits are not the same as a reviewed, per-variant anchored protection matrix. | Existing Train span annotations can support a separate run only after exact source/feature joins and role scope are verified; AI spans remain non-human evidence. | Yes; anchors must refer to the exact full source. | No multi-author requirement for mapping; independent review is needed for role validity. |
| `structure` (Contextual) | Mean over varying masks `m` of `MI(B_j;M_m)/H(M_m)`, clipped to `[0,1]`. Unit: feature across fit documents and extraction-field masks. | Same-document feature presence and field-completion masks for a fixed extraction run. | **No.** The controlled pairs have intervention categories, not extraction masks. | Requires a paired feature/mask dataset and varying masks; no such aligned mask matrix is part of this pilot. A completion status cannot be inferred from these edits. | Yes. | Multiple documents with varying extraction masks; multiple authors are not intrinsic to MI, but independent variation is needed. |
| `Q` / Signal (Signal extension) | Binary document by feature overlap: a vocabulary feature shares a token with an anchored Signal span; unknown remains unchanged. | Exact source text, Signal offsets, same tokenizer/vocabulary, explicit unknown status. | **No valid feature-level Q on 27 pairs.** Intended edit condition is not an anchored Signal label for each token/feature in each variant. | Possible only with exact per-source annotations and vocabulary alignment. AI-only spans can support exploratory mapping, not gold validation. | Yes; exact source text and aligned Signal offsets. | No for mapping a single row; repeated, independently reviewed examples are needed to evaluate role sensitivity. |
| `C` / Carrier (Signal extension) | Binary document by feature Carrier map; known Carrier features impose a floor `max(1,W)`. | Exact anchored Carrier spans/status and same vocabulary. | **No.** Intended Carrier intervention is not a feature-level Carrier annotation, and is not proof of preserved meaning. | Existing AI Carrier annotations need exact mapping and independent review before semantic claims. | Yes; exact source text and aligned Carrier offsets. | No for mapping a single row; repeated, independently reviewed examples are needed to evaluate protection. |
| Rank normalization and composite `N` / `G` | Average-tie `rankdata/p`; V3 weighted mean and `q_j`; Contextual `G_j=q_j*weighted_mean(C_kj)`, then row-specific evidence protection. | All component arrays from the same fit rows, same feature IDs, plus evidence. | **No.** There is no complete, compatible component vector or same-source/feature historical join. | Not reconstructed here. Historical aggregate/rank summaries cannot be joined to the pilot; no weights were changed. | Yes; same fit-row vocabulary and all required components. | Inherited from each component; author/error components require multiple authors. |
| Signal/Carrier feature weight `W` | `W_ij=1-alpha*N_ij+beta*Q_ij`; known Carrier applies `max(1,W)`; unknown roles leave weight 1. | Valid aligned `N`, `Q`, `C` for each source-feature cell. | **No.** The required aligned arrays are absent; constructing them from aggregate summaries would invent correspondence. | No new weights or model fit were run. | Yes; aligned source-feature N, Q and C. | Inherited from N/Q/C inputs; cross-author support is needed for any generalization claim. |

The full-text computation is reproduced by
[`audit_formula_pair_component.py`](../experiments/algorithm_selection/audit_formula_pair_component.py);
its [aggregate result](../results/algorithm_selection/EXP-FORMULA-PAIR-COMPAT-TRAIN-001.json)
and [manifest](../results/algorithm_selection/EXP-FORMULA-PAIR-COMPAT-TRAIN-001.manifest.json)
contain no feature strings, text, IDs, labels or author values. The historical
ranked component on full Train can be computed as a descriptive statistic, but
it is not a valid join to the 27 unit-level sensitivity rows. Few-Shot pairs
are the exact contrast for `pair`; Fixed Template Soft/Ultra can only define
separately named rewrite-sensitivity contrasts. Neither establishes semantic
preservation. Full text is necessary for corpus-level vocabulary, topic/entity,
syntax and author-repeated statistics, but it is not sufficient without the
corresponding annotation or model-fit inputs.

**What can be tested now:** the nine excerpt proxies and AI-screen outcomes
already reported above; plus the raw/ranked `pair` component on full Train
Original/Few-Shot documents. **What remains unsupported:** attribution of any
of those proxies to the historical `N` or `Q`, classifier-derived components
without refitting, mask association without extraction masks, and semantic
roles without aligned reviewed spans. Few-Shot and Fixed Template meaning
preservation still needs independent human review. No Development or Test was
opened, no classifier was trained, and no formula or parameter was changed.

Two separate blind reviewer packets were generated with independent row order and A/B orientation, no intervention label, source key, AI judgment, or classifier prediction. They have separate sheets for meaning comparison and evidence/Signal/Carrier/Noise spans, with `present`, `absent`, `unknown`, and `unreviewed` kept distinct. Synthetic practice examples are included. The packets and assignment key remain under ignored `local/`; item-level reuse and derivative rights have not been verified, so they must not be distributed. These AI-only calculations and packets are preparation for human review, not preservation validation or detector evaluation. No classifier, Development, or Test was used.

See the [feature table](../results/algorithm_selection/EXP-CONTEXT-ROLE-SENSITIVITY-PILOT-029.features.csv), [aggregate](../results/algorithm_selection/EXP-CONTEXT-ROLE-SENSITIVITY-PILOT-029.json), [manifest](../results/algorithm_selection/EXP-CONTEXT-ROLE-SENSITIVITY-PILOT-029.manifest.json), and [analysis code](../experiments/algorithm_selection/analyze_controlled_role_sensitivity.py). The [packet builder](../experiments/algorithm_selection/build_controlled_role_review_packets.mjs) reads the frozen local pilot and writes only to `local/`.

#### Coverage targets without forced labels

Recruit or retain 20-30 authors with verified authorship and reuse rights. Use
at least four shared topic families and the two existing narrative labels.
Build coverage from naturally occurring text; never require an author to
express both labels or relabel an author to fill a cell. The same author may
contribute to several topics and labels only when the texts support them.

| Topic by narrative cell | Minimum for an author-disjoint comparison | Preferred target |
| --- | --- | --- |
| Each of at least 8 topic-label cells | 5 future-cohort training authors and 2 prospective held-out authors, with at least 2 distinct articles per author in that cell | 3 distinct articles per author in the cell |
| Across the whole cohort | At least 10 authors contribute in 2 or more topic families | At least 15 authors contribute in 2 or more topic families |
| Within-author narrative change by topic | Attempt only if at least 8 authors have 2 or more topics with at least 2 articles in each observed author-topic group and naturally different narrative outcomes across topics | At least 12 such authors, spanning 3 or more topics each |

The first row implies 112 article-level items at its lower bound and 168 at the
preferred target if every cell reaches its author and article minimum. Authors
may recur across cells, but the Train and prospective held-out author sets must
remain globally disjoint. These are feasibility thresholds, not quotas for
individual writers. If a cell is sparse, report it as unsupported and narrow
the claim; do not fill it with fabricated, weak or source-derived labels.

The [computational planning requirements](theoretical_foundations_he.md#דרישות-להעברה-לתכנון-הקורפוס-של-מודל-1)
require repeated, independently reviewed `(U,T)` contexts across authors.
For a context reported as supported, target at least five training authors and
two independent articles per author, plus two author-disjoint evaluation
authors and two articles per author in the same context. These are cell-level
feasibility floors, not a total sample guarantee or a quota for forcing rare
contexts. Preserve distinct evidence contexts within the same topic, and seek
natural overlap of the same context across authors and both narrative labels
where it occurs. If either form of overlap is absent, mark the corresponding
comparison unsupported. Do not balance by relabeling or fabricate matched
pairs. Keep the full evidence structure `E` and context key `U` distinct in
analysis; report sparsity and uncertainty.

There are two different split protocols. For narrative generalization, all
articles by an author stay on one side of the train/evaluation boundary. The
conditional author-information probe is a separate diagnostic inside the
training-author cohort: it holds out article families while the same author
classes occur in fit and evaluation. It measures recognition of known authors,
not performance on an unseen author. Never use the author-held-out evaluation
authors to fit that probe or choose representations. These design floors do not
establish statistical power, and do not authorize opening Test or changing any
frozen split.

Collect several times more candidate items than the target to allow rights,
authorship, duplicate and label-quality exclusions. Sample by neutral topic and
source/time strata before narrative labels are known. Log collection rules,
source/article families, date ranges and exclusions. Group exact duplicates,
near-duplicates and multiple excerpts from one article before splitting. Keep
all texts from an author in one author-held-out partition. A separate topic-held-
out evaluation must also ensure both labels occur in the held topic and that
its authorship overlap is reported.

#### Use of the 429-text inventory and external authors

Treat the 429 excerpts and the external-author pool as candidate reservoirs,
not as prevalidated training data. First check source permission, author
attribution, article linkage, date, text integrity and prior annotation
exposure. Existing machine-proposed labels are sampling clues only. Human
reviewers must re-label topic and narrative from the text without seeing those
proposals. Exclude synthetic text from the human-authored corpus unless a
separate synthetic control is explicitly registered.

Do not move, relabel or reassign any source in the frozen Train, Development
or Test split. Build a separate prospective corpus version from items whose
split membership, rights and provenance are cleared. Do not read Test text,
labels, predictions or derived features. Before intake, a data custodian may
apply an already approved exact/near-duplicate and author-overlap exclusion
filter against the sealed split registry, returning only candidate-level
include/exclude flags and aggregate counts. If that privacy-preserving check
is unavailable, do not use candidates whose overlap status cannot be established.
The annotation team does not receive the Test registry or exclusion reasons.

Use external authors to fill topic and author-coverage gaps, not to supply a
preassigned narrative class. Recruit across the same predeclared topic and time
strata as the 429 inventory. Verify authorship and reuse rights independently.
Keep any future prospective evaluation authors out of training, codebook
revision and threshold selection. This proposal does not create or open a new
Test set and does not alter the existing one.

#### Source-channel rights check (2026-12-10)

The 429-source historical inventory and the external-author pool are not
currently cleared for intake: the former has mixed historical split roles and
no human source-label verification, and the latter has no accessible local
permission ledger or screened item package. Do not infer permission from a
public URL or from an author's public profile.

| Candidate channel | Verified source terms | Research fit and remaining gate | Current disposition |
|---|---|---|---|
| GovInfo Congressional Record | GovInfo describes it as the official record and states that republication is unrestricted except for copyrighted articles. It contains both spoken and inserted/appended material. [GovInfo scope and reuse notice](https://www.govinfo.gov/help/crec); [GPO public-domain and copyright policy](https://www.govinfo.gov/about/policies). | Promising for attributed original remarks, but keep it as a separate speech genre unless matched to comparable speech data. Exclude or separately clear copyrighted articles, inserted third-party prose and other marked material item by item. Metadata/author and topic search can identify candidates; it cannot establish their narrative label. | Candidate source only. No source text imported or labeled before custodian overlap screening. |
| The Conversation | Its republishing rules specify Creative Commons Attribution-NoDerivatives, require author/institution and outlet credit, and prohibit edits absent author approval. [Republishing guidelines](https://theconversation.com/us/republishing-guidelines); [CC BY-ND 4.0 deed](https://creativecommons.org/licenses/by-nd/4.0/). | Redistribution of unchanged text is permitted with attribution, but the planned blind packet suppresses author identity and the future study may transform text for modeling. Obtain rights review or explicit permission for these uses before copying full texts. Do not treat “free to read” as sufficient permission. | Not approved for an anonymized full-text packet or training at this stage. |

No candidate text can be promoted from metadata to the development corpus until a
custodian runs exact/near-duplicate and author-overlap checks against the sealed
split registry and returns candidate-level eligibility flags plus aggregate
counts only. The check must not expose Test text, labels, predictions, identities
or reasons to the annotation team. A local, custodian-run prototype is now at
[`src/neutralization/candidate_screening.py`](../src/neutralization/candidate_screening.py),
with synthetic-only coverage in
[`tests/test_candidate_screening.py`](../tests/test_candidate_screening.py).
It accepts random opaque candidate IDs, a rights-cleared metadata manifest,
candidate text files, and a keyed registry of source, author, article, exact-text
and shingle fingerprints. It checks Train, Development and Test internally but
returns only eligible candidate IDs and aggregate counts; it emits no per-item
reason, split, identity, or text. Rights must already be documented as cleared
for local storage, blind human review, AI annotation and research analysis.
This gate checks the attested status and evidence reference; it is not a legal
rights adjudicator.

**The real-data gate remains blocked.** No approved, complete three-split
fingerprint registry or custodian authorization was found in the available
manifests. Historical split files and mixed archives were not opened. Existing
whole-file checksums and Train-only manifests cannot establish Test overlap.
In the current workspace, `local/custodian/` is absent and no candidate-specific
rights ledger or evidence package is available. The screening code therefore
has not been run on real candidates.
Before real use, the data custodian must supply, outside Git and under access
control:

1. `local/custodian/sealed_split_fingerprints.json` — one row per frozen source
   with HMAC-SHA256 fields `source_hmac`, `author_hmac`, `article_hmac`,
   `exact_text_hmac`, and `shingle_hmacs`, plus the internal split label. It must
   cover the complete frozen Train, Development and Test inventories, and use
   the exact normalization/fingerprint versions enforced by the code. The
   candidate `source_key` must use the same stable source identifier convention.
2. `local/custodian/sealed_split_fingerprints.manifest.json` — schema and
   normalization versions, registry SHA-256, key ID, key check, all three split
   coverage counts under `record_counts`, the screening-only purpose, a
   nonempty `authorization_ref`, and the identity of the authorized custodian.
   The custodian must attest that the registry is complete and was produced
   under an approved protocol. If this registry does not
   already exist, explicit authorization from the data owner is required to
   create it; this prototype must not be used to inspect Test to build one.
3. `local/custodian/fingerprint.key` — a secret random key of at least 32 bytes,
   held only by the custodian. Never commit or send it to the annotation team.
4. For each candidate, a separate rights record with source/license evidence
   and explicit clearance for the four uses above. A source URL or “publicly
   accessible” status alone is insufficient.

The collector must assign each candidate a random 128-bit lowercase hex ID and
keep the ID-to-source crosswalk outside the screening output. `source_key` is a
stable canonical source identifier; `article_url` is separately normalized for
article overlap. The gate returns only the eligible opaque IDs and batch-level
counts. “Not released” deliberately combines rights, overlap, malformed and
insufficient-text cases so no row-level rejection reason is disclosed.

After those prerequisites are approved and verified, the custodian can run:

```powershell
python -m neutralization.candidate_screening `
  --metadata local/candidates/metadata.json `
  --text-dir local/candidates/text `
  --registry local/custodian/sealed_split_fingerprints.json `
  --registry-manifest local/custodian/sealed_split_fingerprints.manifest.json `
  --key-file local/custodian/fingerprint.key `
  --out local/custodian/eligibility.json
```

`eligibility.json` is the only result to share with the collection team. The
prototype does not generate the sealed registry, verify source-license claims,
or decide split membership; a failed or withheld candidate is simply absent
from the eligible-ID list. No real candidate text was screened in this task,
and the existing Train pilot remains the only source-level material used.

#### Detecting authors whose narrative varies by topic

This question is answerable only after independent topic and narrative
annotation, and only for authors with repeated articles across topics. For
eligible authors, report the topic-by-narrative counts and uncertainty for each
author-topic group. A practical exploratory model is
`logit P(Right-wing) = topic + author random intercept + author-by-topic random
intercept`, with partial pooling. Compare it with a topic-only model using
held-out authors and an author-cluster bootstrap. Report how many authors had
sufficient repeated observations and how many showed a credible within-author
change; do not turn a few sparse cells into a general rule.

This retrospective profile can characterize known authors. It cannot identify
an unseen author's future stance before seeing text. In the unseen-author
evaluation, never use author identity or prior author-label history as an input.
Use a topic feature only if a topic predictor trained on Train, or metadata
available at deployment, supplies it; human topic labels are for stratification
and diagnostic upper bounds, not a free inference-time feature. Report the
human-topic and deployable-topic conditions separately.

#### Corpus quality gates

| Dimension | Report | Minimum interpretation rule |
| --- | --- | --- |
| Provenance and rights | Verified author, article/source linkage, license or permission, prior exposure and split-overlap checks | Every included item has clear rights and a known split status; unresolved items stay out |
| Duplicate control | Exact hashes, near-duplicate clusters and article clusters | No cluster crosses an evaluation boundary |
| Coverage | Distinct authors and articles in every topic-label cell, before and after exclusions | All claimed cells meet the minimum above; otherwise limit the scope |
| Crossedness | Authors with multiple topics; authors with naturally different narratives across topics; author-label and topic-label contingency tables | Report sparse cells and Cramer's V with uncertainty; no single association statistic is treated as proof of separability |
| Annotation reliability | Raw agreement and Krippendorff's alpha for primary topic and narrative status; class-wise agreement, confusion matrices and adjudication rates | Target alpha at least .80; .67-.79 permits exploratory use with caution; below .67 requires codebook revision and a new blinded reliability batch |
| Uncertainty and exclusions | Unknown, neutral, mixed, low-confidence, adjudicated and excluded rates by topic and class | Keep these categories visible; do not convert them to a binary label to improve balance |
| Model evaluability | Author-held-out, topic-held-out and joint author-topic-held-out fold support; both classes in each scored fold | Score only supported folds and report macro-F1, balanced accuracy, mean within-fold AUC, calibration and per-cell counts |

The reliability cutoffs are project decision rules, not universal truths. High
agreement does not establish label validity. A corpus is suitable for the
separation question only if provenance, rights, duplicate control, cell support
and author-disjoint evaluation all pass. If the within-author variation target
fails, the corpus can still support broader author-held-out classification,
but not the claim that a typical author changes narrative across topics.

Reproduce the numeric analysis only with the private, frozen Train, topic and
self-audit inputs:

```powershell
$env:PYTHONPATH = "src"
python -m experiments.algorithm_selection.run_topic_shortcut_audit `
  --train local\recovered\20261208\converted\train_only.csv `
  --manifest local\recovered\20261208\converted\train_only.manifest.json `
  --topics local\recovered\20261208\corpus_confounds\blind_topics_original_ai.json `
  --audit local\recovered\20261208\corpus_confounds\topic_self_audit.json `
  --out local\recovered\20261208\corpus_confounds\fresh_topic_audit_aggregate.json
```

The output path must be fresh. The private judgments remain local; the
[aggregate result](../results/algorithm_selection/EXP-TOPIC-SHORTCUT-TRAIN-001.json)
contains no individual judgments, texts, authors, identifiers or predictions.
The run used Python 3.11.9, NumPy 2.2.5, SciPy 1.17.1 and scikit-learn 1.9.0.

## Crossed-corpus feasibility pilot

`EXP-CROSSED-CORPUS-PILOT-TRAIN-001` is a 30-source annotation pilot drawn
only from the hash-verified, frozen 96-source Train input. Before reading any
text, the sample was selected by taking the first 30 `pair_id` values under
`SHA256("corpus-pilot-20261210-v1|" + pair_id)`. Author, archived label and
text were not used for selection. No Development or Test data were opened.

One AI annotator (ChatGPT Codex, GPT-6 family; exact deployment build was not
exposed) reviewed anonymous Original text in two separate passes: topic first,
then narrative. Author fields, archived narrative labels, rewrites and model
predictions were withheld. Text itself can still reveal identity or political
cues. This is AI annotation, not human validation. Two separate human-blind
workbooks with the excerpts and blank decision fields are kept under ignored
`local/corpus_pilot_20261210/`; AI decisions and the post-annotation join are
separate local files. The workbooks must not be committed or redistributed
without rights review.

| Pilot result | Observed coverage |
|---|---:|
| Sources / authors | 30 / 9 |
| Primary topics under the predeclared taxonomy | 7 categories; T1 9, T2 6, T4 9, T8 3, T3/T9/T10 one each |
| AI narrative judgment | 27 clear and 3 uncertain (one returned Unknown); labels: 12 Left-wing, 17 Right-wing, 1 Unknown |
| Topics with both clear AI narratives | 3: T1, T2 and T4 |
| Authors with clear AI judgments in both narrative classes across sampled topics | 2 of 9 |

The pilot demonstrates candidate same-topic/different-narrative examples in
three broad topics, but does not meet the design threshold of four shared
topics or the author and article support required within each cell. Two
authors have different AI narrative judgments across their observed topics;
one of these patterns includes a disagreement with the archived source label.
This is a useful human-review target, not evidence that the author reliably
changes narrative by topic: sparse observations, single-reviewer uncertainty,
event and genre effects, and the provisional source labels remain competing
explanations. Among 27 clear judgments, 26 matched the archived source label
after the blind decisions were frozen. That descriptive alignment is not a
validity or accuracy estimate.

The existing 96-source audit provides a broader but non-equivalent signal:
its earlier single-review AI topic pass used 13 coarse categories, eight of
which contained both archived narrative labels; only one of the nine authors
has both archived labels, while eight have multiple AI-assigned topics. Those
topic annotations use a different taxonomy and are not independent human
measurements. The 96-source corpus therefore remains strongly confounded and
cannot establish that topic, author and narrative are separable.

The public inventory records 429 excerpts by 19 authors, but its audit found
no human source-label verification and its historical materials include
mixed split roles. The whole inventory is not a cleared development set. No
local evidence was found that the external-author pool has a permission ledger
or a physically separated, novel-author package. Do not inspect or ingest
either pool until a custodian checks rights, bylines, prior exposure and
duplicates, and returns only candidate eligibility/counts against the sealed
split registry. Keep future evaluation authors disjoint from model fitting;
do not open Test or alter current assignments.

With nine current Train authors, reaching the lower target of 20 authors
requires at least 11 more rights-cleared authors if those nine are retained
for a separate prospective training cohort. More may be needed after
eligibility filtering and to support all eight topic-label cells. The planned
minimum cell design implies 112 article-level observations across cells
(five training authors and two author-disjoint prospective holdout authors,
at least two texts per author-cell); these are natural-coverage requirements,
not instructions to elicit or assign a stance. The pilot itself is workflow
feasibility evidence only.

The aggregate and limitations are recorded in the
[pilot result](../results/algorithm_selection/EXP-CROSSED-CORPUS-PILOT-TRAIN-001.json).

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

## Operational Signal and Carrier audit

This section consolidates the existing Train evidence; it does not alter any
historical annotation, label, threshold, or model result. All span and role
reviews cited below are AI annotations unless an independent human review is
explicitly reported. No such independent human semantic validation is
currently available for these source materials.

### Definitions for empirical review

**Narrative Signal** is source-grounded evidence that supports an
interpretation of the author's narrative position: a claim or fact together
with its relevant actor, attribution, evaluative value, responsibility,
legitimacy, state role, and/or causal relation. A feature is not Signal merely
because it predicts the frozen narrative label. Its role must be justified by
the proposition it conveys in context. Signal may overlap with Carrier.

**Carrier** is the wording and relational structure whose preservation is
needed to retain the same proposition and its narrative force. It includes
referents and their roles, attribution and quotation scope, negation, modality,
quantification and numbers, intensity, responsibility, causal direction,
stance, and value evaluation. A carrier can be stylistically distinctive and
still be meaning-bearing. Carrier is a semantic preservation requirement; it
is not a guarantee that a classifier's feature weight is protected.

**Stylistic or statistical shortcut candidate** is a measurable property
(such as sentence length, function-word rates, punctuation, syntax, lexical
diversity, or formatting) whose association with author or label must be
measured on the relevant split. Such a property is not automatically
removable Noise: it may express stance or determine scope in a particular
context. Keep role statuses as `present`, `absent`, `unknown`, and
`unreviewed`; an unmarked span is not negative evidence.

For each proposed extraction or rewrite, reviewers should compare the original
and transformed texts on this checklist, marking each dimension
`preserved/changed/unclear/not applicable` and pointing to source spans:

| Dimension | Preservation question |
| --- | --- |
| Facts and numbers | Are all material facts, entities, quantities, dates, and comparisons retained without addition? |
| Attribution | Is the same person or institution making, reporting, denying, or quoting each claim, with the same scope? |
| Negation | Is polarity and the scope of negation unchanged? |
| Modality and certainty | Are possibility, obligation, prediction, allegation, and certainty unchanged? |
| Claim force | Is intensity, qualification, and rhetorical force retained? |
| Responsibility | Are the same actors assigned the same actions, duties, blame, or accountability? |
| Causality | Are causal direction, mechanism, and strength unchanged, without turning correlation into cause? |
| Stance and values | Does the author's position and evaluation of the relevant values remain the same? |
| State role and legitimacy | Are the proposed/performed state role and legitimacy judgments retained where present? |

### Existing evidence and failure modes

| Mechanism / evidence | What it supports | Failure or open limit |
| --- | --- | --- |
| Lexical anchored extractor (`anchored_evidence.py`) | Returns exact, unmodified source sentences and offsets when a finite list of English cues is detected; this avoids fabricated wording. | It is cue screening, not semantic parsing. Claims with implicit stance, evidence without listed cue words, long-distance attribution, irony, or context outside the selected sentence can be missed. An evidence-only view can omit connective context even when the extracted sentence is exact. |
| Semantic feature mask (`semantic_mask.py`) | Protects tokens overlapping selected claim spans, with fail-closed behavior when a representation is missing. | Token overlap loses word order, scope, relations, and sense. It can protect common tokens too broadly and can miss an omitted claim before masking. Its cue set does not establish that the span is Signal or that the rest is Noise. |
| Selective edit gate (`semantic_protection/selective.py`) | Requires complete facet coverage, exact source offsets, no overlap with protected spans, and all-facet preservation review; unknown/unreviewed leads to abstention. | This is a conservative software gate, not evidence that the facets are complete or the reviewer is accurate. It may leave no safe candidates; it does not ensure that the reviewer sees whole-text context or detects subtle causal/attribution drift. |
| 96-source Signal/Carrier annotation and alignment | AI annotated Signal and Carrier present in 96/96; removable textual Noise absent in 96/96; statistical shortcut candidates unreviewed in 96/96. In 53 alignment cases, AI adjudication found 36 missing narrative evidence items and 17 boundary/multi-facet cases. | AI-only judgments. They show the 12-facet schema can omit relevant evidence; they do not estimate extraction precision/recall. Merging spans fixes only geometry, not a missing proposition. The source-level package lacks independent human validation. |
| Few-Shot preservation pilot (`EXP-FS-PRESERVATION-TRAIN-PILOT-010`) | In 10 Train pairs, 9 grew in characters and 8 had lower moving TTR; AI review found risk ranging from low to high, including scope/conditional and irony/stance concerns. | Small, AI-only pilot; not a prevalence estimate or causal test. Reduced style-proxy author accuracy (.406 to .240) and increased word/bigram author accuracy (.438 to .531) are separate closed-set diagnostics, not evidence that narrative meaning was preserved. |
| Fixed Template Soft/Ultra review (`EXP-FIXED-CODEX-TRAIN-004B`) | For 6 variants from 3 Train sources, AI review marked claim omission and meaning change in all six; numbers were retained, while attribution changed in 2, responsibility in 2, modality in 4 (2 more unclear), causality in 4, and claim force in all 6. | Tiny, AI-only sample; exact model build unknown. It flags concrete risks but cannot estimate a population rate. |
| Signal/Carrier weighting (`EXP-SIGNAL-TRAIN-001`) | On the same 96 Train sources and 24 held-author-pair folds, mean-fold AUC was .652 Original, .642 Signal, .623 Combined, and .624 Carrier. | None improved AUC over Original or its matched random control. Weight floors protect selected feature weights, not proposition semantics. The run is exploratory Train evaluation, not independent human validation or Test performance. |
| Controlled role pairs (`EXP-CONTEXT-ROLE-CONTROLS-PILOT-029`) | AI self-screen retained 27 of 29 source-anchored synthetic pairs; it detected an encoding problem and an unintended responsibility/motive change in a Carrier edit. | AI self-review is not independent. These pairs are not real rewrite-preservation labels or a valid detector-accuracy benchmark. |

These results distinguish four questions that must not be collapsed:
whether author predictability falls, whether style statistics change, whether
narrative classification changes, and whether narrative meaning is preserved.
The existing evidence does not establish one as a proxy for another.

### Recommended empirical representation

Use a source-anchored proposition representation for evaluation, not a label
predictor's feature list as a definition of Signal. Each evidence unit should
record (a) exact source span(s), (b) proposition/fact, (c) actor and target
roles, (d) attribution and quote scope, (e) polarity, modality, quantification
and force, (f) responsibility and causal relations, (g) stance/value and
legitimacy/state-role interpretation, and (h) separate overlapping statuses
for Signal, Carrier, textual Noise candidate, and statistical feature
candidate. Keep `unknown` and `unreviewed` explicit. The relation between a
claim and its supporting fact should be represented directly; the existing
12-facet source-level bundle does not provide a complete atomic claim graph.
In particular, it has no separate `legitimacy` or `state_role` facet, although
the lexical candidate extractor has a limited legitimacy cue. Those
dimensions must not be inferred as covered by `values` or `responsibility`.

For the human criterion, compare original to extracted/re-written material
with two independent blinded reviewers. Hide method names, AI decisions,
labels, predictions, author identity, and intervention type; randomize order
and left/right orientation. Reviewers first make independent decisions, then
adjudicate disagreements without overwriting raw reviews. A source-level
transformation fails the preservation gate if a material fact, attribution,
negation, modality, force, responsibility, causality, stance, or value changes
or is unresolved. Automated exact-span, number, named-entity and negation
checks are useful flags only, not proof of semantic preservation.

### Human review materials and exact blockers

The local workspace contains blinded A/B packets for the 29 controlled edits
(`reviewer_A_blind_packet.xlsx` and `reviewer_B_blind_packet.xlsx`), the
corresponding blind review workbook, an evidence-unit review workbook, and
separate AI-topic and AI-narrative review workbooks. These are local artifacts;
the `human_labeling_AI_review.xlsx` workbook is explicitly AI-labeled and is
not a human reference. The controlled-pair packets omit AI judgments and
condition labels, but cover only those 29 synthetic, source-anchored edits. A
new Train-only package now fills the comparison gap at pilot scale: 24
distinct sources, six each for Original/Few-Shot, Original/Soft, Original/Ultra,
and Original/source-anchored evidence-only. The two reviewer workbooks contain
the same comparisons with independent row order and A/B orientation; method
and source keys are in a separate ignored local file. The reviewer sheets
contain no AI decisions, labels, author IDs, predictions, or method names. The
package builder is
[`build_blind_preservation_packets.py`](../experiments/algorithm_selection/build_blind_preservation_packets.py).
The ignored local outputs are
`local/narrative_preservation_review_20261215/reviewer_A_blind.xlsx`,
`reviewer_B_blind.xlsx`, `private_pair_key.json`, and `manifest.json`; the
manifest records Train, builder, and workbook fingerprints. These workbooks
are prepared but not reviewed, and their creation does not clear rights for
external access. To regenerate locally from the verified Train export, run
`$env:PYTHONPATH = "src"; python -m experiments.algorithm_selection.build_blind_preservation_packets`.

Before any reviewer receives the prepared files, a rights steward must record
per-source clearance for researcher storage, anonymized display of the
original and derivative to two reviewers, and annotation retention; both
reviewers must be authorized recipients. The current rights inventory does
not establish these permissions for the selected 24 sources. Until then the
workbooks and private key stay under ignored `local/` and must not be
distributed. If any item is not cleared, replace it using the same
predeclared, deterministic Train-only selector and regenerate both packets
and key. No Test or Development materials were needed or included.

## Signal and Carrier extraction failure audit

`EXP-SIGNAL-CARRIER-FAILURE-TRAIN-001` is an aggregate-only diagnostic of the
existing extractors and annotations. It does not change the extraction code,
labels, or prior decisions, and it fits no classifier. The detailed sample is
the pre-existing 20-source, nine-author `select_train_pilot` cohort, selected
by source/author keys before text review (seed 20261207). The failure analysis
itself is retrospective and exploratory, not separately preregistered. The evidence and
role decisions are AI-only. In the sample review, the existing spans and
alignment rationales were visible; this is not a new independent or human
review. No individual text, source key, span, or rationale is in Git.

### Aggregate failure evidence

| Diagnostic | Result | What it does and does not show |
| --- | --- | --- |
| Signal/Carrier span coverage, all Train | Signal mean .416; Carrier .262; union .566 of source characters | Exact-span geometry only; high coverage is not semantic completeness, and low coverage is not necessarily an omission. |
| Annotation-batch contrast | Canonical 20: Signal .955, Carrier .298, union .973. Other 76: Signal .274, Carrier .252, union .459. | The canonical 20 were reviewed in a Model 2 AI batch; the remaining 76 in a Codex AI batch. Exact model versions are unavailable. Signal coverage is higher in the first batch within each narrative class and in all 9 authors with sources in both groups; mean within-author difference is +.688. The texts are different, so annotator, batch, source selection and topic remain confounded. This is a major consistency warning, not a causal estimate of annotator effect. |
| Fixed 20-source sample and old alignment review | 10 sample sources were among the preselected 53 alignment cases; all 10 were adjudicated as missing narrative evidence from the 12-facet bundle and all 10 supplements map to `facts`. | The other 10 sample sources had no such alignment case and are unreviewed for this specific failure, not successful negatives. The 53 cases were mismatch-selected, not sampled to estimate prevalence. |
| All 53 AI alignment cases | 36/53 (67.9%) marked substantive evidence missing; 17/53 were boundary or multi-facet/schema cases. The 36 supplements comprised 27 `facts` and 9 `stance`. | The annotations point to incomplete proposition coverage. The facet assignment itself may push argument premises into `facts`; this does not prove that the extractor generally prefers facts over interpretation. |
| Alignment cases by frozen narrative class | Left: 20/27 missing; Right: 16/26 missing. | Difference is descriptive within a selected mismatch set, not a class-specific failure rate for all 96 sources. |
| Alignment cases across authors | All 9 authors have at least one missing-evidence case; the author-specific share among flagged cases ranges .444–1.000 (median .750; denominators 1–10). | Small, uneven denominators; cannot establish an author effect. |
| Rule-based lexical extractor | 13/96 sources yielded no anchor sentence; mean selected fraction .541; mean 1.56 sentences. In the fixed 20, 4/20 yielded no anchor and mean coverage was .560. | Cue coverage varies by text and is not a semantic recall measure. Zero means no listed cue fired, not that narrative evidence is absent. |
| Rule-based extractor by narrative class | Zero-anchor cases: 3/50 Left and 10/46 Right. | Potential vocabulary/style interaction; author, topic and class are confounded. This is not evidence that one narrative lacks Signal. |
| Existing evidence-view classification | AI Signal+Carrier F1 .396 / mean-fold AUC .547; Original+Signal .476 / .631; Original .480 / .652. | The new views failed their fixed descriptive comparison gates. Classification differences do not diagnose which semantic item was omitted. |

The separate closed-set author probe scored .304 on Signal+Carrier versus .438
on Original, while the topic probe scored .354 against a .177 majority
baseline. This suggests author cues become less accessible to that probe while
topic cues remain accessible; neither is an invariant-author test. The
Original+Signal arm retains the complete Original text, so its lower score
cannot be attributed to deleted source content; its extra TF-IDF block changes
the representation and regularization.

The qualitative reading of the fixed sample's existing adjudication records
shows recurring omissions of temporal/purpose sequences, conditional scope,
central claims and intermediate premises, multi-step causal arguments, and
quotation or contextual framing. The 20-source comparison also exposes a
specific weakness in rule-based selection: several passages with an argument
or evaluative interpretation but no listed cue produce no evidence sentence;
date/number cues can select a numeric fragment without its surrounding
context. In one abbreviation/initial case, sentence splitting and later
concatenation yielded a malformed fragment. These are AI diagnostic
observations from the fixed sample, not human-validated error rates.

### Context, attribution, and narrative relations

The lexical extractor chooses whole sentences by a finite set of English
tokens. It is not a claim parser. Its cue list cannot reliably resolve which
speaker owns a claim, the scope of a quotation, pronoun antecedents, or the
relation between adjacent propositions. In the inspected fixed sample,
contractions and conditional causal wording were missed; the rule set's
negation pattern does not reliably match common apostrophe contractions.
Abbreviations and initials can interact with its punctuation-based sentence
splitter. Selected nonadjacent sentences are joined with a space, which removes
the unselected discourse that could connect or qualify them.

The AI Signal/Carrier view is also extractive, but its exact spans are not a
complete semantic representation. In the evaluation runner, the union is
sorted and deduplicated, then separated spans are joined with spaces. This
preserves characters but does not encode a claim graph or retain the omitted
bridges, attribution scope, contrast, chronology, causal direction, or
conditional relation explicitly. The 12-facet bundle records source-level
facets and spans, not atomic claims linked to supporting facts. The 53-case
audit found that simply merging span boundaries resolved only two additional
Signal spans; most findings were substantive omissions, not geometry alone.

Attribution, negation, modality, responsibility, causality, stance, and values
have existing AI labels, but those labels mark evidence presence, not whether
the extracted view preserves scope and relation. Legitimacy and state role
are not separate fields in the 12-facet schema. The character-overlap mask
protects feature weights associated with spans; it cannot guarantee that
negation, speaker, responsibility or causality remains interpretable.

### Diagnosis and recommendations

The evidence supports several plausible, interacting failure causes:

1. **Inconsistent Signal span criteria.** The .955 versus .274 Signal coverage
   contrast, persisting within all authors and both narrative classes, is too
   large to treat the two annotation batches as interchangeable. Different
   text composition and topic still prevent assigning the gap to the AI
   reviewer alone.
2. **Incomplete facet schema and claim coverage.** The 36 substantive
   adjudications, including missing central propositions, conditional claims
   and argument premises, show that the 12-facet representation is not a
   complete inventory of narrative evidence.
3. **Lexical cue recall and boundary limits.** Thirteen texts have no rule
   anchor; number/date selection and abbreviation splitting can produce
   irrelevant or malformed fragments.
4. **Relation loss after selection.** Exact quoted spans can still lose
   discourse links when nonselected material is removed and disjoint spans
   are concatenated.
5. **Signal/Carrier scope is not operationally calibrated.** Broad Signal
   spans nearly reproduce the source in the canonical 20, while much narrower
   spans appear in the remaining batch. Neither coverage level has been
   independently certified as the right semantic boundary.

Do not treat extracted spans as verified Signal, unselected text as Noise, or
the classifier's changes as proof of semantic loss. Before another efficacy
claim, the same frozen texts should be independently annotated under one
shared guideline; reviewers should mark atomic claims and supporting facts,
attribution and quote scope, negation, modality, force, responsibility,
causality, stance/values, legitimacy/state role, and the discourse links
between claims. Compare raw judgments before adjudication. Add contrastive
examples for implicit claims, conditional arguments, irony, contractions,
abbreviations, dates, quotations, and multi-sentence causal sequences. Use
human review to estimate omission and relation-preservation rates; keep the
lexical and AI span systems distinct in the analysis. Existing local review
workbooks remain subject to the per-source rights and reviewer authorization
gate above.

The safe aggregate, input/code fingerprints, and reproduction command are in
the [experiment result](../results/algorithm_selection/EXP-SIGNAL-CARRIER-FAILURE-TRAIN-001.json),
[manifest](../results/algorithm_selection/EXP-SIGNAL-CARRIER-FAILURE-TRAIN-001.manifest.json),
and [audit runner](../experiments/algorithm_selection/audit_signal_carrier_failures.py).
The runner validates exact Train offsets and the frozen 20-source sampler;
it writes aggregate counts only. From the repository root in PowerShell, run:

```powershell
$env:PYTHONPATH = "src"
python -m experiments.algorithm_selection.audit_signal_carrier_failures
```

It never reads Development or Test.
