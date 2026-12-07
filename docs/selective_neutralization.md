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
