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


## Extractor pilot

The pilot uses local llama.cpp and verifies both GGUF checksums. The following repeats the two panels. The paired 3B report must exist before the 0.5B run to include the direct cross-model comparison. The local cache keeps mask results, not source text or model completions. Use a fresh worktree cache for new inference. The experiment records the original and revised parallelism in the primary JSON.

```powershell
$archives = '../final_project/artifacts/experiments'
$runtime = "$archives/author_style_controlled_20261026/runtime_llama"
$server = "$runtime/llama-server.exe"
$primary = "$archives/verified_human_style_followup_20261026/runtime/qwen2.5-3b-instruct-q4_k_m.gguf"
$alternate = "$runtime/qwen2.5-0.5b-instruct-q8_0.gguf"
python experiments/structural_shortcut/extract.py --derived $derived --templates $templates --server $server --weights $primary --rewrite-dir "$archives/style_intervention_v2_20261026" --threads 4 --workers 2
python experiments/structural_shortcut/extract.py --derived $derived --templates $templates --server $server --weights $alternate --alternate --port 18121 --threads 2 --workers 2
python experiments/structural_shortcut/manifest.py --derived $derived --templates $templates
```

The archived baseline and original weights need to be available locally. The four main sources are fixed by author then by the SHA-256 of the source ID. The two paraphrase sources use the external AI preservation review and exact source matching. All comparison numerators and denominators count valid paired masks. [Extractor results](../results/structural_shortcut/EXTRACTOR_HE.md)
