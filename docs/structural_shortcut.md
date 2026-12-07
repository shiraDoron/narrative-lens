# Reproducing the structural shortcut experiments

The parent is `7c496e1` on `research/evaluation-and-reproducibility`. Use the sanitized Train/Development handoff, the existing Fixed Template archive and the saved matched-fold predictions. The classification panel uses the same 96 Train documents, provisional labels and 24 eligible author-pair folds as the parent. Development is used for the annotation export. No selection or reporting uses Development labels.

From the evaluation worktree, use Python 3.11 or later with the [evaluation dependencies](../experiments/evaluation_repro/requirements.txt). The paths below point to the sibling worktrees and preserve the original Model 2 files.

```powershell
$env:PYTHONPATH = 'src'
$derived = '../integration_wt/local/neutralization'
$templates = '../final_project/artifacts/experiments/fixed_template_20261130'
python -m pytest -q tests/test_structural_shortcut.py tests/test_template_structure.py tests/test_evaluation_repro.py
python experiments/structural_shortcut/audit.py --derived $derived --templates $templates
python experiments/structural_shortcut/probe.py --derived $derived --templates $templates
python experiments/structural_shortcut/manifest.py --derived $derived --templates $templates
python experiments/evaluation_repro/build_registry.py
python experiments/evaluation_repro/publish_metrics.py
```

The SHA-256 of `local/template_structure/predictions.json` and the versioned inputs are recorded in the manifests. The loader checks source IDs and original text SHA-256 before using archived variants. Annotation files and per-source review material go under the ignored `local/structural_shortcut/` path.

The model probe fits each vocabulary, classifier, presence-recovery probe and covariance basis on the fit partition of the outer fold. The stronger projection setting removes empirical linear cross-covariance on fit data. The held-author measure evaluates whether that persists outside fit. The separate-channel model exposes the content and mask separately and fits a classifier on both. The content-only baseline uses saved predictions. Both the fixed schema and the mask channel permit deterministic mask recovery before vectorization. Linear and RBF probes evaluate TF-IDF or projected features after vectorization.

- [Field audit](../results/structural_shortcut/FIELDS_HE.md)
- [Narrative preservation and annotation export](../results/structural_shortcut/PRESERVATION_HE.md)
- [Related literature](structural_shortcut_literature_HE.md)

