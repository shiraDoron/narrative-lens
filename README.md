# Narrative Lens

Can a classifier generalize to an **unseen author** without relying on writing
style or losing the narrative? This research examines author-style
interventions, suspected feature noise and preservation of narrative evidence.
It is exploratory research, not a validated tool for determining political
beliefs.

The current Left/Right bylined-opinion study and the older seven-narrative
study use different datasets and protocols; their results are not directly
comparable. The final **Test split is closed**.

## Research questions and hypotheses

| Direction | Question | Hypothesis under investigation |
| --- | --- | --- |
| Unseen-author generalization | Do representations generalize to authors absent from training? | Reducing author-specific style may improve classification for new authors. |
| Noise neutralization | Can suspected noise be weakened without suppressing narrative evidence? | Evidence-aware feature weighting may reduce shortcuts while preserving relevant information. |
| Structural shortcuts | Do extracted field-presence patterns predict labels for reasons other than narrative content? | Some apparent gains may rely on structural or extraction artifacts. |

These are hypotheses, not established conclusions. A feature can have more
than one role: **Noise** is a statistical suspicion; **Signal** is
text-grounded narrative evidence; **Carrier** supports communication of
meaning, such as attribution or connections. **Unknown** means the available
evidence does not justify a decision; absence of an annotation is not proof of
noise.

## Method at a glance

```text
Train sources and approved annotations
        ↓
Representations / interventions ──→ Original and matched controls
        ↓
Outer held-author folds; choose parameters on inner training folds
        ↓
Classification, author/structure probes, and separate preservation review
```

In the matched 96-source Train comparison, 24 leave-pair-of-authors-out
(LPAO) folds evaluate held-out authors. Some other studies use different
cohorts or folds: consult their protocols before comparing metrics. Mean
within-fold AUC and pooled AUC answer different questions. Author
identification is a separate closed-set diagnostic, not proof of either
generalization or preservation.

## Methods and formulas

| Method | What changes | Main caution |
| --- | --- | --- |
| Original and Few-Shot | Original text or a rewritten version | Rewriting may change meaning. |
| Fixed Template | Extracted fields are rendered as structured text | Presence or absence of fields can itself be predictive. |
| Feature Noise V1–V3 | TF-IDF features are removed or reweighted using statistical scores | Scores are heuristic, not causal proof of noise. |
| Contextual Noise and Signal/Carrier | Weights of individual features in a document change; source text does not | Evidence can be uncertain or wrong, and the classifier may adapt to the weights. |

For Contextual Noise Scoring, feature `j` in document `i` receives

```text
N_ij = d_j × (Σ_k w_k c_kj / Σ_k w_k) × (1 − P_ij)
```

Here `c_kj` are fit-derived noise components, `w_k` their nonnegative
combination weights, `d_j` a feature-frequency reliability factor, and
`P_ij` evidence importance. In the proposed extension,

```text
W_ij = 1 − αN_ij + βQ_ij     and     X'_ij = X_ij × W_ij
```

`Q_ij` is a separately annotated Signal indicator, not `1 − N_ij`;
`α` and `β` control attenuation and enhancement. A known Carrier can impose
`W_ij ≥ 1`; unknown Signal or Carrier can make the applicable arm leave the
weight unchanged. Noise-only has its own evidence-protection rule. For
definitions, ranges, overlaps, provenance and exact abstention rules, see the
[theoretical foundations](docs/theoretical_foundations_he.md) and
[algorithm map](ALGORITHM_HE.md). These formulas are research hypotheses,
not established signal-processing measurements.

## Findings and limitations

| Evidence | Result | Interpretation |
| --- | --- | --- |
| 96 Train sources, 24 matched author-pair folds | Mean-fold AUC: Original .652, Fixed Template Soft .711 | An exploratory predictive difference, not proof of preserved meaning. |
| Same Train cohort, field-presence mask only | AUC .689 | Structure is predictive; its cause has not been established. |
| Feature Noise V1–V3 | No consistent improvement | Results depend on protocol and metric; see the linked comparisons. |
| Conservative Signal pilot, 20 Train sources | Macro-F1 .375 vs .373 Original; mean-fold AUC .389 vs .427 | No consistent gain; this is not the full Noise/Signal/Carrier experiment. |
| Full `EXP-SIGNAL-TRAIN-001`, 96 Train sources | Original mean-fold AUC .652; Noise .633, Signal .642, Combined .623, Carrier .624 | None meets the frozen improvement rule; AI evidence is not independent preservation validation. |
| Author-channel diagnostic, 96 Train sources | Few-Shot: 66 style proxies .406→.240 author accuracy; word/bigram content .438→.532; char n-grams .499→.521 | Five dependent closed-set folds; feature groups mix style, topic, stance and narrative. This is not evidence of causal style removal or unseen-author improvement. |

The sample has only nine authors, and overlapping author-pair folds are
dependent. Labels and evidence have limitations; **AI review is not human
validation**. Better classification, lower author identification, or an
unchanged source text alone does not establish narrative preservation.
Meaning, attribution, negation, modality and strength require separate review.
See the [experiment index](EXPERIMENT_INDEX.md) for cohorts, results,
negative findings, methods and evidence, and
[research status](FINAL_RESEARCH_STATUS_HE.md) for the overall conclusion.

## Repository map

| Location | Contents |
| --- | --- |
| [`src/neutralization/`](src/neutralization/) | Active feature scoring, evidence protection, representations and evaluation helpers. |
| [`experiments/algorithm_selection/`](experiments/algorithm_selection/) | Train-only experiment runners; see each protocol before execution. |
| [`configs/`](configs/) | Versioned parameters, including historical pipeline configurations. |
| [`results/`](results/) | Aggregate results and manifests; the [experiment index](EXPERIMENT_INDEX.md) is the central entry point. |
| [`docs/`](docs/) | Methods, mathematical foundations, evaluation, limitations and reproduction guides. |
| [`artifacts/`](artifacts/) and [`docs/archive/`](docs/archive/) | Historical research artifacts and provenance, not necessarily runnable instructions. |
| [`src/narrative_lens/`](src/narrative_lens/) | Historical seven-narrative pipeline; see the [architecture map](docs/architecture.md). |
| [`tests/`](tests/) | Software checks, not the research Test split. |

Approved source texts, annotations and individual predictions belong in
ignored local storage, not Git. Historical reports may link to restricted
files that are intentionally absent from a fresh clone; do not restore or open
mixed-split inputs while Test is closed.

## Install and run safe software checks

From the repository root, using Python 3.11 for the active research
environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
$env:SETUPTOOLS_USE_DISTUTILS = "stdlib"
python -m pip install -e ".[dev]"
$env:PYTHONPATH = "src"
python -m pytest -q tests\test_selective_neutralization.py
```

This check uses synthetic software fixtures: it neither reproduces a research
result nor opens Test. The package declares Python >=3.10; dependency versions
and environment caveats are in the [running guide](docs/running.md).

For real-data reproduction, use only approved, physically separated inputs and
the verified experiment-specific manifests; results may not be reproducible
from a fresh clone without private inputs. Start with the
[Train-only instructions](docs/algorithm_selection.md), the relevant
[experiment protocol](docs/selective_neutralization.md), and the
[reproduction and privacy limits](docs/reproducibility.md). Historical
loaders may read mixed splits, overwrite outputs or call external services;
their presence is not permission to run them.
In particular, redirect the Train-only guide's `--out` paths to a fresh local
directory and update the downstream `--nested` path accordingly; its
historical output paths otherwise overwrite tracked aggregates.
