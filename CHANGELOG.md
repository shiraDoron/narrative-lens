# Changelog

## 2026-12-07

- Integrated the oracle/AI-review and Semantic Evidence Followup histories into
  the evaluation branch without changing existing research results.
- Expanded the experiment registry and added a local-uncommitted path manifest.
  Publication, full inventory and safe release review remain open.
- Added Train-only field-fill, author, topic, fold and decision analyses on the frozen Fixed Template predictions.
- Reviewed 14 harmed decisions and four controls. Added local Train/Dev annotation exports for Model 2 and source-to-rendering preservation checks.
- Compared fixed-scheme, two-channel, projected, Field Dropout and evidence-grounded representations with linear and RBF mask recovery probes.
- Ran paired Qwen prompt, rewrite and model-size interventions. Recorded exact prompts, runtime identities and null-mask changes.
- Completed Train-only nested combined-method comparison with pooled and mean-fold AUC, an author/mask recovery probe, and an eight-source local Qwen prompt pilot. The combined method did not improve mean-fold AUC over Fixed Template Soft; no Test data was opened.
- Added three-source prediction-blind AI review of Fixed Template Soft/Ultra, with source text and individual decisions retained locally.
