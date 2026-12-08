# Narrative Lens

Research on author-style interventions, narrative preservation and
unseen-author generalization. The repository contains two related but distinct
studies; historical seven-narrative results and the later provisional
Left/Right bylined-opinion study use different datasets and protocols.

## Research directions

| Direction | Question | Current evidence |
| --- | --- | --- |
| Structural Shortcut Bias | Does field-presence structure predict labels through narrative, author or extractor signals? | Mask-only AUC .689; prompt changes altered extracted masks in a small pilot. Causes are not identified. |
| Unseen-author generalization | Can style intervention or an inference-time policy help on unseen authors while preserving narrative? | Fixed Template Soft reached mean-fold AUC .711 vs .652 Original; adaptive gating was unreliable, and preservation is not human-validated. |

No evaluated intervention has established both narrative preservation and
reliable improvement on unseen authors. Results are exploratory Train evidence;
Test is closed.

For side-by-side methods, cohorts, metrics and limitations, start with the
[experiment index](EXPERIMENT_INDEX.md). The two studies share tools and
motivation but have different datasets: structural-mask results concern the
provisional bylined-opinion corpus, while the older seven-narrative study is
historical and is not directly comparable.

## Start here

1. [Research status](FINAL_RESEARCH_STATUS_HE.md) — conclusions and open limits.
2. [Experiment index](EXPERIMENT_INDEX.md) — question, sample, result, limitation and evidence links.
3. [Algorithm overview](ALGORITHM_HE.md) — visual path, example and links to implementation and runner.
4. [Theoretical foundations](docs/theoretical_foundations_he.md) — formula history, definitions and literature.
5. [Narrative preservation analysis](docs/narrative_preservation_failure_analysis_he.md) — failure taxonomy and review protocol.
6. [Reproduction guide](docs/reproducibility.md) — safe inputs and limits.

Historical reports and the chronological lab notebook are preserved under
[`docs/archive/root-history/`](docs/archive/root-history/README.md); dated plans
there are records, not active instructions. The full experiment and metric
registries are [`experiments/registry.csv`](experiments/registry.csv) and
[`results/metrics_registry.csv`](results/metrics_registry.csv).

## Code and checks

Algorithm code lives in `src/neutralization/`; experiment runners and configs
are under `experiments/` and `configs/`. The [architecture map](docs/architecture.md)
distinguishes the current research components from the historical pipeline.
Install development dependencies and
run the selective-neutralization synthetic software checks from the repository
root:

```powershell
python -m pip install -e ".[dev]"
$env:PYTHONPATH = "src"
python -m pytest -q tests\test_selective_neutralization.py
```

These checks do not reproduce research results. Some inputs and row-level
outputs remain local. Do not run legacy loaders that read mixed splits while
Test is closed; see [privacy and rights](docs/privacy_rights_assessment.md) and
[known limitations](docs/known_limitations.md).
