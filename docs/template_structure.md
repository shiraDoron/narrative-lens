# Fixed Template structure and grounded evidence

Experiment ID **fixed-template-structure-v1**. Frozen matched Train sources
and folds come from commit 63cbae4. Historical model predictions come from the
private evaluation checkpoint. The runner verifies all source, author, label
and fold keys before using the frozen predictions. Development and Test are
outside fitting and evaluation here.

From the evaluation worktree, use Python 3.11 and
experiments/evaluation_repro/requirements.txt. The sanitized Train/Development
handoff, archived corpus and original AI review must be available locally. The
template loader checks each matched Train source against its recorded SHA-256.

```powershell
$env:PYTHONPATH = 'src'
python -m pytest -q tests/test_template_structure.py tests/test_evaluation_repro.py
python experiments/template_structure/evaluate.py --derived ../integration_wt/local/neutralization --templates ../final_project/artifacts/experiments/fixed_template_20261130
python experiments/template_structure/evaluate.py --focused --derived ../integration_wt/local/neutralization --templates ../final_project/artifacts/experiments/fixed_template_20261130
python experiments/template_structure/audit.py --derived ../integration_wt/local/neutralization --templates ../final_project/artifacts/experiments/fixed_template_20261130
python experiments/evaluation_repro/build_registry.py
python experiments/evaluation_repro/publish_metrics.py
```

The private predictions file required from the prior evaluation is
local/evaluation/predictions.json. Individual transitions, grounded spans and
outer checkpoints are kept under ignored local/template_structure. The manifest
records input checksums, the historical prompt and model revision. Seed, grid
and preservation-panel eligibility are in experiments/template_structure/config.json.
The second pass fits only the focused controls and reuses all earlier rows.

On each outer fit, the new candidate grid chooses C using inner LPAO and pooled
Macro-F1, with Brier as the tie-break. The C=1 panel makes direct comparisons
with the historical fixed TF-IDF setting. All selection, vocabulary and IDF
fitting use the fit partition. Length-only controls fit a scaler on the fit
partition. The random matched-length null samples from the fit texts without
using labels. Its length is derived from the held text's Ultra rendering.

Frozen preservation panels use the 18-source historical quality audit and the
same held-out predictions from the main experiment. The denominator is the
number of aligned sources. For each subset, mean AUC uses only folds where
both labels remain. Partial AI signal means that NLI or the narrative guard
passed while the conjunctive gate failed. Full-pass, partial, audited failure
and unreviewed are separate states. Human certification is unavailable.

The structured prototype binds cached evidence to a unique exact source span.
Supported value phrases must occur verbatim, case-insensitively, in that span.
It preserves candidate stance and negation markings as unverified annotations.
Main-claim status, target and strength stay unknown when the cached evidence
cannot establish them. It abstains on spans with explicit Left-wing/Right-wing
designations. Its text serialization is evaluated independently of extraction.
