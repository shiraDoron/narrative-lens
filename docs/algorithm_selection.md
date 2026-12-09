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
