# Narrative-preserving selective neutralization

## Status and scope

`EXP-SEL-SYNTH-001` is a synthetic software-control experiment, not evidence of
preservation or useful neutralization on real text. `EXP-SEL-TRAIN-020` is
preregistered but **blocked and not run**. The previously documented 96-source
Train-only join and manifest are absent from this checkout and the sibling
backup inventories checked; no local GGUF or llama-server was found under the
project parent. The historical mixed archives and Test were not opened. A
source owner must supply the fingerprinted, physically separate Train join and
manifest, a local reviewer and the other paired inputs before the pilot.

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

## Exploratory contextual feature weighting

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
