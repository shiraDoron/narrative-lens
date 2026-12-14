# Narrative-preserving selective neutralization

## Status and scope

`EXP-SEL-SYNTH-001` is a synthetic software-control experiment, not evidence of
preservation or useful neutralization on real text. The 20-source AI role
annotation pilot for `EXP-SEL-TRAIN-020` is complete, with a separate AI
review, but low span overlap means it is not ready for expansion or model
selection. The frozen text-edit experiment remains **not run**. The separate
Signal/Carrier classification experiment has now run with adjudicated
AI-only evidence on 96 Train sources; it did not meet the frozen improvement
rule. A physically separated 96-source Train recovery is available locally and was checked
against its recovery manifest. It is not byte-identical to the historical
join. The historical mixed archives and Test were not opened.

The code proposes two *candidate* types: initial conversational markers and
repeated question/exclamation marks. Neither is assumed to be stylistic noise.
Source-anchored evidence and an independent reviewer are external inputs, not
implemented extractors. Every narrative dimension must be assessed; facts need
an anchored span, and missing/unknown evidence or a changed/unknown/missing
review judgment causes abstention. Candidates cannot overlap protected spans.
Each accepted edit is reviewed cumulatively against the original. Offsets are
Unicode character offsets into the original. The API does not prove that the
provided evidence is complete, the reviewer is independent or the judgments are
correct. Results and any source evidence, edits and review judgments remain
local. Classification outputs must never be shown to the evidence annotator or
preservation reviewer.

## Preregistered synthetic paired-subspace study — EXP-PAIR-SUBSPACE-SYNTH-001

This protocol is fixed before generating results. It uses fictional numerical
representations only, never real texts, Development or Test. The objective is to
identify when paired-difference projection can and cannot suppress a style factor
while retaining a narrative factor and a Carrier; it is not a text algorithm.

**Design.** Five seeds `(7,19,31,43,59)`; each creates 24 fictional authors,
16 for fitting and eight entirely held out, 48 observations per author. Style
combines an author-specific effect and document variation; the held authors'
style distribution is shifted. Generate latent continuous narrative `e`, Carrier
`c` and style `s` and a five-dimensional rotated representation. Six conditions:
orthogonal independent directions; correlated `s,e`; a narrative direction
coinciding with style; nonlinear mixing; systematic contamination of style pairs
with changed `e,c`; and a nonidentifiable single shared direction for all three.
Conditions share seeded author/data draws as far as their generating laws allow.
In each training document create independent style, narrative and Carrier
counterfactual views from known synthetic latent variables; in the contaminated
condition style changes also change both protected variables. These synthetic
edit labels are assumed, not evidence that real pairs can be obtained or verified.
Latent values and protected evaluation outcomes never enter deployable transforms.

**Arms, all trained on training authors only.** Original; the existing
`contextual_noise` / `signal_noise_weights` formula with `α=β=.5`, supplied
with simple fit-only pair-derived synthetic proxies for N, P, Q and Carrier;
ordinary rank-one PCA removal learned on the unpaired training representation;
rank-one removal learned as the dominant singular vector of *style-pair*
differences; a random unit-direction removal with the same rank; and an oracle
removing the true generating model's linear style direction. The oracle uses
generator knowledge, is diagnostic only and is not a general upper bound, notably
for nonlinear effects or overlapping directions. All projections are fixed linear
maps applied to new representations without held-out labels or pairs; parameters,
rotation, scores and PCA never fit on held authors. The original formula arm
uses the original equation and its protection/unknown behavior, but the
pair-derived score and role proxies are deliberately simplified inputs rather
than a reproduction of historical N/Q estimators; report that limitation.

**Metrics.** On the same held authors, evaluate recoverability of true synthetic
`s,e,c` with separate refitted Ridge and multi-output ExtraTrees regressors:
R² relative to held outcome means, also reporting each arm's difference from
Original. Style R² is a probe, not mutual information or verified removal.
Separately report a frozen Original-trained Ridge decoder's normalized
prediction shift for `e,c`, plus held-author narrative AUC for `1[e>0]` with
logistic classification refitted for each arm. Normalized intervention energy
is `mean(||Z'−Z||²)/mean(||Z||²)` on the same held documents. Random and
other projections match rank, **not necessarily intervention energy**; publish
the energy and do not call the comparison magnitude-matched. Every metric is
synthetic-only, grouped by scenario and seed; the independent unit for claimed
transfer is the author, not each document. There are no inferential intervals
or claims of real-author generalization.

**Prespecified success rule.** For each condition, average over the five seeds.
The paired method passes that condition only if all hold: (1) style R² falls by
at least `.10` for both Ridge and ExtraTrees versus Original; (2) narrative and
Carrier R² each fall by no more than `.03` for either probe; (3) narrative AUC
falls by no more than `.02`; (4) normalized energy is at least `.05`; and
(5) style R² reduction exceeds the random rank-one control by at least `.05`
for both probes. All comparisons use seed-paired results. Passes are descriptive,
not statistical equivalence tests; negative R² and increases in R² are retained.
There is no selection of seeds, dimensions or thresholds from held data. Failure
in any condition is retained and cannot be offset by success elsewhere.
Projection only in the orthogonal clean condition would support merely a
conditional feasibility statement, not deployment. If the oracle is unable
to preserve protected content in the shared-direction case, this is a property
of the specified generator and linear projection, not a proof about all channels.

**Mathematical premise.** Let `ΔS=φ(x_style)−φ(x)` from a valid style-only
edit. If the encoding is linear in an additive style factor and edits span its
directions without changing `e,c`, the row span of many `ΔS` estimates the
observable style-change subspace. Removing it by `I−uuᵀ` with unit `u` preserves
other signals only when their represented directions have no component along `u`
or their information remains recoverable from other coordinates. Correlation is
not geometric overlap and orthogonality is not independence. When narrative,
Carrier and style changes share the same observed direction, these assumptions
fail and pairs alone need not identify a safe separation; nonlinear mixing can
make the direction depend on context. The precise protocol and outcomes will be
added below after execution, without rewriting this rule.

### Mathematical comparison and identification

The following comparisons are a **retrospective literature review**, not
historical sources of the weighting formula or proof that these assumptions hold
for language. Only the linear paired-direction projection was implemented here.

| Approach | Identification, inputs and limitations |
|---|---|
| [Subspace projection](https://ocw.mit.edu/courses/18-06sc-linear-algebra-fall-2011/pages/least-squares-determinants-and-eigenvalues/projections-onto-subspaces/) | For a **known** orthonormal basis `U`, the Euclidean projection `UUᵀ` and residual `I−UUᵀ` are unique, although the basis itself is not. A style subspace must first be identified; orthogonal projection loses any protected component in that subspace. PCA removes variance, not necessarily style. |
| Orthogonal decomposition | For a fixed inner product and specified subspace, `z=UUᵀz+(I−UUᵀ)z` is unique. This is geometry, not an assertion that narrative and style are independent or even separable; a different metric or subspace changes the decomposition. Non-orthogonal direct-sum (oblique) projections require additional identified complementary subspaces. |
| [John et al. (2019), content–style disentanglement](https://arxiv.org/abs/1808.04339) | Reconstruction, label and adversarial objectives encourage latent separation using style labels and a bag-of-words content proxy. Latent parts are not uniquely identified by these objectives alone; in this study sentiment may itself carry narrative. Model-specific adversary failure does not certify no information. |
| [Khosla et al. (2020), supervised contrastive loss, Eq. 2](https://ar5iv.labs.arxiv.org/html/2004.11362#S3.E2) | Pulls same-label positives together relative to other batch items, with a temperature parameter. It needs reliable positive/negative relations and sufficient diversity; same narrative label does not guarantee identical evidence or Carrier. This is not a unique decomposition, and the paper's image results do not prove text preservation. |
| [Hyvärinen & Oja (2000), ICA review](https://www.cs.helsinki.fi/u/ahyvarin/papers/ICA.shtml) | In the square invertible **linear** mixture of mutually independent sources, at most one Gaussian source gives identification up to scale and permutation under the model assumptions. It needs enough observations and non-Gaussian independent sources; correlation, shared effects or nonlinear mixing can break the result, and ICA cannot name a component as narrative without external evidence. [Nonlinear ICA](https://arxiv.org/abs/1805.08651) has identification results only under extra auxiliary-variable and distributional assumptions. |

[Locatello et al. (2019)](https://proceedings.mlr.press/v97/locatello19a.html)
show a nonidentifiability limitation for unsupervised disentanglement without
suitable inductive biases. Their theorem does not prove that our pairs are
uninformative: it explains why a claimed semantic decomposition needs explicit
assumptions and supervision. [Kaushik et al. (2020)](https://arxiv.org/abs/1909.12434)
use human label-changing edits; our style-preserving pairs require a separate
validation and are not automatically clean causal interventions.

For illustration, let `Δ_s=M_s δs` for clean linear style-only changes and
let `D` stack these row differences. If sampled `δs` span all style directions,
then `rowspan(D)=colspan(M_s)`; one leading singular vector in our experiment
estimates only a **rank-one** direction, with unique axis up to sign when the
top singular value is distinct. This is a sufficient idealized condition, not
an assumption of independence between style and narrative. Narrative/Carrier
pair differences can diagnose overlap, but interpreting differences requires
preservation checks and repeated coverage. If `colspan(M_s)` intersects a
protected change space, removing the whole overlap also removes represented
protected change unless redundant protected information is available elsewhere.
When `Δ_s` is contaminated by `M_e δe+M_c δc`, or when nonlinear derivatives
vary with context, its leading direction is not generally pure style.
Absolute sensitivities or pooled magnitudes alone do not identify orientation.
If the same observed coordinate equals `s+e+c`, the observed sum and its
paired responses need not identify the original components. These are
algebraic statements under the examples' assumptions, not causal findings
about the corpus.

### Results of EXP-PAIR-SUBSPACE-SYNTH-001

The frozen protocol above was committed as `b186e9c` **before** the runner was
executed. All data are synthetic; no text, Development or Test was used. The
five-seed means below are descriptive; no confidence intervals or claims about
real authors or narrative preservation follow. `S/E/C` denotes synthetic
style/narrative/Carrier R²; `L` is Ridge and `T` is ExtraTrees. Negative R² is
possible under author shift and means worse than predicting the held-set mean,
not negative information. AUC is held-synthetic-author narrative AUC after
refitting; `Energy` is the normalized squared change. `Oracle` knows the
generator's direct style axis and is **not deployable**. The formula uses
fit-only synthetic pair proxies, including heuristic `.2` role cutoffs, and
`α=β=.5`; it does not reproduce historical N/Q estimators or validate them.
In particular, its nonzero energy includes Signal amplification, not necessarily
noise removal. Full per-seed numbers, frozen-decoder shifts and gates are in
the [aggregate JSON](../results/selective_neutralization/EXP-PAIR-SUBSPACE-SYNTH-001.json).
The first three latent coordinates have no measurement noise in the clean
linear generator; the small noise is confined to the other two coordinates and
is shared within a synthetic pair. Thus near-perfect original Signal/Carrier
recovery and clean pair directions are intentionally favourable assumptions,
not realistic estimates. All synthetic proxy roles are known; Unknown behavior
is inherited from the formula implementation but not exercised in this study.

| Scenario | Arm | L: S / E / C | T: S / E / C | AUC | Energy |
|---|---|---|---|---:|---:|
| Separate | Original | 1.000 / 1.000 / 1.000 | .829 / .906 / .917 | 1.000 | .000 |
| | Weights | 1.000 / 1.000 / 1.000 | .829 / .906 / .917 | 1.000 | .234 |
| | PCA | .422 / .870 / .568 | .290 / .806 / .538 | .957 | .338 |
| | Paired | −.525 / 1.000 / 1.000 | −.567 / .985 / .987 | 1.000 | .499 |
| | Random | 1.000 / .995 / .996 | .823 / .905 / .910 | .999 | .152 |
| | Oracle | −.525 / 1.000 / 1.000 | −.567 / .985 / .987 | 1.000 | .499 |
| Correlated | Original | 1.000 / 1.000 / 1.000 | .857 / .913 / .932 | 1.000 | .000 |
| | Weights | 1.000 / 1.000 / 1.000 | .857 / .913 / .932 | 1.000 | .236 |
| | PCA | −.299 / −.424 / .962 | −.360 / −.445 / .955 | .562 | .734 |
| | Paired | .660 / 1.000 / 1.000 | .542 / .942 / .973 | 1.000 | .424 |
| | Random | 1.000 / .996 / .997 | .850 / .903 / .923 | .998 | .149 |
| | Oracle | .660 / 1.000 / 1.000 | .542 / .942 / .973 | 1.000 | .424 |
| Overlap | Original | .464 / .106 / 1.000 | .370 / .128 / .963 | .790 | .000 |
| | Weights | .464 / .105 / 1.000 | .370 / .128 / .963 | .790 | .243 |
| | PCA | −.514 / .000 / .985 | −.553 / −.052 / .982 | .530 | .760 |
| | Paired | −.523 / −.005 / 1.000 | −.557 / −.060 / .997 | .496 | .763 |
| | Random | .464 / .106 / .999 | .365 / .132 / .968 | .789 | .156 |
| | Oracle | −.523 / −.005 / 1.000 | −.557 / −.060 / .997 | .496 | .763 |
| Nonlinear | Original | 1.000 / 1.000 / 1.000 | .717 / .847 / .838 | .999 | .000 |
| | Weights | 1.000 / 1.000 / 1.000 | .717 / .847 / .838 | .999 | .219 |
| | PCA | .743 / .935 / .843 | .614 / .851 / .796 | .986 | .114 |
| | Paired | .724 / 1.000 / 1.000 | .816 / .904 / .862 | .999 | .296 |
| | Random | .781 / .829 / .524 | .679 / .851 / .749 | .939 | .239 |
| | Oracle | −1.881 / 1.000 / 1.000 | −.563 / .804 / .873 | 1.000 | .219 |
| Imperfect pairs | Original | 1.000 / 1.000 / 1.000 | .829 / .906 / .917 | 1.000 | .000 |
| | Weights | 1.000 / 1.000 / 1.000 | .829 / .906 / .917 | 1.000 | .233 |
| | PCA | .422 / .870 / .568 | .290 / .806 / .538 | .957 | .338 |
| | Paired | .349 / .386 / .711 | .264 / .394 / .706 | .857 | .393 |
| | Random | 1.000 / .995 / .996 | .823 / .905 / .910 | .999 | .152 |
| | Oracle | −.525 / 1.000 / 1.000 | −.567 / .985 / .987 | 1.000 | .499 |
| Nonidentifiable | Original | .165 / .215 / .068 | .126 / .170 / .024 | .756 | .000 |
| | Weights | .165 / .215 / .068 | .126 / .170 / .024 | .757 | .249 |
| | PCA | −.517 / −.003 / −.003 | −.565 / −.075 / −.079 | .509 | .999 |
| | Paired | −.519 / −.004 / −.003 | −.563 / −.072 / −.056 | .498 | .999 |
| | Random | .166 / .215 / .070 | .129 / .171 / .027 | .756 | .160 |
| | Oracle | −.519 / −.004 / −.003 | −.563 / −.072 / −.056 | .498 | .999 |

The prespecified paired method passes all six gates for **separate** and
**correlated** only. The correlated condition retains substantial recoverable
style through its correlation with preserved narrative: Ridge style R² `.660`.
In **overlap**, the Signal and narrative-AUC gates fail. **Imperfect pairs**
fail Signal, Carrier and AUC gates. **Nonlinear** fails style-reduction and
random-control gates: ExtraTrees style R² rises `.717→.816`. In the
**nonidentifiable** case, Signal, Carrier and AUC fail even for the oracle
linear projection. A model-probe decrease is not an estimate of true mutual
information, and the frozen Original decoder's prediction shifts do not prove
semantic preservation. The random baseline removes the same rank but has
markedly different energy; superiority cannot be attributed to pairing at
matched distortion. Refitted linear and tree probes do not establish that no
other decoder can recover a factor. Correlated style is evaluated marginally,
not conditionally on narrative, and R² depends on the shifted held population.

The result supports further **synthetic** investigation of controlled pairs
only when style directions and protected information can be distinguished and
independently checked. It does not justify applying the projection to text.
Before real-data consideration, require rights-cleared valid pairs, independent
human review, held-author coverage, explicit uncertainty and abstention, and
adequately matched intervention controls. No learned threshold or original
formula parameter was changed.

To reproduce with existing dependencies, from the repository root in PowerShell:

```powershell
$env:PYTHONPATH = "src"
$env:OPENBLAS_NUM_THREADS = "1"
$env:OMP_NUM_THREADS = "1"
$env:MKL_NUM_THREADS = "1"
python -m experiments.selective_neutralization.paired_subspace_synthetic --out "$env:TEMP\paired_subspace_fresh.json"
```

Choose a fresh output name; the runner refuses overwriting. In the verified
environment a second run produced the same SHA-256 as the committed aggregate.
The [runner](../experiments/selective_neutralization/paired_subspace_synthetic.py)
and [focused tests](../tests/test_paired_subspace_synthetic.py) read no corpus.
Validation: 29 targeted paired-subspace, contextual-formula and
information-channel tests passed; Ruff passed for the new runner and tests.

## Exploratory contextual feature weighting

For the separately proposed formal research problem, including conditional
author dependence and semantic preservation constraints, see the
[theoretical foundations](theoretical_foundations_he.md). That proposal is not
implemented here and does not change this experiment's formulas or protocol.

This is a representation-level prototype, not a text rewrite or a validated
noise detector. It extends the existing Feature Noise V3 statistics rather than
replacing the frozen selective-edit pilot. For feature `j` and document `i`,
let `A`, `R`, `U`, and `E` be the V3 fit-only rank scores in `[0,1]` for
conditional author dependence, paired-rewrite sensitivity, cross-author
coefficient instability, and error-directed contribution. Rewrites are not
assumed to preserve meaning; unreliable rewrites can make `R` misleading.
These are associations, not causal evidence that a feature is noise.

For binary feature presence `B_j` and each nonconstant template field-presence
mask `M_k` in the fit rows, define
`S_j = mean_k(I(B_j; M_k) / H(M_k))` in `[0,1]`; if no field varies, `S` is
unavailable and the computation fails. Estimate it only on fit authors. It
measures structural association, not extractor bias; small and imbalanced
samples can distort mutual information.

V3's document-frequency reliability is `d_j = df_j / (df_j + 3)`. Given
nonnegative weights `w` with positive sum, and a document-specific narrative
importance `P_ij` in `[0,1]`, the proposed score and representation factor are:

```
N_ij = d_j * (w_A*A_j + w_R*R_j + w_U*U_j + w_E*E_j + w_S*S_j)
              / sum(w) * (1 - P_ij)
X'_ij = X_ij * (1 - lambda*N_ij),  0 <= lambda <= 1
```

Both `N` and the multiplicative factor lie in `[0,1]`. An unknown `P` is
treated as fully protected. `P=1` protects a feature even if it identifies an
author or structure. For the standard word/bigram vectorizer, the prototype
can build binary `P` from explicitly reviewed spans: any feature sharing a
token with a protected span is protected, including n-grams crossing its
boundary. Missing or unknown facet assessments protect the whole document.
This conservative lexical mapping can overprotect and cannot verify evidence
completeness, irony or meaning; it is not permission to edit unprotected text.
Text edits still require anchored evidence and the independent multifacet
review in the frozen protocol. No classification prediction is a preservation
judgment. The optional `candidate_noise_gate` only proposes edits whose
in-vocabulary candidate score exceeds an explicitly supplied threshold; an
out-of-vocabulary candidate is not selected. In particular, punctuation-only
candidates are not scored by the standard word vectorizer. The original
overlap and cumulative-review gates still apply. The score and threshold are
not calibrated for a real-text pilot.

No weights, strength or editing threshold are claimed calibrated for real
Train data. The implementation requires explicit weights and strength. Any
future choice must be selected inside author-disjoint Train folds, with all
component estimates fitted within each fit partition, and evaluated on
separately held authors. The real pilot remains blocked.

### Exact component definitions and limitations

The following describes the implementation, not a proof that these statistics
identify noise. For one fit partition of `n` documents and `p` word/bigram
features, let `X` be original TF-IDF and `B_ij = 1[X_ij > 0]`. Transform each
paired rewrite with the **original fit vocabulary and IDF**, producing
`B^r`. `rank(v)_j` means the average rank of `v_j` among all `p` features,
divided by `p`: its range is `[1/p, 1]`, not `[0, 1]`. Ties receive the
average rank. In particular, if all raw values are zero the ranks are
`(p+1)/(2p)`, not zero. Ranks are relative to the fit vocabulary.

* **A, author association:** `rank(sum_y (n_y/n) I(B_j; author | Y=y))`.
  The plug-in empirical mutual information within a label is zero when that
  label has only one author. A high score can reflect narrative content,
  topic, author, cohort composition or extraction bias; it is not proof of
  author-specific noise.
* **R, rewrite sensitivity:** `rank((1/n) sum_i |B_ij - B^r_ij|)`.
  The unranked quantity is in `[0,1]`. A changed feature may be important:
  the Few-Shot rewrite is not a trusted semantic ground truth.
* **U, instability:** fit one classifier per held-out fit author. For each
  successful fit let `v_aj` be the coefficient sign `-1, 0, or 1`,
  `m_j = sign(sum_a v_aj)` and
  `U_j = rank(1 - mean_a 1[v_aj=m_j])`. A one-class fit supplies predictions
  using its training prior but does not vote. With no valid votes V3 uses a
  zero vote. Zero-coefficient ties and few authors make this statistic
  unstable; a sign change is not necessarily a change in meaning.
* **E, error-directed contribution:** for the prediction on row `i` from
  its held-author classifier, let `t_i=1` if predicted probability is at
  least 0.5 and `-1` otherwise, and let `b_ij` be that classifier's
  coefficient, or zero if it could not be fitted. With `W` the incorrectly
  classified rows, `E_j = rank(sum_{i in W} max(0, X_ij b_ij t_i) /
  max(|W|, 1))`. If there are no errors, all raw values are zero but the
  tied ranks remain positive. This measures a contribution toward a wrong
  prediction, not causation or a feature's semantic value.
* **S, structural association:** `mean_{k:H(M_k)>0}
  I(B_j; M_k)/H(M_k)`, using empirical mutual information and entropy on
  fit rows; it is clipped to `[0,1]`. Constant fields are excluded and no
  varying field is an error, not a zero-signal fallback. Duplicate and
  correlated fields change the average; rare fields and small folds can
  produce biased, high-variance estimates. This is not a measure of
  extraction bias by itself.
* **d, frequency shrinkage:** `df_j = sum_i B_ij` and
  `d_j = df_j/(df_j+3)`. With this vectorizer `df_j >= 2`, so
  `2/5 <= d_j < 1` for the fit features. `3` is the inherited V3
  hyperparameter, not a learned reliability estimate or a confidence
  probability. Rare features are shrunk more, not excluded.
* **P, document-specific protection:** `P_ij` is binary in the supplied
  span mapper: one if the feature shares a token with any reviewed protected
  span, zero otherwise. A missing/unknown facet or a fact assessment other
  than present makes the entire row protected. The scoring API also accepts
  continuous `[0,1]` values; unknown `NaN` becomes one. An incorrect
  explicit “absent” is **not** detected by this rule.

The same underlying signal may appear in several components: author-linked
phrases can also correlate with mask fields, change during rewriting, flip
coefficients across authors, and contribute to errors. The evidence mapping
can protect exactly those same phrases. Thus component coefficients and
individual ablations are not independently identifiable causal effects.
Report fit-only rank correlations and selection frequencies, and interpret
ablation changes under repeated author folds with their dependence and small
sample limitations; do not infer necessity from a single score. Component
scales differ: `A/R/U/E` are ranks while `S` is a normalized MI, so equal
coefficients do not imply equal empirical influence.

There is a nested-estimation caveat: V1, V2 and V3 build vocabulary and IDF
on the entire current fit partition before their internal leave-one-author-out
statistics. Thus each internal held author influences that vocabulary and
IDF, although no outer or inner evaluation holdout enters the corresponding
fit partition. The prepared runner preserves this historical behavior for
comparability, including in the inherited contextual components; it must
not be described as fully cross-fitted component estimation. A strictly
cross-fitted version would need a separate vocabulary per internal fit and
an explicit mapping to the outer-fit vocabulary. Historical scores should
not be silently recomputed under a changed implementation.

### Prepared real-Train comparison: EXP-CTX-TRAIN-001

This comparison is **not run** and is separate from the frozen 20-source text
editing pilot. It needs a verified 96-source Train-only join and manifest plus
blind source-anchored evidence for the same sources. The runner accepts the
historical fingerprint or the separately verified recovered conversion; it
checks the selected fingerprint and provenance before loading. A
self-declared Train manifest alone is insufficient. It never uses the mixed
loader. Do not replace these checks with a new self-declared checksum.

Use the same eligible leave-pair-of-authors-out outer folds for all arms,
requiring both labels in fit and held sets and complete held-source coverage.
Within each outer fit, use the same author-disjoint inner folds, refitting
vocabulary, IDF, component statistics and mask association on each inner fit.
Compare Original and the historical Few-Shot pipeline (fit on Original,
predict rewrites), V1 coefficient shrinkage, V2 and V3 feature weighting,
contextual weighting, one-component-removed contextual ablations and a
matched random representation control. V1 post-fit coefficient shrinkage
differs mechanically from V2/V3 pre-fit feature scaling; these are their
actual implementations, not interchangeable operations.

Select each family's strength from `{0, 0.5, 1}` by pooled inner Macro-F1,
then lower Brier score, then smaller strength. These are a **predeclared coarse
grid**, not fitted thresholds or claims about optimal values. For the full
contextual method, jointly select either equal nonnegative weights or one of
five single-component vertices; normalize by the weight sum. These six
candidates are a limited simplex search, not continuous coefficient learning;
with `lambda=0` the weights are unidentifiable. Each ablation uses equal
weights over the remaining components and selects its own strength. Hence
the ablation is exploratory, not a unique decomposition of the full
selection. Ties in all selection criteria follow the fixed grid order. The
random arm uses the full method's selected weights and strength, and shuffles
its attenuation among **present, unprotected features within each document**.
It matches the sum of attenuation factors per document, not affected
features, TF-IDF-weighted magnitude or meaning. It is not a text-edit control.
For unknown evidence a document is fully protected in both arms.
Only normalized weights are identifiable: multiplying every `w` by the same
positive constant leaves `N` unchanged, while `lambda` separately controls
the intervention magnitude. A future continuous fit could constrain
`w >= 0, sum(w)=1`, regularize toward a simple baseline, and tune both the
regularization and `lambda` strictly within inner author folds. It would need
a separately frozen protocol and outer evaluation; this coarse grid does not
implement or establish such a fit.

The runner reports classification on probabilities averaged per source over
overlapping outer folds, separately from the unweighted mean within-fold AUC.
It also reports selected strengths, contextual weight choices, attenuation per
present feature and the fraction of held source-fold occurrences attenuated
or fully protected. A zero-change result is abstention, not successful
neutralization. Output contains no individual predictions, source IDs or
texts. A separate content-only logistic probe predicts each template field
mask from Original, selected contextual and matched-random representations,
fitting on the same outer fit authors; a constant training field uses its fit
prevalence. Report the macro AUC over fields varying in the pooled targets,
after averaging each source's held-fold probabilities. Mask recovery is
association, not proof of extractor bias. A separate two-fold, author-stratified
closed-set probe fits a balanced logistic author classifier on each fit
partition and measures accuracy and Macro-F1 for Original, contextual and
matched random. Its contextual weights and strength are chosen in
author-disjoint inner folds of that fit partition, without held probe document
labels; author identity is used to stratify the probe split. The held texts
share authors with the fit; this measures
author recoverability, **not** unseen-author generalization. If an author
has fewer than two sources or valid inner folds are unavailable, the probe
reports unavailable, not zero. The runner does **not** yet measure style
variance, component correlations or semantic preservation; they remain
necessary before judging the research question.
Selection for classification does not establish preservation or prove that
lower author predictability improves unseen-author generalization.

Local evidence is a UTF-8 JSON object with `train_sha256` equal to the frozen
join hash, `review_type` equal to `ai` or `human`,
`blind_to_classifier_predictions: true`, and a `sources` list. Each source
has a unique `pair_id` and a `facets` object with every facet named in the
[blind preservation protocol](narrative_preservation_protocol_he.md). Each
facet has `status` (`present`, `absent`, or `unknown`) and, for `present`,
nonempty `spans`, each with zero-based Unicode `start`, exclusive `end` and
the exact `text`. An `absent` assessment must have no spans. Unknown or
incomplete fact evidence protects the full source; incorrect spans cause an
error. The IDs must exactly match the join. Keep this file private: it contains
IDs and quotations. The program validates structure and offsets, not whether
review was truly blind, independent, correct or human. AI review remains AI.

From a repository checkout, with approved local files and an existing private
output directory **outside** Git:

```powershell
$env:PYTHONPATH = "src"
python -m experiments.algorithm_selection.run_contextual --train C:\private\train.csv --manifest C:\private\train.manifest.json --evidence C:\private\evidence.json --out C:\private\contextual_aggregate.json
python -m pytest -q tests\test_contextual_train.py tests\test_contextual_noise.py
```

For the recovered Train-only JSONL and its recovery manifest, the checked
conversion below writes only beneath the ignored `local` directory. It preserves
IDs, authors, labels and text fields, but does not claim byte identity with the
historical CSV. Evidence must be bound to the converted CSV fingerprint.

```powershell
python -m experiments.algorithm_selection.prepare_recovered_train --train local\recovered\20261208\frozen_inputs\separated\train.jsonl --recovery-manifest local\recovered\20261208\frozen_inputs\separated\recovery_manifest.json --out local\recovered\20261208\converted\train_only.csv --manifest local\recovered\20261208\converted\train_only.manifest.json
```

The output files must not already exist. An incomplete blind annotation
packet is not a complete evidence set; the contextual and signal runs remain
blocked until the required source-anchored annotations are completed and checked.

### Blind role agreement: EXP-BLIND-ROLES-020

Two AI reviewers independently labeled the same 20 Train originals, blind to
source labels and predictions. Independence and reviewer identity are
declared, not independently verified. The second reviewer used the
author-balanced sampling function with **blind IDs**, whereas the frozen
`EXP-SEL-TRAIN-020` protocol ranks **source IDs**. Only 5 of those 20 overlap
the canonical-ID sample. Therefore this is a separate exploratory annotation
cohort, not the preregistered pilot or a basis for its expansion gate.

| Role | Known-status agreement | Positive-span micro Jaccard | Limitation |
| --- | ---: | ---: | --- |
| Signal | 20/20 present/present | 0.506 | One reviewer marked substantially broader spans. |
| Carrier | 20/20 present/present | 0.447 | Span boundaries and covered context differ. |
| Noise | unavailable: 0 known pairs | unavailable | One reviewer marked unknown on all 20; the other marked absent. |

Signal and Carrier status agreement is uninformative about absence because
both reviewers marked each present. Character-level Jaccard uses the
intersection divided by the union of positive spans on present/present
sources after excluding either reviewer's explicitly unknown spans; unmarked
text is not treated as negative. For Signal, the intersection contains 0.508
of reviewer 1's positive characters and 0.995 of reviewer 2's. This asymmetry
illustrates different span granularity, not a reference-based precision or
recall. The [aggregate](../results/selective_neutralization/EXP-BLIND-ROLES-020.json)
contains denominators and status-pair counts. Neither agreement nor AI
review proves correctness or human-verified preservation.

Each source has explicit uncertain spans; they and the private annotations
remain local. At the time of this pilot, the 96-source evidence was not
complete. The subsequent full Signal/Carrier classification experiment is
reported below; the separate `EXP-CTX-TRAIN-001` remains unrun.
Author-disjoint classification on this 20-source cohort must not be reported
as a 96-source result or represented as passing the unrelated text-edit gate.

The comparison command and its required metadata are listed for the canonical
source-ID cohort below. Review metadata declares independence and blinding;
the program can verify hashes and spans, but cannot prove those declarations.

### Role sample correction and Jaccard discrepancy

The historical `EXP-ROLE-PILOT-CANONICAL-001` sampled on blind IDs, not the
frozen source IDs. Those 20 texts overlap the correct frozen cohort in only
5 cases. Its `.118` Signal and `.154` Carrier results therefore do not describe
the canonical sample. The old aggregate is preserved as
`EXP-BLIND-ROLES-ALT-001` and explicitly labeled as the alternate cohort.

The `.118/.154` and `.506/.447` reports use the **same** micro character-level
Jaccard calculation: total intersecting source characters divided by total
union characters across sources where both reviewers marked a role present,
after excluding explicitly unknown spans. The difference comes from two
different Model 2 annotation files on the same incorrectly sampled cohort,
with very different Signal span lengths. It is not a micro-versus-macro or
token-versus-character formula change. The later artifact is recorded in
[`EXP-BLIND-ROLES-020`](../results/selective_neutralization/EXP-BLIND-ROLES-020.json);
the earlier one is in
[`EXP-BLIND-ROLES-ALT-001`](../results/selective_neutralization/EXP-BLIND-ROLES-ALT-001.json).
Metadata does not establish that the two Model 2 files came from independent
annotators. Noise also changed from absent to unknown across the versions, so
neither status establishes feature-level style shortcuts.

The local file pairing was `role_annotations_ai_pilot.json` with
`model2_independent_review_comparable.json` for `.118/.154`, and the same
first file with `model2_peer_anchored.json` for `.506/.447`. The review JSONs
do not provide a verifiable exact model/runtime version, so that metadata
remains unknown.

The reanalysis also computed per-source macro character Jaccard: earlier
Signal/Carrier `.121/.175`, later `.518/.454`. These differ from the reported
micro scores, but both headline pairs were micro; aggregation does not explain
the discrepancy. The alternate aggregate records the unit, denominator and
both summaries.

The corrected source-ID-selected cohort's original Model 2 role review has
Signal and Carrier present for 20/20; Noise is present for 1/20 and unknown
for 19/20; all 20 have an Unknown span. A second text-only Model 2 AI review
covers the same 20 sources. Its first noise output marked removable text
Noise present for 5 and absent for 15 under a narrow rule limited to visible
encoding artifacts. **All five `present` spans were zero-length and failed
exact-anchor validation.** Model 2 then corrected that separate clarification
artifact: the five apparent marks were ordinary em-dash punctuation, and the
review now marks encoding-artifact Noise absent for all 20 under that narrow
scope. The prior role review's broader Noise field remains unchanged. These
scopes are not a like-for-like agreement estimate, and the corrected absence
does not imply that all stylistic or statistical shortcuts are absent. No
original annotation was changed. The aggregate is
[here](../results/selective_neutralization/EXP-ROLE-PILOT-CANONICAL-001.json).
Original annotations and the additional AI facet bundle stay local. The bundle
contains all 12 facet fields for the corrected 20-source sample, with anchored
spans where assigned and explicit `unknown` where interpretation was not
secure. It has been exposed to prior Model 2 role labels, so it is not
independent of those labels or a human reference. Model 2's
second review was blind to the Codex facet bundle; its local packet hash and
review hash are recorded in the manifest.

“Removable text Noise” and “statistical feature shortcut” are separate
targets. Sentence length, function-word frequency and other style statistics
can carry author information even if every text segment is meaningful.
Feature-level shortcut status in the canonical review is `unreviewed`; it is
not inferred from absent spans. `absent` means reviewed and not expressed,
`unknown` means reviewed but uncertain, and `unreviewed` means not assessed.
Unmarked spans are never negative evidence.

The local AI-only facet pilot assigned a status to every facet in the 20
canonical sources. The aggregate status counts are below; counts are source
counts, not agreement scores. Exact spans and rationales remain local.
The 12 fields are the current annotation schema required by the evidence
loader, not a claim that every field is present or independently useful in
each text. The full Train runner also requires a validated 96-source join;
this 20-source packet is valid for blinded annotation and pilot review, not a
full-run input. The pilot cannot establish that all 12 fields are necessary.

| Facet | Present | Absent | Unknown |
| --- | ---: | ---: | ---: |
| Facts | 20 | 0 | 0 |
| Stance | 20 | 0 | 0 |
| Entities | 20 | 0 | 0 |
| Attribution | 20 | 0 | 0 |
| Values | 20 | 0 | 0 |
| Responsibility | 20 | 0 | 0 |
| Causality | 13 | 0 | 7 |
| Numbers | 12 | 8 | 0 |
| Negation | 12 | 8 | 0 |
| Modality | 11 | 7 | 2 |
| Intensity | 19 | 0 | 1 |
| Irony | 9 | 6 | 5 |

The text-only Model 2 pass also marked a phrase-level rhetorical/style cue in
each of the 20 sources. Those spans can carry stance or irony and were not
treated as removable. Statistical feature candidates (sentence length,
function-word rates, punctuation and capitalization rates) remain
`unreviewed`: no feature values or association tests were computed. Thus this
AI review does not claim to have found a predictive author shortcut.

Across the two AI facet annotations, status agreement and exact-span character
Jaccard were as follows. Known-status agreement excludes unknown/unreviewed;
span Jaccard compares only sources marked present by both.

| Facet | Known status n | Status agreement | Micro character Jaccard | Macro source Jaccard |
| --- | ---: | ---: | ---: | ---: |
| Facts | 20 | 1.000 | .204 | .312 |
| Stance | 20 | 1.000 | .147 | .235 |
| Entities | 20 | 1.000 | .464 | .583 |
| Attribution | 20 | .900 | .245 | .461 |
| Values | 18 | .833 | .413 | .537 |
| Responsibility | 20 | 1.000 | .295 | .437 |
| Causality | 13 | .846 | .471 | .614 |
| Numbers | 20 | .900 | .869 | .941 |
| Negation | 20 | .850 | .454 | .578 |
| Modality | 17 | .706 | .565 | .633 |
| Intensity | 19 | 1.000 | .354 | .543 |
| Irony | 12 | 1.000 | .801 | .876 |

Agreement is AI-to-AI annotation consistency, not truth or human validation.
The Codex pass had prior Model 2 role labels in context, so annotator inputs
were not fully independent. The per-facet spans and denominators are in the
aggregate JSON; source-level reviews remain local.

All annotations are AI-only. Model 2's text-only review of the 20-source
packet is complete; exact model versions are unavailable. Its initial noise
clarification and corrected follow-up are retained locally with the anchor
audit. Statistical style shortcuts remain unreviewed, and the 76 other Train
sources have no 12-facet review.

### Conservative partial-evidence signal pilot: EXP-PARTIAL-SIGNAL-020

**Protocol fixed before classification results.** After verifying a cohort
mismatch, this representation-level diagnostic uses the canonical 20-source
Train sample and its one aligned blind Signal review. It is a new exploratory
protocol, not completion of the frozen selective-*editing* pilot. That pilot's
gate is unchanged; this diagnostic cannot pass it or authorize expansion.
No Test or Development inputs are read.

Noise scores are fit-derived statistical suspicions; neither a Noise span nor
absence of a Signal mark establishes noise. The mathematical formula does
not require 12 semantic facets. The existing runner's conservative
`protected_evidence` implementation does: if any facet is unknown or missing,
it protects the entire source. Its Signal branch also abstains on the entire
source in this case. This is a safety policy of that implementation, not a
mathematical necessity. For this pilot, keep `P=1` for every feature, so
`N=d*mean(c)*(1-P)=0`: noise-only and Contextual are exactly Original. We do
not infer that the statistical suspicion itself is zero.

Only positively marked Signal can be enhanced; everything else is unknown,
not negative. For each source and TF-IDF unigram/bigram, mark `Q=1` only if
**every occurrence** of that feature is wholly contained in a Signal span
and no part overlaps an explicit Unknown span. Otherwise `Q=unknown` and
its final weight is exactly 1. Check exact original offsets. Reject tokenizers
or transformations that cannot preserve those offsets. The source text is
never edited. This deliberately conservative feature mapping is not proof
that a marked Signal is correct or that all relevant evidence is found.

Use the existing bounded `W=1-alpha*N+beta*Q`, with `alpha=0` because `N=0`;
select `beta` from `{0, 0.5, 1}` in inner author-disjoint folds using pooled
Macro-F1, lower Brier, then lower beta. Fit vocabulary, IDF and classifier in
each inner fit; evaluate once per outer LPAO fold on the same authors and
sources for the available reviewer. Report source-averaged Macro-F1, balanced accuracy
and pooled AUC separately from mean within-fold AUC, paired fixed/broken counts,
selected strengths and the fraction of present features changed. Reviewer
sensitivity is not estimable for this cohort: the other review covers only
five of these sources. The single review is AI, not human reference.

Combined equals Signal here because no feature can be attenuated. The
Carrier floor `max(1,W)` has no effect because all weights are already at
least 1, but unknown Carrier may trigger abstention from enhancement in the
existing weighting function. A Carrier arm is not executed, so its causal
contribution and carrier preservation are unmeasurable. A random control limited to known eligible Signal features
permutes identical positive weights, hence is exactly Signal and is marked
degenerate rather than an independent comparison. No claim is made about
noise reduction, a new shortcut, preservation or improvement over random.
Post-weight L2 renormalization would also change unknown features, so it is
not included in this conservative protocol; the existing fixed-V3
normalization diagnostic is separate. Report held probability changes before
and after refitting and effective coefficient changes as descriptive checks,
not causal proof. A separate two-fold closed-set author probe uses beta 0.5,
independently of outer choices; it does not measure unseen-author
generalization and cannot isolate style from content. Missing or invalid
role anchors must stop the run.

The runner checks a pre-run fingerprint of the private AI review and its
binding to the canonical packet. The fingerprint is kept locally.

| Arm | Macro-F1 | Mean within-fold AUC | Pooled AUC | Balanced accuracy |
| --- | ---: | ---: | ---: | ---: |
| Original (also Contextual and Noise-only under full protection) | 0.373 | 0.427 | 0.394 | 0.419 |
| Signal (also Combined under full protection) | 0.375 | 0.389 | 0.374 | 0.384 |

These are exploratory results for 20 sources and 24 overlapping author-pair
folds, not 96-source or held-out Test results. Strengths 0, 0.5 and 1 were
selected in 10, 7 and 7 outer folds, respectively. Signal corrected one
pooled source classification and introduced two errors. Among held
source-fold occurrences, 57.5% received some enhancement; 47.9% of present
document-feature entries were enhanced. The small Macro-F1 increase does not
establish an improvement: both AUC estimands and balanced accuracy decreased.

At fixed beta 0.5, closed-set author accuracy was 0.15 for Original and 0.10
for Signal. With the selected strengths, the mean absolute held probability
change was 0.0119 without refitting and 0.0175 after refitting; the mean
relative effective-coefficient L2 difference was 0.326. These descriptive
checks do not establish stylistic invariance, narrative preservation, or
whether refitting compensated for the weights. No independent review of
false enhancement or carrier preservation was available.

To reproduce with approved local inputs and a fresh output path:

```powershell
$env:PYTHONPATH = ".;src"
$env:OPENBLAS_NUM_THREADS = "1"
$env:MKL_NUM_THREADS = "1"
$env:OMP_NUM_THREADS = "1"
$review = "local\recovered\20261208\frozen_inputs\train_blind_roles\model2_pilot_anchored.json"
$reviewHash = (Get-FileHash -Algorithm SHA256 $review).Hash.ToLowerInvariant()
python -m experiments.algorithm_selection.run_partial_signal_pilot --train local\recovered\20261208\converted\train_only.csv --manifest local\recovered\20261208\converted\train_only.manifest.json --blind-dir local\recovered\20261208\frozen_inputs\train_blind_roles --review-sha256 $reviewHash --out local\recovered\20261208\partial_signal_replay.json
```

Compare the review fingerprint with the one recorded privately at the
original run; recomputing it alone does not establish historical identity.
The original aggregate used Python 3.11.9, NumPy 2.2.5, SciPy 1.17.1 and
scikit-learn 1.9.0. Inputs, annotations and source-level predictions are not
published.

Recompute the aggregate comparison from the local blind packet and reviews
using a fresh output path:

```powershell
$env:PYTHONPATH = ".;src"
python -m experiments.algorithm_selection.compare_blind_roles --packet local\recovered\20261208\frozen_inputs\train_blind_roles\model1_pilot_blind.json --first local\recovered\20261208\frozen_inputs\train_blind_roles\model2_independent_review_comparable.json --second local\recovered\20261208\frozen_inputs\train_blind_roles\train_blind_role_review.csv --second-metadata local\recovered\20261208\frozen_inputs\train_blind_roles\annotation_pilot_manifest.json --out local\recovered\20261208\frozen_inputs\train_blind_roles\comparison_reproduction_001.json
```

### Recovered Train baselines: EXP-RECOVERED-BASELINES-001

The recovered 96 Train sources were evaluated in 24 eligible held-author-pair
folds. The same source splits are used for each arm. V1, V2 and V3 choose
strength from `{0, 0.5, 1}` in author-disjoint inner folds using Macro-F1,
then Brier score and then lower strength. Random V3 permutes V3 scores across
eligible features and uses the selected V3 strength. This matches the global
multiset of scores, not necessarily attenuation in each document; it is not
a matched control for the evidence-gated Contextual method.

| Arm | Macro-F1 | Mean within-fold AUC | Balanced accuracy | Mask macro AUC |
| --- | ---: | ---: | ---: | ---: |
| Original | 0.480 | 0.652 | 0.485 | 0.397 |
| Few-Shot | 0.583 | 0.649 | 0.585 | 0.386 |
| Fixed Template Soft | 0.541 | 0.711 | 0.543 | 0.729 |
| V1 | 0.483 | 0.649 | 0.486 | 0.397 |
| V2 | 0.468 | 0.652 | 0.474 | 0.385 |
| V3 | 0.464 | 0.641 | 0.473 | 0.391 |
| Random V3 | 0.455 | 0.644 | 0.463 | 0.407 |

Classification Macro-F1 and balanced accuracy use one averaged probability
per source; AUC is the unweighted mean of within-fold AUCs, not pooled AUC.
Mask macro AUC averages the pooled source-level AUCs for 12 template fields.
No historical V1–V3 arm shows a consistent improvement over Original on
these three classification metrics. Few-Shot improves Macro-F1 but not
within-fold AUC; Soft's larger mask recovery suggests stronger access to the
template's structural information, not verified narrative preservation.

At fixed strength 0.5, closed-set author-identification accuracy was 0.427
for Original, 0.469 for V2, 0.448 for V3 and 0.458 for Random V3. V1 changes
classifier coefficients rather than its input representation, so its author
and mask probes equal Original. This two-fold closed-set diagnostic and
author-centroid dispersion are not direct measures of style alone or
generalization to unseen authors. V1–V3 share the fit-set vocabulary and IDF
inside their component-level leave-one-author-out calculations, so those
internal statistics are not fully cross-fitted.

These are exploratory comparisons with provisional historical labels and no
independent narrative review. They do not answer whether Contextual weighting,
Signal enhancement or Carrier constraints work. The
[aggregate](../results/selective_neutralization/EXP-RECOVERED-BASELINES-001.json)
also records source-aggregated corrected and new errors, author probe results
and strength-selection counts; it contains no per-source outputs.

Reproduce with approved local inputs and a new private output:

```powershell
$env:PYTHONPATH = "src"
$env:OPENBLAS_NUM_THREADS = "1"
$env:OMP_NUM_THREADS = "1"
python -m experiments.algorithm_selection.run_recovered_baselines --train local\recovered\20261208\converted\train_only.csv --manifest local\recovered\20261208\converted\train_only.manifest.json --out local\recovered\20261208\converted\baseline_aggregate.json
```

Train conversion SHA-256:
`08f7b973f2f5daf820a62d3c7021e85d20726713c8791c0182e7924d546ee712`.
Python 3.11.9, NumPy 2.2.5, SciPy 1.17.1 and scikit-learn 1.9.0 were used.

### Recovered Train noise diagnostics: EXP-RECOVERED-NOISE-DIAGNOSTICS-001

On the recovered 96 Train sources, 24 eligible held-author-pair folds were
evaluated with seed 7. These are **fixed-strength V3 diagnostics**, not a
test of evidence-gated Contextual, Signal or Carrier. V3 strength was fixed at
0.5, not selected on outer folds. Model inputs were not rewritten.

| Representation | Macro-F1 | Mean within-fold AUC | Balanced accuracy |
| --- | ---: | ---: | ---: |
| Original | 0.480 | 0.652 | 0.485 |
| V3 | 0.489 | 0.655 | 0.495 |
| V3, L2-renormalized | 0.477 | 0.654 | 0.484 |
| Random V3 | 0.492 | 0.652 | 0.496 |

Macro-F1 and balanced accuracy use one average probability per source;
AUC is the unweighted mean of within-fold AUCs, not pooled AUC. The random
control permutes V3 scores across eligible features, matching the global
multiset of attenuation scores, not necessarily each document's attenuation.
These small descriptive differences do not establish improvement.

Mean fit-fold Spearman correlations between feature components were:

| Pair | Correlation | Pair | Correlation |
| --- | ---: | --- | ---: |
| author–rewrite sensitivity | 0.094 | author–instability | 0.343 |
| author–error | 0.431 | author–structure | 0.163 |
| rewrite sensitivity–instability | -0.112 | rewrite sensitivity–error | 0.310 |
| rewrite sensitivity–structure | 0.252 | instability–error | 0.282 |
| instability–structure | -0.141 | error–structure | 0.232 |

All ten correlations were defined in all 24 fit folds. Correlation indicates
overlap, not causal duplication or proof that a component is unnecessary.
The mean relative L2 change in effective coefficients after refitting was
0.163; mean absolute held-probability shifts were 0.0041 without refitting and
0.0064 after refitting. These measurements do not prove that the classifier
did or did not compensate for weighting. V3's internal leave-one-author-out
statistics share the fit-set vocabulary and IDF; they are not fully
cross-fitted. V3's statistical protection is not narrative evidence.

Reproduce with approved local inputs and a new private output:

```powershell
$env:PYTHONPATH = "src"
$env:OPENBLAS_NUM_THREADS = "1"
$env:OMP_NUM_THREADS = "1"
python -m experiments.algorithm_selection.run_recovered_diagnostics --train local\recovered\20261208\converted\train_only.csv --manifest local\recovered\20261208\converted\train_only.manifest.json --out local\recovered\20261208\converted\noise_diagnostics_aggregate.json
```

Train conversion SHA-256:
`08f7b973f2f5daf820a62d3c7021e85d20726713c8791c0182e7924d546ee712`.
Python 3.11.9, NumPy 2.2.5, SciPy 1.17.1 and scikit-learn 1.9.0 were used.
The result is exploratory; labels remain historical and provisional. It
establishes neither human-verified narrative preservation nor signal quality.
The [aggregate](../results/selective_neutralization/EXP-RECOVERED-NOISE-DIAGNOSTICS-001.json)
contains unrounded metrics and no per-source outputs.

The output must not already exist. Preserve the code revision, software
versions, input provenance, configuration and audit conditions alongside the
local result. Review aggregate disclosure and rights before publication.

### Adaptive choice for an unseen author: EXP-RECOVERED-ADAPTIVE-AUTHOR-001

This nested Train-only pilot asks whether inference-time classifier outputs
can predict when fixed V3 neutralization improves a source's prediction. Its
Ridge gate sees only Original/V3 probabilities, confidence margins and their
signed/absolute disagreement. It does not receive author identity, source
label, field mask or role annotation. Inner author-held-out probabilities
train the gate; 24 outer held-author-pair folds evaluate it. V3 strength is
fixed at 0.5, so this is a policy pilot, not a strength search.

| Arm | Macro-F1 | Source-pooled AUC | Mean within-fold AUC | Brier | Log loss |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original | 0.480 | 0.499 | 0.652 | 0.2533 | 0.6999 |
| Fixed V3 (0.5) | 0.489 | 0.499 | 0.655 | 0.2529 | 0.6990 |
| Inner global choice | 0.480 | 0.495 | 0.652 | 0.2533 | 0.6999 |
| Adaptive Ridge gate | 0.492 | 0.495 | 0.657 | 0.2539 | 0.7010 |
| Random rate-matched gate | 0.480 | 0.493 | 0.651 | 0.2534 | 0.7001 |

The gate's unweighted mean fold selection rate was 51% (48.2% over 510
overlapping held-fold records), but its predicted Brier gain had negative rank
correlation with realized gain across those records (Spearman ρ = −0.295).
It had
slightly higher Macro-F1 and mean-fold AUC than Original, while source-pooled
AUC, Brier, log loss and calibration were worse; it did not consistently beat
fixed V3. Across the nine held-author groups, accuracy improved in one and
tied in eight; mean author-group Brier worsened by 0.0008. These dependent
folds and the small author count do not support a reliable rule for deciding
when neutralization helps. The [aggregate](../results/algorithm_selection/EXP-RECOVERED-ADAPTIVE-AUTHOR-001.json)
contains no row-level predictions; those remain local.

Reproduce using a fresh local run ID, after verifying the frozen Train-only
manifest. The command does not use Development or Test:

```powershell
$env:PYTHONPATH = ".;src"
python -m experiments.algorithm_selection.run_adaptive_policy --run-id replay_001
```

### Measuring protection reliability

Before interpreting a real run, obtain independent blind source-span
annotations for all 12 facets and an independent adjudicated reference where
available. Report per-facet span precision, recall and F1 under a predeclared
character-overlap or exact-match rule, document/facet coverage, missing and
unknown rates, and inter-rater agreement. Crucially report **false-unprotected
risk**: the proportion of reference-important present feature occurrences
assigned `P=0`, with denominators and author-group uncertainty; also report
the proportion of documents completely protected. Independently review
claims, stance, attribution, responsibility, values, negation, modality,
intensity, causality, numbers, entities and irony against the original,
without classification predictions. A textual edit needs the separate
multifacet before/after review; feature attenuation has no rewritten text and
requires evidence-retention and downstream audits, not a claim that the
classification's meaning was preserved. If references or reviewers are
unavailable, report these quantities as unavailable; proxy lexical overlap or
model agreement does not replace human validation.

### Nested representation policy for unseen authors: EXP-REPRESENTATION-POLICY-LPAO-001

This follow-up compares Original, Few-Shot and Fixed Template Soft using
identical 96 Train sources and the same 24 overlapping held-author-pair folds.
For every outer fold, all gate-training probabilities were generated by
inner author-disjoint OOF fits. The gate receives only per-arm probabilities,
confidence margins and pairwise disagreements. Three Ridge regressors
(`alpha=10`, fixed before running) predict each arm's squared error; the gate
selects the arm with the lowest predicted error. A fixed equal-probability
blend and a random policy with the same per-fold arm counts are controls.
Original-only abstention is reported at fixed margins `.025`, `.05`, `.075`
and `.10`; no threshold was selected on Development.

| Arm | Macro-F1 | Balanced accuracy | Pooled source AUC | Mean fold AUC | Brier | Log loss | ECE |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Original | .480 | .485 | .499 | .652 | .2533 | .6999 | .0309 |
| Few-Shot | .583 | .585 | .547 | .649 | .2500 | .6933 | .0269 |
| Fixed Template Soft | .541 | .543 | .593 | .711 | .2448 | .6827 | .0155 |
| Fixed equal blend | .583 | .583 | .551 | .722 | .2486 | .6904 | .0187 |
| Adaptive inner-OOF gate | .509 | .509 | .496 | .609 | .2537 | .7008 | .0260 |
| Random rate-matched | .562 | .564 | .518 | .638 | .2510 | .6951 | .0210 |

The adaptive gate did not improve consistently: it fell below Few-Shot and
Soft in Macro-F1, below both in mean-fold AUC, and below the random matched
control in classification metrics. The equal blend has a higher mean-fold AUC
than Soft but lower pooled source AUC; these are distinct estimands, and the
disagreement plus nine-author sample does not establish a winner. The gate's
predicted-versus-realized improvement rank correlation is `-0.112`.
Calibration is separate: the equal blend improves Brier/log loss/ECE relative
to Original, but Soft has the best values. The gate's ECE is lower than
Original's, while its Brier and log loss are slightly worse; calibration
measures therefore disagree. This does not rescue the gate's classification
result.

Abstention did not produce a reliable improvement. At margin `.025`, coverage
was 53.1% and selective Macro-F1 .457; at `.05`, coverage was 20.8% and Macro-F1
.583 on only 20 sources. Margins `.075` and `.10` retained 6 and 4 sources.
Those tiny, outcome-dependent subsets are descriptive and unstable, not a
usable coverage-risk guarantee. The experiment has only nine authors, one
mixed-label author, and overlapping outer folds. No adaptive rule is
recommended; retain fixed baselines for further independent evaluation.

The run used no Development or Test data. Aggregate results and exact
configuration/code hashes are in the
[result](../results/algorithm_selection/EXP-REPRESENTATION-POLICY-LPAO-001.json)
and [manifest](../results/algorithm_selection/EXP-REPRESENTATION-POLICY-LPAO-001.manifest.json).
Per-source probabilities stay under ignored `local/`.

```powershell
$env:PYTHONPATH = ".;src"
python -m experiments.algorithm_selection.run_representation_policy --run-id fresh_run_id
```

### Signal enhancement and carrier constraints: EXP-SIGNAL-TRAIN-001

This Train-only experiment has been **run**. It is an extension of
`EXP-CTX-TRAIN-001`, not a validated signal-processing model. The signal,
noise and carrier terms below are overlapping research concepts, not
orthogonal physical waveforms. The exact Train join, blind original-evidence
annotations and separate blind role annotations are required. No historical
Test result, Dev result or classifier prediction is used to label signal.

The [aggregate result](../results/selective_neutralization/EXP-SIGNAL-TRAIN-001.json)
and [manifest](../results/selective_neutralization/EXP-SIGNAL-TRAIN-001.manifest.json)
record the completed comparison. The separate `EXP-CTX-TRAIN-001` remains
unrun; the Noise-only arm here evaluates the same contextual attenuation
formula under this experiment's nested grid and controls. The role-agreement
study above is not a classification experiment.

**Input verification.** The recovered Train join contains 96 verified sources.
Source IDs were independently selected using the frozen source-ID sampling
function; all 20 canonical packet texts and all 96 blind-packet texts were
matched exactly to the verified join. Review-to-packet and first facet-bundle
checksums matched. These checks do not prove reviewer independence or semantic
correctness.

AI-only source-aligned 12-facet and Signal/Carrier packets have now been
assembled locally for all 96 Train sources: the canonical 20 are reused and
the other 76 received a new text-only review. Original bundles remain
unchanged. A separate AI adjudication examined all 53 Signal/facet alignment
cases. It found 36 sources where material Signal claims or positions were
missing from the 12-facet evidence and added source-anchored evidence to a new
adjudicated bundle. The other 17 were boundary or multi-facet cases whose
in-vocabulary Signal features were already protected. Merging protected
character intervals alone fully covers only two additional Signal spans; it
does not resolve the substantive omissions.

The active runner now validates the property the weighting method needs:
every Signal feature must also be protected. A preflight across all 24
author-pair folds and 2,304 fit/held source views found no feature-level
protection failures. This is data and representation validation, not a
classification result or semantic gold standard. At least one facet is
unknown in 30 sources, which therefore remain fully protected and contribute
no known Signal or Carrier feature weights. Statistical/style feature-level
shortcut candidates remain unreviewed. The canonical 20 role reviewer and
76-source reviewer differ; exact model versions are unavailable, and Codex's
canonical facet pass had prior role tags in its context. All reviews and the
adjudication are AI-only, not human validation. This paragraph describes the
input state before the 96-source efficacy run.

An earlier, pre-adjudication read-only preflight used the 24 eligible author-pair folds,
fitting each vocabulary on its fit authors and inspecting only the held
feature representations; it did not fit or evaluate a classifier. Thirty
sources (31.25%) have at least one unknown facet and are fully protected by
the existing gate. Across the 24 held folds, 66 of 96 sources (68.75%) have
at least one present feature outside that protection in at least one fold;
this is an opportunity for attenuation, not evidence that an intervention
occurred. Of 14,439 held source-feature occurrences, 2,825 (19.57%) are
unprotected. A separate diagnostic found 780 occurrences across 34 unique
sources where a feature marked Signal is not protected; the experiment's
feature-level safety check rejects these too. Counts over held folds repeat
sources, and this feature mapping is not evidence that unprotected text is
noise or that marked Signal is correct.

After adjudication, an independent repeat using the corrected bundles and
fit-only vocabularies checked all 2,304 fit/held source views without a
Signal/protection mismatch. Across held folds, 2,045 of 14,439 present
source-feature occurrences were unprotected; 58 unique sources had at least
one such occurrence and 66 had at least one present Signal feature in a held
fold. These are opportunities for weighting, not observed intervention or
semantic validation; source-feature occurrences repeat across folds.

The full Train-only run used the corrected local package. It uses
the adjudicated local role and facet bundles, preserves the original review
files, and is bound to the verified Train CSV SHA-256
`08f7b973f2f5daf820a62d3c7021e85d20726713c8791c0182e7924d546ee712`.
`run_signal` preflight loaded all 96 source IDs and both annotation bundles,
then checked Signal-feature inclusion in protected features for 2,304
fit/held source views across the 24 LPAO folds: zero failures. This check
establishes schema and feature-mask compatibility only. Thirty sources remain
fully protected because at least one facet is unknown; do not interpret their
passing loader status as confident semantic annotation. The bundles and data
remain local and are not part of Git.

From the repository root, Model 2 can run the complete Train-only nested
classification using a fresh aggregate path outside the repository:

```powershell
$env:PYTHONPATH = "src"
$out = Join-Path $env:TEMP "signal_train96_aggregate.json"
if (Test-Path $out) { throw "Choose a fresh output path: $out" }
python -m experiments.algorithm_selection.run_signal `
  --train local\recovered\20261208\converted\train_only.csv `
  --manifest local\recovered\20261208\converted\train_only.manifest.json `
  --evidence local\recovered\20261208\frozen_inputs\train_blind_roles\model1_ai_train96_evidence_adjudicated_for_runner.json `
  --roles local\recovered\20261208\frozen_inputs\train_blind_roles\model1_ai_train96_roles_adjudicated_for_runner.json `
  --out $out
```

The bundle uses the runner's versioned source/facet/role schema, keyed by the
frozen `pair_id`; span offsets are validated against each exact source text.
Source/facet/role checksums and the Train fingerprint are recorded in the
local package. No Dev or Test input is read by this command.

#### Results on all 96 sources

Code revision `26435583931a489955a4c667edf50ce8dd786c47`, seed 7; Python
3.11.9, NumPy 2.2.5, SciPy 1.17.1 and scikit-learn 1.9.0. All rows use the
same 24 outer folds. Pooled scores average each source's held-out probabilities;
mean AUC averages within-fold AUCs. Author-ID accuracy is a separate two-fold
closed-set probe; mask AUC is mean field-recovery AUC on held authors.

| Arm | Macro-F1 | Mean-fold AUC | Pooled AUC | Balanced accuracy | Brier | Author-ID accuracy | Mask AUC |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Original | .480 | .652 | .499 | .485 | .253 | .427 | .397 |
| Noise | .477 | .633 | .489 | .484 | .254 | .448 | .395 |
| Random Noise | .489 | .640 | .494 | .495 | .253 | .448 | .394 |
| Signal | .483 | .642 | .490 | .486 | .254 | .438 | .398 |
| Random Signal | .534 | .644 | .483 | .537 | .254 | .427 | .401 |
| Combined | .501 | .623 | .487 | .506 | .255 | .427 | .394 |
| Random Combined | .510 | .635 | .485 | .516 | .254 | .438 | .400 |
| Carrier | .513 | .624 | .491 | .517 | .255 | .438 | .397 |
| Random Carrier | .522 | .642 | .502 | .527 | .253 | .448 | .405 |
| Few-Shot | .583 | .649 | .547 | .585 | .250 | — | — |
| Fixed Template Soft | .541 | .711 | .593 | .543 | .245 | — | — |

The author and mask probes were not run for Few-Shot or Soft in this
experiment; their separate historical probes use different protocols.
All four formula arms have lower mean-fold AUC than both Original and their
own random control, so **none meets the predeclared point-estimate rule**.
Combined has higher Macro-F1 but lower mean-fold AUC than both single arms.
Carrier is slightly higher than Combined on both point estimates but below
its random control on both; independent preservation requirements are also
unavailable. The constraint and unconstrained arms select parameters
separately, so their difference is not an isolated causal effect.

#### What actually changed

Percentages below use 14,439 present held source-feature occurrences; the
same source can occur in multiple folds. Unique sources are counted once if
changed in any held fold. `S↓` and `C↓` count attenuation of present
AI-marked Signal and Carrier occurrences, respectively; the denominators are
4,288 and 4,804. Carrier floor is the number of occurrences whose weight was
raised to 1 relative to the unconstrained factor at the selected parameters.

| Arm | Attenuated | Enhanced | Unchanged | Unique sources changed | Carrier floor | S↓ / C↓ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Original | 0% | 0% | 100% | 0 | — | 0 / 0 |
| Noise | 9.87% | 0% | 90.13% | 58 | — | 0 / 312 |
| Random Noise | 9.87% | 0% | 90.13% | 58 | — | 0 / 312 |
| Signal | 0% | 14.24% | 85.76% | 57 | — | 0 / 0 |
| Random Signal | 0% | 14.24% | 85.76% | 57 | — | 0 / 0 |
| Combined | 9.38% | 13.39% | 77.23% | 65 | — | 0 / 287 |
| Random Combined | 9.38% | 13.39% | 77.23% | 65 | — | 0 / 287 |
| Carrier | 8.22% | 15.96% | 75.82% | 64 | 306 | 0 / 0 |
| Random Carrier | 8.22% | 15.96% | 75.82% | 64 | — | 0 / 0 |

No AI-marked protected or Signal occurrence was attenuated; this partly
follows from the feature-level protection invariant and is **not** independent
evidence of preservation. Noise and Combined did attenuate AI-marked Carrier
occurrences. Carrier's 306 floor changes and mean absolute probability shift
of .00183 versus its same-parameter unconstrained refit show an actual
representation effect, not proof of semantic preservation. Thirty sources
with unknown facets were fully protected and unchanged in these arms.
Zero strength was selected in 7/24 Noise folds, 12/24 Signal folds, 6/24
Combined alpha folds and 13/24 Combined beta folds; Carrier selected zero
alpha in 5/24 and zero beta in 11/24.

The mean held raw versus L2-normalized representation distances were
.0468/.0453 for Noise, .2145/.0849 for Signal, .2296/.1142 for Combined and
.2614/.1243 for Carrier. This is a separate distance diagnostic, not a
retrained normalized arm. Mean probability shifts without/with refit were
.0014/.0027, .0064/.0112, .0066/.0121 and .0078/.0136, respectively; the
relative effective-coefficient changes were .112, .221, .277 and .310.
These quantities show adaptation and normalization effects but do not prove
either compensation or the classifier's use of the marked evidence.
Closed-set author accuracy did not decrease consistently; mask AUC varied
slightly and does not establish a causal shortcut or its removal.
In the Signal arm, removing all marked Signal or promoting all protected
features to Signal changed held weight factors by .142 and .103 per present
feature, respectively. Removing marked Carrier in the Carrier arm changed
them by .0076. These are deterministic factor perturbations, not measured
annotation-error rates, classifier-level sensitivity or inter-reviewer
agreement; the 96-source run used one adjudicated AI package.

#### Intervention-selected diagnostic, not an unbiased estimate

For each arm the subgroup contains sources changed in at least one held fold;
probabilities are still averaged across **all** held folds for those sources.
Original is evaluated on exactly that arm's subgroup. These post-selection
subsets differ between arms and are not an independent generalization test.

| Arm | Sources | Macro-F1 arm / Original | Pooled AUC arm / Original |
| --- | ---: | ---: | ---: |
| Noise | 58 | .410 / .396 | .399 / .417 |
| Signal | 57 | .475 / .431 | .478 / .489 |
| Combined | 65 | .480 / .417 | .432 / .431 |
| Carrier | 64 | .492 / .423 | .440 / .438 |

The paired author-cluster bootstrap 95% intervals for pooled Macro-F1
difference versus Original were Noise [−.027, .028], Signal [−.073, .065],
Combined [−.048, .094] and Carrier [−.045, .117]. Resampling only nine
authors, holding the fitted predictions fixed and overlapping training folds
make these descriptive, not formal significance tests; multiple comparisons
were not corrected. The mean paired fold-AUC differences versus Original
were −.019, −.010, −.029 and −.029 respectively. The full aggregate includes
matched-control intervals, calibration, paired fixed/broken counts, and
selection counts.

No separate blinded reference annotations were supplied: independent
feature-level false-attenuation, false-enhancement, SNR proxy, multifacet
preservation and human validation are unavailable. The observed AI-based
protection counts cannot substitute for them. The 30 abstaining sources, small
author count and label/author confounding limit generalization. These results
do not establish that the formula helps unseen authors or reduces author
information, nor that it is better than matched random reweighting.

#### Prespecified repair comparison: EXP-SIGNAL-REPAIR-TRAIN-001

This is a new exploratory comparison of the existing linear weighting
equation, not a replacement of prior experiments or their success gate.
Before running its outer evaluation, freeze the protocol below and record
the protocol and executable fingerprints in the aggregate. Use only the
verified 96 Train sources and the existing 24 author-pair folds. Seeds 7
(primary, matching the prior comparison) and 19 (sensitivity) change model
and random-control seeds, not author partitions.

The original carrier-constrained arm retains its prior candidate grid:
balanced or one of five component vertices and `alpha,beta` in
`{0, .5, 1}`. Each correction also selects `alpha,beta` from that grid,
using balanced coefficients unless otherwise stated. Include noise-only
and signal-only ablations, and matched random reweighting for every
intervention. All candidates use the same fixed-C classifier and author
folds. Select each arm on inner author-pair folds by pooled Macro-F1, lower
Brier, then smaller `alpha+beta`; remaining ties follow candidate order.
Random controls inherit the corresponding selected configuration and
permute signed changes within the existing protection and carrier strata.

The correction arms are:

1. **Rank:** replace every fit-partition component by its average-tie
   feature rank divided by vocabulary size. Four components are already
   ranked; this newly ranks the structural MI component.
2. **Min–max:** map each component to `(v-min(v))/(max(v)-min(v))`
   across the fit vocabulary; a constant component maps to zero and is
   counted as non-discriminating.
3. **No structure:** remove only the structural component from the
   balanced mean.
4. **Learned noise:** retain the original scales but estimate nonnegative
   component weights on each fit partition. For each feature with at
   least two unprotected occurrences, average the negative gold-label
   margin contribution from the existing leave-one-fit-author-out models.
   For each component let `r` be the Spearman correlation with that
   fit-only harm proxy, or zero when undefined. Set
   `w_k = (.05 + max(r_k, 0))/sum_l(.05 + max(r_l, 0))`.
   The positive prior makes undefined or nonpositive correlations
   explicitly revert to a balanced prior; their frequency is reported.
   This is association with a model-specific proxy, not semantic noise
   ground truth. V3 still shares the fit vocabulary and IDF with its
   internal held authors as documented above.
5. **Fractional Signal:** retain the original noise and protection, but
   use the fraction of a feature's unigram/bigram tokens marked by the
   supplied Signal spans as `Q`. This is a lexical coverage heuristic,
   not a probability, strength of meaning or reviewer confidence.
6. **Combined correction:** use ranked components, the learned nonnegative
   weights and fractional Signal together.

Every arm retains the original binary `P` for noise protection and the
Carrier floor. Thus a marked protected feature cannot be attenuated even
when fractional `Q<1`. Unknown Signal, Carrier or required facet evidence
retains the original abstention behavior; no unreviewed content is declared
noise. Fractional `Q` is assessed only as a model-facing representation
change. The AI spans contain no calibrated confidence or independently
verified evidence-strength labels, so those quantities cannot be learned or
validated here.

Report fit-component min/max/mean/variance and effective weighted
contribution on present unprotected held feature occurrences. Report
candidate choices and actual intervention counts, together with Macro-F1,
balanced accuracy, pooled-source AUC, mean within-fold AUC and Brier.
As a post-selection diagnostic, compute the AUC of each fit-derived `N`
ranking against mean negative gold-label margin contribution on held
unprotected features with at least two occurrences, using the same
definition as the prior .400 diagnostic. Report the association of binary
and fractional `Q` with held model-margin usefulness separately; neither
is a measure of semantic importance. Outer labels may be used for these
reports only, never for fitting or choosing a score, strength or method.

Preserve the existing decision rule: pooled Macro-F1 and mean-fold AUC must
both exceed Original and the matched control, balanced accuracy must not
fall below Original, and the intervention must be nonzero. The independent
evidence and multifacet-preservation requirements below remain mandatory;
they are unavailable without an independent review, so a numeric screen
alone is not success. Report seed 7 separately and seed 19 as sensitivity,
without selecting a winner by outer results. Nine authors and overlapping
folds prevent a robust causal or significance claim.

#### Why the four formula arms failed: EXP-SIGNAL-FAILURE-DIAGNOSTIC-TRAIN-001

This Train-only diagnostic reuses the same 96 sources and 24 overlapping
leave-pair-of-authors-out folds. It does not open Development or Test, change
the frozen success rule, or propose a replacement formula. The detailed
aggregate is in
[`EXP-SIGNAL-FAILURE-DIAGNOSTIC-TRAIN-001.json`](../results/selective_neutralization/EXP-SIGNAL-FAILURE-DIAGNOSTIC-TRAIN-001.json);
source-level predictions, terms and fold details remain in ignored `local/`.

**The N score did not rank features by held-label usefulness in this probe.**
Across folds its mean AUC for ranking eligible unprotected vocabulary features
whose average contribution across at least two held appearances opposed the
true labels versus features with nonnegative average contribution was .400
(chance is .500; fold 10th--90th percentile range .200--.613); mean Spearman
correlation with the harmful-contribution indicator was -.196. Component AUCs
ranged from .436 (`author_cond`) to .482 (`error`).
These are associations to one fitted linear model's margins, not semantic
ground truth or causal feature effects. A feature may support a narrative
without helping this classifier, and vice versa.

The overall N mean was .212 (10th--90th percentile .088--.404); for
unprotected features, the effective N mean was .341 (.122--.567). Among
known-Q held occurrences, 44.7% were marked Q=1; about 33.5% of held
occurrences had unknown Q and therefore were not changed by the Signal rule.

The components were only partly redundant (mean within-fold correlations:
`author_cond`/`error` .431, `author_cond`/`unstable` .343,
`pair`/`unstable` -.112). Their numeric scales were not comparable, however:
the four rank-based components each averaged .501, while raw normalized
structure MI averaged .0218. An equal-weight mean therefore did not give
structure equal practical influence. This is a scale/design asymmetry in the
implemented “balanced” setting; it may weaken that component, but does not
explain the other components' weak or inverse relation to the margin probe.
Pair ranks were very stable across folds (mean Spearman .952; top-100 Jaccard
.735) yet still had weak harmful-feature discrimination (AUC .455). Stability
alone did not mean the ranking was useful for this task.

**Q also did not separate helpful from harmful terms for this classifier.**
Of held term occurrences with known Q status, 4,288 were marked Q=1 and 5,311
Q=0; 4,840 more were unknown and left unchanged. Positive true-label margin
contributions occurred for 50.8% of Q=1 and 50.3% of Q=0 occurrences. Thus
the AI spans may represent narrative relevance, but in this data they did not
identify terms aligned with the linear classifier's held-label margin. This
cannot establish that Q annotations are semantically wrong; no independent
human reference was available. Among the most highly ranked N and Q terms,
roughly 88% and 77% respectively consisted entirely of English stopwords.
Stopwords are not inherently noise: negation, attribution, modality and
discourse carriers often use them. The result instead flags that span-to-token
mapping and the vocabulary-level scoring may be capturing many function-word
features rather than isolating narrative evidence.

Looking directly at changed occurrences under the frozen original model,
Noise attenuated 1,078 positive-margin (helpful) contributions and 967
negative-margin (harmful) contributions. Signal amplified 2,180 helpful and
2,108 harmful contributions. These counts are over repeated held-fold
occurrences, not independent terms. They are consistent with weak placement:
N attenuation slightly favored removing helpful contributions, while Q
amplified both directions almost evenly. The corresponding matched random
changes affected the same number of occurrences and produced different
classifications; this supports concern about where the formula places changes,
not proof that random selection is intrinsically superior.

With maximum existing strengths fixed (alpha and/or beta = 1), outcomes varied
with refitting and normalization; no setting consistently recovered the
desired effect. This is a mechanics comparison, not the nested-selected
operating point:

| Fixed-strength arm | Raw, refit Macro-F1 / mean-fold AUC | Raw, frozen classifier Macro-F1 / mean-fold AUC | Raw matched random, refit Macro-F1 / mean-fold AUC |
| --- | ---: | ---: | ---: |
| Original | .480 / .652 | .480 / .652 | — |
| Noise | .486 / .626 | .489 / .635 | .489 / .631 |
| Signal | .476 / .639 | .504 / .642 | .501 / .624 |
| Combined | .509 / .620 | .483 / .628 | .525 / .608 |
| Carrier | .519 / .627 | .483 / .632 | .516 / .627 |

Original raw and L2-normalized results were identical because the baseline
TF-IDF rows were already L2-normalized. After term reweighting, an extra row
normalization changed the effective intervention and produced mixed results;
it did not rescue an arm. Refit also had mixed effects: it raised Macro-F1 for
Combined and Carrier in this fixed-strength probe while lowering their
mean-fold AUC. This shows that both the classifier fit and normalization
change the measured outcome, but does not isolate a causal mechanism. The
main nested run and this fixed-strength diagnostic answer different questions
and should not be pooled.

For L2-normalized reweighted rows, refit/frozen-classifier mean-fold AUCs were
Noise .630/.638, Signal .647/.651, Combined .629/.635 and Carrier .635/.641;
the corresponding Macro-F1 pairs were .464/.489, .495/.485, .506/.476 and
.497/.476. This mixed pattern confirms that renormalization can change both
the relative feature perturbation and the model outcome. In the nested run,
the selector also frequently chose a no-op component (Noise beta was zero in
all folds; Signal alpha in all folds; Combined beta in 13/24 and Carrier beta
in 11/24). The selection was performed inside Train, but these zero choices
are evidence that the tested objective often found no useful strength for
those components in this small corpus; they do not by themselves identify why.

The protection rules were also narrower than “preserve every Carrier feature”:
the evidence mask protects mapped narrative evidence, while the explicit
Carrier floor operates only in the Carrier arm. In the selected primary run,
Noise and Combined still attenuated 312 and 287 AI-marked Carrier occurrences;
the Carrier floor changed 306 occurrences and shifted probabilities by only
.00183 on average versus its same-parameter unconstrained refit. These are
mechanical changes, not estimates of semantic harm. They show why evidence
protection and a separate Carrier constraint should not be treated as
equivalent safeguards.

The matched random controls preserve the intervention magnitude and eligible
feature strata while changing where the change is applied. In the primary
nested run each formula arm had lower mean-fold AUC than its matched random
control, while pooled AUC and Macro-F1 comparisons were not uniformly in the
same direction. The fixed-strength table is similarly mixed across metrics.
The evidence therefore points to weak *placement* of N/Q relative to this
classifier, rather than proving that random weights are generally better.
Possible contributors include AI-only evidence, feature-token mapping,
incommensurate component scales, normalization, refitting, and the small,
author-confounded corpus; this design does not identify one as the cause.

**A label-aware Oracle indicates classifier headroom, not usable generalization.**
As an intentionally optimistic upper diagnostic, the true held label was used
to amplify present features whose fit-only linear-model contribution pointed
toward that label and attenuate opposing features. Frozen-classifier Signal
Oracle reached Macro-F1 .917 and mean-fold AUC .985; Combined reached .927 and
.991. Because the true held label directly determined the weighting, this is
near-tautological and impossible at inference. It only shows that label-
directed changes can move this linear model; it does not show that N/Q can
discover the correct direction for an unseen author.

Overall, the diagnosis does not establish whether the main defect is the
formula, annotation quality, classifier, or corpus. It does show that the
current N and Q rankings fail to align with a classifier-margin diagnostic,
that the nominally equal N components use mismatched scales, and that
refitting/normalization materially alter effects. With nine authors, one
seed, overlapping folds and AI-only roles, the evidence supports a negative
result for the frozen method and a set of plausible failure mechanisms, not
a causal attribution. No new formula was developed.

**Noise** is the existing `N_ij` above: a fit-derived combination of author
association, rewrite sensitivity, instability, error contribution and mask
association, multiplied by `d_j(1-P_ij)`. **Signal**, denoted `Q_ij` to
avoid confusion with the earlier structural `S_j`, is *not* `1-N` and is
not computed from the class label or a classifier score. A reviewer marks
source spans relevant to the narrative: claims and assessments, stance,
values, responsibility, state role, legitimacy, causality, negation, modality
or intensity. A present feature gets `Q=1` if any of its word tokens occurs
in a marked span; other features get zero. Every Signal feature must also be
protected by the union of narrative-evidence features. A character span may
cross several facet spans: a claim may combine facts, stance, attribution and
causality. The runner checks this invariant after mapping both annotations to
the same vocabulary, at the feature level where weighting operates. Unknown
Signal or incomplete base evidence produces unknown `Q` for the whole source. A marked
span is a hypothesis about relevance, not proof: semantic importance, narrative
importance and label predictiveness are different constructs. Token sharing
may spread a span's status to other occurrences and boundary bigrams; TF-IDF
cannot distinguish their local roles or reliably represent discourse.

**Carrier** is a proposed preservation constraint on linguistic or structural
context that helps interpret a narrative: attribution context, connections,
syntax and discourse cues. A separate blind reviewer marks source spans, which
map to binary `C_ij` by the same conservative token rule. Carrier can overlap
noise, signal and ordinary syntax; it is not assumed to be a measurable
independent factor. An explicitly absent carrier has `C=0`; an unknown
assessment makes all carrier-constrained weights for that source equal to one.
Word/bigram TF-IDF omits much syntax and punctuation, so this constraint
cannot guarantee that a carrier is retained in the representation.

For `alpha,beta in [0,1]`, the deliberately simple candidate is:

```
W_ij = 1 - alpha*N_ij + beta*Q_ij
W^carrier_ij = max(1, W_ij) if C_ij = 1 else W_ij
X'_ij = X_ij * W_ij
```

`N,Q` are in `[0,1]`, so `W` is in `[0,2]`: negative weights are impossible
and amplification is bounded. An unknown `Q` leaves the entire source
unchanged in signal/combined arms; an unknown `C` also does so in the carrier
arm. The noise-only baseline retains the original unknown-evidence
abstention, without depending on signal annotations. Protection and
enhancement intentionally have different roles: `P` prevents attenuation;
`Q` adds amplification only on a reviewer-designated subset of `P`. This
avoids adding `P` itself as another bonus, but signal and protection are
still dependent and their effects cannot be interpreted as independent
causes. A false positive `Q` can amplify a shortcut; a false negative `P` or
`C` can permit harmful attenuation. Carrier and signal spans may overlap.

An alternative `exp(-alpha*N + beta*Q)` is positive but changes the
interaction and scale of feature weights and can amplify more rapidly. There
is no evidence here that it is preferable; the prepared comparison therefore
uses the bounded linear form rather than adding an uncalibrated nonlinear
family. Weights apply to the representation both when fitting the classifier
and when transforming held texts; the original texts are unchanged. Scaling
features also changes effective regularization, so a classification gain
alone is not evidence that the underlying narrative was enhanced.

**Predeclared comparison.** On the same valid nested Train-only
leave-pair-of-authors-out folds, compare Original, noise-only, signal-only,
combined, carrier-constrained, matched random for each intervention,
Few-Shot, Fixed Template Soft and V1–V3. Few-Shot uses the historical
Original-fit/rewrite-predict pipeline; Fixed Template fits its own vocabulary.
V1–V3 retain their historical algorithms and their internal vocabulary/IDF
caveat described above. For each inner fit, recompute vocabulary, IDF, noise
components and masks only from its fit partition. `alpha` and `beta` use the
inherited coarse grid `{0, 0.5, 1}`; noise component weights are either
balanced or one of the five simplex vertices. These are comparison candidates,
not empirically established optima. Select each method inside the inner folds
by pooled Macro-F1, lower Brier, then smaller `alpha+beta`; exact remaining
ties follow grid order. Zero strength is allowed and reported. The
carrier-constrained and unconstrained methods select separately, so differences
mix the constraint with nested parameter selection. The zero-alpha and
zero-beta arms are explicit signal/noise ablations; `C` is removed in the
combined arm.

Each random control inherits its corresponding selected weights and strengths.
Within each source it shuffles negative changes among present `P=0` features
and positive changes among present `P=1` features; the carrier control
excludes marked carrier features from negative changes. This matches the sums
of positive and negative weight changes per source, not their positions,
TF-IDF-weighted magnitude or semantic safety. It is a representation-level
control, not a random text edit. If no eligible change exists the control is
degenerate and must not be interpreted as a meaningful neutralization.

Report Macro-F1, balanced accuracy, pooled-source AUC, mean within-fold AUC,
Brier score, five-equal-width-bin expected calibration error (ECE) and
fixed/broken source counts against Original, using source-averaged
probabilities for pooled metrics and paired counts. Report the counts of
selected parameters and the magnitude and prevalence of changes. A
content-only mask probe predicts the field mask from held-author
representations and reports macro field AUC; association is not a causal
extractor-bias measurement. The closed-set author probe uses two
author-stratified folds, selection within their fit partitions, and reports
accuracy and Macro-F1; it is **not** unseen-author generalization. For each
such fold, between-author dispersion is the unweighted mean across authors of
the squared Euclidean distance of the held author centroid from the
sample-weighted held grand mean. Within-author dispersion is the unweighted
mean of each author's average squared distance from its held centroid; it is
unavailable unless every held author has at least two texts. Both quantities
mix style, topic and narrative and are not pure style measures.

Brier score combines calibration and discrimination, while ECE summarizes
bin-level calibration and may be unstable on small samples. Neither measures
narrative preservation.

The runner reports counts of attenuated, enhanced and unchanged **present
feature occurrences** on held source-folds; overlapping folds can count the
same source more than once. For the selected Carrier arm it also counts
features whose unconstrained weight was below one and was raised by the
Carrier floor, plus all changed factors. Its probability comparison refits
with and without Carrier at the same selected parameters, so it describes
the constraint at those parameters rather than a separately nested comparison.

Before the full run, add the following reporting diagnostics without changing
the selection grid or decision rule. Count unique sources changed in at least
one held fold per arm; report pooled metrics for those same sources and for
Original on that subset. This intervention-selected subset is descriptive and
is not an unbiased unseen-author estimate. Count fully protected sources and
held feature occurrences marked Signal or Carrier and attenuated, as well as
attenuated protected occurrences. These refer to the supplied AI annotations,
not independent evidence or human validation.

For uncertainty, use 2,000 paired author-cluster bootstrap draws (seed 7) of
the fixed pooled-source predictions to describe Macro-F1 differences against
Original and the matched control. Report percentile 95% intervals and paired
fold-AUC difference summaries. The nine authors are the resampling units;
the bootstrap does not refit models, account fully for overlapping training
folds, or provide a formal significance test. These diagnostics do not alter
the predeclared success gate or correct for multiple comparisons.

The L2 diagnostic compares `||x*w-x||` with
`||normalize(x*w)-normalize(x)||` on held representations. It does not
retrain or change the experiment's primary, unnormalized-after-weighting
arms. Mean probability shifts with and without refitting and relative
effective-coefficient differences are descriptive checks for adaptation, not
proof that the classifier compensated or used the intended narrative.

The runner also reports post-selection **representation sensitivity**
separately for marking all previously marked signal as absent, promoting all
protected-but-unmarked features to signal, and marking carrier absent. These
are deterministic perturbations on held representations after parameter
selection, with a fixed fitted method: they report mean absolute weight-factor
change per present feature. They do not measure actual annotation-error rates
or classifier-level sensitivity, and promoting an unmarked protected feature
does not prove it was a false signal. Independent blind annotations are
needed for false-unprotected and false-enhanced rates, per-facet coverage,
precision/recall, agreement and critical preservation failures. AI annotation
is AI review, not human verification.

**Signal-to-noise proxy.** Do not call the fitted model's own scores an
objective signal-to-noise ratio. With a *separate* blind reference assigning
binary narrative `Q*` and noise `T*`, for the same held source-feature
occurrences define
`E_signal = sum X_ij^2 W_ij^2 1[Q*_ij=1,T*_ij=0]` and
`E_noise = sum X_ij^2 W_ij^2 1[T*_ij=1,Q*_ij=0]`; report
`E_signal/E_noise` only when both classes are present and `E_noise>0`.
Exclude overlaps and unknowns, report their counts and annotation provenance,
and use identical held folds and denominators across methods. It is an
annotation-dependent representation-energy proxy, not a physical SNR or a
measure of correct meaning. Energies are summed across held source-fold
occurrences, so overlapping folds count a source more than once. The runner
reports numerator, denominator and feature counts, and returns unavailable
when no reference exists or the denominator is zero. With a reference it also
reports signal and carrier feature TP/FP/FN/unknown counts, reference-signal
and carrier attenuation counts, and reference-noise amplification counts.
These lexical indicators are not multifacet semantic validation.

**Decision rule, fixed before data access.** Treat a method as an exploratory
candidate for improvement only if both pooled Macro-F1 and mean fold AUC are
strictly higher than Original and its corresponding matched random control,
balanced accuracy is not below Original, and there is a nonzero intervention.
For a combined-over-single-arm claim, it must also exceed both signal-only
and noise-only on both metrics. For a Carrier added-value claim, carrier must
exceed combined on both metrics, its own matched random control, and actually
change at least one carrier-protected weight relative to the unconstrained
factor. All claims additionally require independently reviewed evidence that
reference-important features were not attenuated, per-facet preservation
assessment without classifier predictions, no critical known failure, and
reported unknowns. Unavailable audits make the decision unavailable, not a
pass; these exploratory point-estimate conditions are not a significance
test. Report negative or inconclusive results unchanged, with overlapping
folds and author-level uncertainty acknowledged. Do not select or alter this
rule after viewing results.

The additional private UTF-8 role JSON has the frozen `train_sha256`,
`review_type` (`ai` or `human`), `blind_to_source_labels: true`,
`blind_to_classifier_predictions: true`, and one `sources` entry per
`pair_id`. Each entry has `signal` and `carrier` objects with `status`
(`present`, `absent`, `unknown`); `present` requires nonempty `spans` with
zero-based Unicode `start`, exclusive `end` and exact `text`. Absent or
unknown roles must have no spans. The base evidence JSON must additionally
declare `blind_to_source_labels: true`. These declarations are not verified
review independence. IDs and quotations remain local.

An optional `--reference` points to a separate private JSON with the same
fingerprint, reviewer type and blindness declarations, plus
`independent_of_role_annotations: true`. Each source has `signal`, `noise`
and `carrier` assessments in the same span format. This reference is used
only for outer held-feature audit and the energy proxy, never selection or
training. Declared independence is not established by code; record whether
annotations are AI or human and how independence was assessed.

```powershell
$env:PYTHONPATH = "src"
$out = Join-Path $env:TEMP "signal_train96_aggregate.json"
if (Test-Path $out) { throw "Choose a fresh output path: $out" }
python -m experiments.algorithm_selection.run_signal `
  --train local\recovered\20261208\converted\train_only.csv `
  --manifest local\recovered\20261208\converted\train_only.manifest.json `
  --evidence local\recovered\20261208\frozen_inputs\train_blind_roles\model1_ai_train96_evidence_adjudicated_for_runner.json `
  --roles local\recovered\20261208\frozen_inputs\train_blind_roles\model1_ai_train96_roles_adjudicated_for_runner.json `
  --out $out
python -m pytest -q tests\test_signal_train.py tests\test_contextual_noise.py
```

The runner output must not exist and must be outside Git. Keep the evidence,
roles and individual records private; the checked aggregate and execution
provenance are linked above. The evidence and role JSON files are local AI
annotations: 30 sources contain at least one unknown facet and remain fully
protected, and no feature-level style shortcut audit is included. This command
evaluates Train only; it does not read Development or Test. No source-level
output is written.

**Research basis, not validation of this formula:** the distinction between
benchmark performance and transferable shortcuts is motivated by
[Geirhos et al., *Shortcut Learning*](https://arxiv.org/abs/2004.07780);
the need to evaluate evidence alignment separately from model faithfulness by
[DeYoung et al., *ERASER*](https://arxiv.org/abs/1911.03429); and robustness
across training environments by
[Arjovsky et al., *Invariant Risk Minimization*](https://arxiv.org/abs/1907.02893).
None of these sources establishes our proposed weights, carrier definition,
protection quality, or benefit on this corpus. The carrier analogy and bounded
linear form are hypotheses motivated by the supervisor and the existing
implementation, not a result borrowed from those papers.

### Score-repair results: EXP-SIGNAL-REPAIR-TRAIN-001

The [frozen protocol](#prespecified-repair-comparison-exp-signal-repair-train-001)
was locked before the completed outer runs. The
[aggregate](../results/selective_neutralization/EXP-SIGNAL-REPAIR-TRAIN-001.json)
contains both seeds, selections, controls and diagnostic summaries; input
annotations and individual predictions remain local. The verified Train
sample and 24 author-pair folds are unchanged. The new runner reproduces
the previous Original **and the selected Carrier arm exactly** at seed 7.
Only the latter is the “existing” formula below; the noise-only and
signal-only ablations in this new protocol also retain the Carrier floor.

| Arm, seed 7 | Macro-F1 | Mean-fold AUC | Pooled AUC | Balanced accuracy | Brier |
|---|---:|---:|---:|---:|---:|
| Original | .480 | .652 | .499 | .485 | .253 |
| Existing formula | .513 | .624 | .491 | .517 | .255 |
| Random, existing | .522 | .642 | .502 | .527 | .253 |
| Rank | .492 | .629 | .488 | .496 | .255 |
| Random, rank | .501 | .637 | .499 | .506 | .253 |
| Min–Max | .492 | .631 | .490 | .496 | .255 |
| Random, Min–Max | .489 | .642 | .501 | .495 | .253 |
| No structure | .492 | .629 | .488 | .496 | .255 |
| Random, no structure | .501 | .637 | .498 | .506 | .253 |
| Learned noise weights | .492 | .634 | .486 | .496 | .254 |
| Random, learned | .489 | .637 | .496 | .495 | .254 |
| Fractional Signal | .492 | .629 | .491 | .496 | .254 |
| Random, fractional Signal | .501 | .637 | .500 | .506 | .253 |
| Combined correction | .492 | .627 | .488 | .496 | .254 |
| Random, combined correction | .501 | .636 | .496 | .506 | .254 |
| Noise only | .477 | .641 | .489 | .484 | .254 |
| Random, Noise only | .480 | .646 | .490 | .485 | .254 |
| Signal only | .483 | .642 | .490 | .486 | .254 |
| Random, Signal only | .513 | .648 | .503 | .517 | .253 |

F1, pooled AUC, balanced accuracy and Brier use one mean probability per
source; the fold AUC averages 24 within-fold AUCs. Every intervention's
mean-fold AUC is below Original. None passes the fixed numerical gate;
the full gate is additionally unavailable without independent evidence
and multifacet preservation review. An F1 increase alone is not success.
The combined correction does not beat either isolated intervention on
both F1 and mean-fold AUC. Selected settings differ across arms: the
existing arm searches 54 candidates and the correction arms nine each,
while isolated arms search three; unequal search breadth limits comparison.

All intervention selections and intervention metrics were identical to full
displayed precision across seeds 7 and 19; the matched random controls varied.
For example, the learned-weight control moved from F1/AUC `.489/.637` to
`.471/.628`; the rank control moved from `.501/.637` to `.483/.629`.
This is sensitivity to two particular random seeds, not evidence of stability
over all seeds or a confidence interval. The fixed primary seed remains 7;
the second seed does not select a winner.

#### Scale and score quality

The table gives the mean across outer fits of vocabulary-level component
statistics. The four originally ranked components already average about .501.
The structural component originally has a much smaller scale; Min–Max and
rank affect it differently.

| Fit component | Mean minimum | Mean maximum | Mean | Mean variance |
|---|---:|---:|---:|---:|
| `author_cond`, raw | .0031 | 1.000 | .5007 | .0833 |
| `pair`, raw | .1662 | 1.000 | .5007 | .0786 |
| `unstable`, raw | .1866 | .9764 | .5007 | .0743 |
| `error`, raw | .2248 | 1.000 | .5007 | .0757 |
| `structure`, raw | .0058 | .2468 | .0219 | .00118 |
| `structure`, Min–Max | 0 | 1 | .0680 | .01999 |
| `structure`, rank | .0091 | .9998 | .5007 | .08331 |

No outer-fit component was constant and no outer-fit harm correlation was
undefined. On held unprotected feature occurrences, the mean structural
contribution to the *noise score before applying alpha* rose from `.0049`
with balanced raw components to `.0172` with Min–Max and `.1059` with rank.
The corresponding four other contributions for balanced raw were
`.0896/.1147/.0637/.1168` (`author_cond/pair/unstable/error`); rank leaves
these four unchanged. Rank thus equalizes their scale more closely, not
their semantic importance. It did not improve classification.

The original **balanced** N score reproduced the previously reported
held-margin-harm AUC `.400`. Rank scored `.404`, Min–Max `.399`, no
structure `.402`, learned weights `.430`, and the combined correction
`.426`. Thus fit-only learning moved this particular proxy upward by
`.030`, but it remains below `.5` and did not improve held-author
classification. The historical existing arm's inner-selected component
choices yield `.510` on the same held diagnostic; this is a different
scoring family, not the fixed balanced `.400` reference. The diagnostic
scores every fold's selected component vector even where `alpha=0`, so
it does not imply that the score affected the representation in every fold. Comparisons are
exploratory across dependent folds, and a model-margin proxy is not a
ground-truth label of stylistic noise.

On known protected feature occurrences, the held model-usefulness AUC of
binary Signal was `.51023`; fractional lexical coverage was `.50995`.
Neither establishes semantic importance, and the fractional rule did not
improve the diagnostic. This input has no independently calibrated
evidence-intensity or confidence scores: testing those versions of
continuous `Q` remains blocked. Binary protection was never relaxed.

#### What changed

Percentages below are over the 14,439 present held document-feature-fold
occurrences; Carrier counts are occurrences, not distinct sources.
“Sources changed” counts each of the 96 sources once if it changed in
at least one held fold.

| Arm | Weakened % | Strengthened % | Unchanged % | Sources changed | Carrier floor changes |
|---|---:|---:|---:|---:|---:|
| Existing | 8.2 | 16.0 | 75.8 | 64 | 306 |
| Rank | 5.0 | 14.2 | 80.8 | 64 | 189 |
| Min–Max | 4.6 | 14.2 | 81.2 | 64 | 177 |
| No structure | 5.0 | 14.2 | 80.8 | 64 | 189 |
| Learned | 6.4 | 11.9 | 81.7 | 61 | 240 |
| Fractional Signal | 4.8 | 12.7 | 82.5 | 61 | 166 |
| Combined correction | 5.7 | 12.7 | 81.6 | 61 | 218 |
| Noise only | 5.5 | 0 | 94.5 | 52 | 201 |
| Signal only | 0 | 14.2 | 85.8 | 57 | 0 |

All 30 sources fully protected due to unknown facets remained unchanged;
zero protected feature occurrences were attenuated in any arm. These are
checks against the supplied AI annotations, not human verification.
Carrier changed the numerical representation, but this experiment does
not establish added predictive or semantic value from the floor. The
matched control preserves the signed changes within the existing strata,
not necessarily TF-IDF-weighted magnitude or narrative meaning.

At seed 7, no-change was selected for 13/24 Noise-only and 12/24
Signal-only outer folds. The learned arm selected no change/noise
only/signal only/both in 7/7/3/7 folds. Choices are not independent
observations and do not establish an overall preference. For the existing
arm, the sum of held representation distances fell from `133.304` to
`63.413` after row L2 normalization; normalization reduced the distance in
272 of 510 source-fold occurrences. Across those 510 occurrences the sum
of absolute probability shifts was `3.980` without refitting and `6.959`
after refitting. These measurements show changed model behavior, not proof
that coefficients undo or preserve the intervention.

For the learned arm, five pooled sources were corrected and four broken
relative to Original. Its within-fold AUC was higher in 2 folds, lower in
14 and tied in 8; these overlapping folds are not independent trials.
Only nine authors, strong author/label confounding, AI-only evidence and
multiple tested variants preclude a robust significance or causal claim.
The experiment provides no independent evidence of narrative preservation
and no evidence that the repair improves unseen-author generalization.

### Synthetic calibration and ablation: EXP-CTX-SYNTH-001

The frozen synthetic fixture has 96 fictional feature-context observations
from eight fictional author groups: each group has three examples of each of
four predeclared cases: style noise, author-associated non-noise, protected
narrative, and stable non-noise. Five bounded component values and binary
protection are injected, not inferred from real texts. Seed `20261208` adds
independent Gaussian component perturbations with standard deviation 0.10,
clipped to `[0,1]`. The narrative protection is an oracle in this simulation.

Four outer group folds hold out two fictional authors at a time. Within each
outer fit, nonnegative coefficients `b` minimize mean squared error against
the injected noise labels subject to `sum(b) <= 1`. Inner leave-one-author-out
scores fit a nonnegative scalar calibration, capped at 1; the final outer-fit
coefficients are multiplied by it. Thus `lambda=sum(b)` and `w=b/sum(b)`;
zero coefficients cause no attenuation. No classification or review decision
uses an outer held-author label. Compare the full score, removing each
component, removing narrative protection, no attenuation and a seeded random
control that permutes full scores within each held author among unprotected
examples. The permutation exactly matches the amount of attenuation within
each author; it does not simulate text edits.
The recorded run used Python 3.11.9, NumPy 2.2.5, SciPy 1.17.1 and
scikit-learn 1.9.0.

Report AUC and Brier for the **injected synthetic noise labels**, mean
attenuation and attenuation of protected examples. These are implementation
and controlled-mechanism checks, not narrative classification, preservation,
author identification or proof of real-world utility. The ablation without
protection is synthetic only.

| Synthetic arm | Noise-label AUC | Brier | Mean attenuation on protected examples |
| --- | ---: | ---: | ---: |
| Full | 1.000 | 0.022 | 0.000 |
| No author / no structure | 1.000 / 1.000 | 0.022 / 0.022 | 0.000 |
| No rewrite / no instability / no error | 1.000 / 1.000 / 1.000 | 0.024 / 0.023 / 0.023 | 0.000 |
| No narrative protection | 0.869 | 0.130 | 0.468 |
| Matched random / unchanged | 0.758 / 0.500 | 0.200 / 0.250 | 0.000 |

These intentionally separable synthetic cases saturate AUC and cannot rank
the components in real data. In a separate **post-hoc stress check**, with
fitting unchanged, marking protected held examples unknown caused zero
attenuation, while incorrectly marking them unprotected caused mean
attenuation 0.880. This exposes sensitivity to false absence; it does not
measure changed meaning. [Complete aggregate](../results/selective_neutralization/EXP-CTX-SYNTH-001.json).

For comparison, existing Feature Noise V3 fixed settings on 96 Train sources
gave pooled source-averaged AUC/Macro-F1 of 0.500/0.527 for hard removal
at 25%, 0.489/0.522 for random removal at the same nominal percentage,
0.499/0.489 for soft weighting at 0.5, and 0.499/0.480 for Original.
The interventions do not necessarily change the same features or amount of
weight. Ablating the V3 rewrite or error component gave 0.498/0.506 and
0.494/0.506; author-conditional or instability ablations gave 0.508/0.527
and 0.506/0.527. These are prior V3 results, not results for the proposed
formula, and pooled AUC is not the mean within-fold AUC in other reports.
They do not establish that removal is superior to gradual weighting or that
any component is causally necessary. [Recorded Train aggregates](../results/feature_noise_v3/aggregate.json).

Reproduce the synthetic run in a fresh output location:

```powershell
$env:PYTHONPATH = "src"
New-Item -ItemType Directory -Force local | Out-Null
python experiments\selective_neutralization\contextual_synthetic.py --out local\contextual_synthetic.json
python -m pytest -q tests\test_contextual_noise.py
```

## Frozen pilot design: EXP-SEL-TRAIN-020

Use the 96-source Train-only join and verifier described in
[algorithm selection](algorithm_selection.md); verify its manifest and schema
before reading records. No mixed file is an admissible substitute. Select 20
IDs using `experiments/selective_neutralization/sampling.py`: require 96 unique
IDs and nine authors with at least two records each; rank authors and then each
author's IDs by SHA-256 over JSON `[experiment_id, 20261207, kind, ...]`,
breaking ties lexicographically. Take one per author per round until 20 are
selected. Thus seven authors contribute two and two contribute three. Selection
uses only identifiers and author groups, not text, labels, classifier outcomes
or preservation judgments. Store IDs and evidence locally, not in Git.

Freeze the source evidence, candidate generator, independently reviewed edits,
reviewer identity/version and prompt before evaluating classification. Assess
facts, stance, entities, attribution, values, responsibility, causality,
numbers, negation, modality, intensity and irony separately; support each
present facet with exact original spans. An absent or uncertain facet must be
explicitly labeled, never inferred from an unmarked span. The reviewer sees
original and edited text, not classifier predictions. AI judgments are AI
review, not human validation. Audit each arm against Original using a reviewer
separate from candidate/evidence generation; unknown counts as not preserved.
Record independent-review and annotation limitations, including correlated
model errors and missing spans.

Compare the same 20 IDs in Original, frozen Few-Shot, Fixed Template Soft,
Semantic Protector V2, random matched editing and Selective Neutralization.
For each source with accepted selective edits, sample without replacement
from its proposed candidates with the same category and original span length,
matching the selective edit count and affected character count; 100 random
replicates use seed 20261207. The selective candidate may itself be sampled;
if there are no alternatives, report that the control is degenerate rather
than claiming an independent baseline. Sources with no selective edits are
unchanged in the matched control. Apply random candidates without the
evidence/review gate, assess preservation independently and keep all
source-level output private. If any matching requirement cannot be satisfied,
report the control unavailable and do not pass the pilot gate.

For each arm report per-facet preserved/changed/unknown counts, fraction of
original characters in edited spans, rejected/proposed candidates, edited
source fraction and candidate-marker occurrences per 1,000 characters.
Denominators and unmatched samples are explicit. Run a closed-set author probe
on the same sources with two stratified folds, fixed seed 20261207, a
character 2--5 gram TF-IDF vectorizer fit inside each training fold and
logistic regression C=1; report accuracy and macro-F1. This is exploratory,
not unseen-author generalization. Measure structural-mask recovery using a
fixed extractor across arms and a content-only mask probe fitted inside each
fold; report the 13 field-wise scores and macro-average. Direct recovery from
explicit Fixed Template headers is tautological and reported separately. If
the extractor or folds are unavailable, mark the measurement unavailable.

### Frozen success gate

All conditions must hold before any 96-source expansion:

1. All synthetic positive and negative controls pass.
2. At least 4/20 sources have a nonempty accepted edit; zero edits is failure.
3. Independent AI review marks all 12 facets preserved on at least 19/20
   sources, **and on every edited source**; unknown or missing counts as failure.
4. Mean candidate-marker occurrences per 1,000 original characters decrease
   by at least 10% from Original. If the original rate is zero, the gate fails.
   This is a narrow surface metric, not proof of reduced author information.
5. Closed-set author accuracy falls by at least 0.05 absolute versus Original
   and is no higher than the mean matched-random accuracy. Both probes and the
   matched control must be available. Structural-mask recovery is reported
   for all arms; lack of an executable fixed extractor blocks the gate.

These are exploratory go/no-go criteria, not statistical proof. Do not change
thresholds after inspecting pilot outcomes. If any condition fails or cannot be
measured, report failure or unavailable and do not expand. On success only,
preregister the exact nested 96-Train author-held-out procedure and comparable
random controls before running Macro-F1 and AUC. No Test or historical-Test
outcome may influence the selection.

## Synthetic controls and reproduction

The tests inject explicitly constructed evidence and reviewer judgments:
one permitted local change; protected numbers, negation, modality, attribution
and causal wording; changed judgment for each of the 12 dimensions; uncertain
evidence or review; and cumulative edits. These test gating mechanics, not
whether any real reviewer or extractor is trustworthy. Sampling tests use
fictional IDs. They require no model, corpus, Test, network or credits.
On 2026-12-07, 25 selective-gate and sampling tests passed under Python 3.11.9
and pytest 9.1.1; the additional three existing anchored-evidence tests also
passed. [Aggregate record](../results/selective_neutralization/EXP-SEL-SYNTH-001.json).

```powershell
$env:PYTHONPATH = "src"
python -m pytest -q tests\test_selective_neutralization.py tests\test_selective_sampling.py tests\test_anchored_evidence.py
ruff check src\neutralization\semantic_protection experiments\selective_neutralization tests\test_selective_neutralization.py tests\test_selective_sampling.py
```
