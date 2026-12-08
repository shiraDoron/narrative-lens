# Model 2 semantic research archive

The frozen research tree is `ce50eeb` on `research/semantic-narrative`. Its successor `research/semantic-evidence-followup` branched from this exact tree. The catalog records prior, already completed runs and assigns stable IDs to artifacts that lacked one. [Machine-readable manifest](../../../artifacts/experiments/narrative_semantic_decomposition/model2_archive_manifest.json)

Two current aggregate files and their producers omit author-level details; their
originals remain in a restricted local backup and in historical Git objects.
The manifest retains historical hashes and records separate hashes for the four
current publication-safe replacements. Old Git history remains public.

| Experiment ID | Code and aggregate artifacts under `artifacts/experiments/narrative_semantic_decomposition` |
| --- | --- |
| EXP-M2-SEM-DECOMPOSITION-001 | `semantic.py`, `semantic_decomposition.py`, `semantic_results.json`, `semantic_intervals.*` |
| EXP-M2-MECHANISMS-001 | `mechanisms.py`, `mechanism_results.json`, `political_occlusion*` |
| EXP-M2-CHANNELS-001 | `separate_channels.py`, `separate_channel_results.json`, `v2_controls.*` |
| EXP-M2-MATCHED-001 | `matched_controlled.py`, `matched_controlled_comparison.json` |
| EXP-M2-EXTERNAL100-001 | `select100.py`, `label100.py`, `score100.py`, `external100_results.json`, `external_semantic_probe.*` |
| EXP-M2-EXTERNAL-QC-001 | `label_controls.py`, `external_label_controls.json`, `alternate_labeler.py`, `alternate_label_controls.json` |
| EXP-M2-CROSSED-QC-001 | `review_packets.py`, `control_pool_summary.json`, `supplementary_*` |
| EXP-M2-PRESERVATION-001 | `preservation_guards.py`, `preservation_guard_aggregate.json`, `preservation_self_results.json` |
| EXP-M2-ADVANCED-001 | `advanced/experiment.py`, `advanced/results.json`, `advanced/threshold_curve.*` |
| EXP-M2-ATTRIBUTION-001 | `advanced/gain_decomposition*`, `advanced/block_mass.*` |
| EXP-M2-SPANS-001 | `advanced/evidence_v2.py`, `advanced/export_masks.py`, `advanced/mask_export_summary.json`, `advanced/test_evidence.py` |
| EXP-M2-WINDOWS-001 | `evidence_windows.py`, `advanced/audit_windows.py`, `advanced/build_context_review.py` and the window/context summaries |

## Reproduction boundary

Use `git show ce50eeb:<path>` to retrieve the exact historical source and declared configuration. Protocols and source roles are recorded in [extraction](../../../artifacts/experiments/narrative_semantic_decomposition/EXTRACTION_PROTOCOL.md), [external cohort](../../../artifacts/experiments/narrative_semantic_decomposition/EXTERNAL_PROTOCOL.md), [review](../../../artifacts/experiments/narrative_semantic_decomposition/REVIEW_PROTOCOL.md), and [advanced protocol](../../../artifacts/experiments/narrative_semantic_decomposition/advanced/PROTOCOL.md). Historical corpus-loading commands may read a combined corpus before filtering. Inspect their code and supply prefiltered inputs for any future replay under the current split restriction. The safe software check needs no corpus.

```powershell
python -m pytest -q artifacts/experiments/narrative_semantic_decomposition/advanced/test_evidence.py
```

The shared research checkout retains private representations, prediction and mask traces, paired reviews and evidence-window packets under ignored or untracked `local` directories. The archived independent calibration failure and mixed or negative Development results remain relevant. External labels are provisional or AI-proposed, and held-author Train and historical Development metrics have different comparison units. [Research report](../../../artifacts/experiments/narrative_semantic_decomposition/REPORT_HE.md) · [Advanced report](../../../artifacts/experiments/narrative_semantic_decomposition/advanced/REPORT.md)
