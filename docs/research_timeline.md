# Research timeline

- August and September 2026. Dataset and BERTopic baseline, topic representation and tuning, classifier comparisons and held-author evaluation. See notebook sections 1–24.
- October 2026. Author-signature analysis, style intervention, freshness and selective-prediction experiments. See sections 25–36.
- November 2026. Paired rewrite intake, human-validation preparation, minimal rewriting, formal note of access failures in StyleRemix, Uniform Style and template studies.
- December 2026. Frozen Few-Shot evaluations, feature noise V1 and V2, semantic decomposition, external evidence windows, blind audit, integration and V3 nested LPAO.
- Current evaluation branch. Starts at d03914be316e315c82df770121e079e88bd8355f. Uses fixed historical and nested Train-only comparisons on common folds.
- 2026-12-06. Oracle diagnostic, AI span audit, human-labelling workbook and
  AI review comparison. Human adjudication remains pending.
- 2026-12-07. Structural neutralization and extractor sensitivity, workbook
  feasibility, Semantic Protector V2 synthetic tests and local LLM synthetic
  controls. The integration branch merges the research histories; it is not a
  new experiment or a validated release.

Dates in the registry are commit provenance where exact execution dates are unknown. Historical notebooks and data artifacts remain in their original paths.

| Historical annotated tag | Verified target | Artifact covered |
| --- | --- | --- |
| thesis/dataset-baseline-v1 | 5c9562a | Initial baseline corpus and pipeline |
| thesis/style-intervention-v1 | 1c06603 | Style prompt revision on 30 Train texts |
| thesis/few-shot-gain-audit-v1 | 7569e09 | Historical gain audit |
| thesis/feature-noise-v1 | 2f26588 | Historical LOAO model and results |
| thesis/feature-noise-v2 | 3357e55 | Historical LOAO variants and results |
| thesis/semantic-decomposition-v1 | b4c336f | Early semantic representation and controls |
| thesis/blind-audit-v1 | e582453 | Blind label agreement and secondary evaluation |
| thesis/integration-v1 | 3e396e1 | Semantic and noise implementation integration |
| thesis/feature-noise-v3 | fafdfb5 | Nested V3 Train results and historical Development |
| thesis/evaluation-protocol-v2 | a8932e3 | Matched Train evaluation and 109 arm configurations |
