# Current study map

The bylined political-opinion study uses provisional text-level labels. Its historical clean cohort is 96 Train, 43 Development and 70 historical Test excerpts. Historical Test results cannot establish independent generalization after the many recorded comparisons. The legacy seven-label sources remain a separate study.

| Series | Outcome and provenance | Location |
|---|---|---|
| Style intervention, Paraphrase and Uniform | Paired source-level style and semantic diagnostics | artifacts/experiments/style_intervention_v2_20261026; uniform_style_20261130 |
| Minimal and Train200 | Conservative rewrites; 348 candidates; human adjudication pending | artifacts/experiments/minimal_followup_20261117; train200_calibration_20261129 |
| StyleRemix | GPU feasibility and failure logs; published score on the historical 209 cohort is unavailable | artifacts/experiments/styleremix_20261122 |
| Fixed Template and repair | Matched template and structural probes; retrieval of original wording as a preservation control | fixed_template_20261130; fixed_template_repair_20261130 |
| Direct Few-Shot | Three fictional examples; five lexical seeds 7/42/123/2026/31415; 209 matched pairs; historical Test .555 Original vs .601 rewritten, paired clustered CI crosses zero | fixed_template_repair_20261130/FS209_REPORT_HE.md |
| Controlled Few-Shot | 96-source feature ablation and eight-source matched comparison; failed predeclared convergence and robustness criteria | controlled_few_shot |
| Narrative-Aware Noise Neutralization | Single-feature interventions, paired predictions, provenance and held-author intake | narrative_aware_noise |

## Reproduction and distribution

The public repository holds code, split lineage, manifests and measurements cleared for release. Keep article bodies, raw blind review materials, credentials, runtime logs that may expose source content, and model weights in a local copy with access controls. A clean public clone alone cannot generate the exact manually authored rewrite corpus. Use the frozen locally retained corpus, referenced by SHA-256, for exact reruns. Do not infer clearance to distribute an article from its availability on a publisher website. Unpublished worktree artifacts and prior failed runs remain in their original directories. Review packages and private predictions are not staged. Existing tracked historical artifacts and commits were retained intact.

For Narrative-Aware Noise Neutralization, install the repo environment, then run with the authorized local corpus:

    python artifacts/experiments/narrative_aware_noise/noise.py --corpus PATH_TO_FROZEN_FS209_JSONL --out PATH_TO_PRIVATE_OUTPUT
    python artifacts/experiments/narrative_aware_noise/freeze_models.py --corpus PATH_TO_FROZEN_FS209_JSONL
    python artifacts/experiments/narrative_aware_noise/intake.py

The intervention rules are deterministic. Historical classifier configuration is word/bigram TF-IDF with sublinear counts and balanced logistic regression. Author classifiers use the frozen 66-feature surface representation. A new run writes probabilities, labels, edits, predictions and per-author and per-label metrics locally. The index does not assign permissions to export private or copyrighted research inputs.
