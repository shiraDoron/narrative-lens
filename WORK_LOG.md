# Work log

## 2026-12-06 — Fixed Template mechanism

- Started from 63cbae4 on research/evaluation-and-reproducibility. Reused the
  existing predictions across 96 Train sources and 24 author-pair folds.
- Bound historical templates by source SHA-256. Checked the actual GGUF
  manifest and differentiated it from an earlier 0.5B extractor in the archive.
- Ran the common-fold content and structure ablations and a focused follow-up
  for length, token frequency, explicit designations and evidence roles.
- Reused the historical independent AI review and reported all cohorts,
  including subsets that had no valid comparison.
- Kept per-source predictions, audit cases, spans and checkpoints local.
  [Study report](results/template_structure/REPORT_HE.md)
