# Research tag map

The integration closure remainder is documented at
[`docs/closure_remainder_20261207.md`](closure_remainder_20261207.md). The
current-tree consolidation tag was created after the sanitized snapshot passed
CI. It does not clear or rewrite historical public Git objects.

Targets are commit IDs; existing annotated tags were not changed. The archive
tag is lightweight. Each listed research tag was checked for a representative
artifact at its target, not for complete reproduction or distribution rights.
All 27 historical research tags matched their remote tag objects at the earlier integration check. The consolidated tag was verified remotely after creation.
The local `archive/pre-clean-history-2026-09-10` tag is not on origin; it was
not pushed because the pre-clean history has not passed privacy and rights review.

| Tag | Target | Representative artifact or scope |
| --- | --- | --- |
| archive/pre-clean-history-2026-09-10 | d87a5ba | Pre-clean historical archive |
| thesis/dataset-baseline-v1 | 5c9562a | Initial dataset and pipeline README |
| thesis/style-intervention-v1 | 1c06603 | Historical style prompt revision |
| thesis/few-shot-gain-audit-v1 | 7569e09 | Few-Shot gain results |
| thesis/feature-noise-v1 | 2f26588 | V1 feature-noise implementation |
| thesis/feature-noise-v2 | 3357e55 | V2 feature-noise implementation |
| thesis/semantic-decomposition-v1 | b4c336f | Semantic decomposition |
| thesis/blind-audit-v1 | e582453 | Blind label comparison |
| thesis/integration-v1 | 3e396e1 | Noise and semantic histories; before V3 |
| thesis/feature-noise-v3 | fafdfb5 | Nested V3 aggregate |
| thesis/evaluation-protocol-v2 | a8932e3 | Matched evaluation |
| thesis/fixed-template-structure-v1 | 7c496e1 | Template structure report |
| thesis/oracle-diagnostic-v1 | c93e8cf | Oracle and semantic audit |
| thesis/ai-review-v1 | efffe90 | AI review and semantic recheck |
| thesis/structural-mask-audit-v1 | 934198d | Field and preservation audit |
| thesis/structural-neutralization-v1 | 22b4439 | Structural neutralization |
| thesis/structural-extractor-stability-v1 | 46f2b97 | Extractor sensitivity pilot |
| thesis/semantic-evidence-followup-v1 | a02a38c | V2 and synthetic LLM follow-up |
| thesis/model2-semantic-archive-v1 | 1c307c6 | Semantic catalog of archive tree ce50eeb |
| thesis/model2-workbook-reconciliation-v1 | 2f1f7c0 | AI workbook reconciliation |
| thesis/model2-protector-v2-complete | 743ab7d | V2 synthetic controls and Development diagnostic |
| thesis/model2-noise-component-archive-v1 | 0d5c12e | Catalog of historical noise-component diagnostic |
| thesis/model2-fixed-template-review-v1 | 0a720d7 | Local workbook and AI Fixed Template review |
| thesis/model2-historical-local-probe-v1 | 5a5f735 | Historical LLM Development probe and replay script |
| thesis/model2-integration-handoff-v1 | 7cf1919 | Research handoff |
| thesis/model2-historical-replay-checkpoint-v1 | a08104e | Partial two-arm LLM replay checkpoint |
| thesis/full-integration-review-v1 | 6248e12 | Earlier review snapshot; predates the three Model 2 updates above |
| thesis/full-integration-review-v2 | e513458 | Review snapshot following the first six Model 2 updates; before the handoff and checkpoint |
| thesis/reviewed-local-code-v1 | b91b92b | All 79 absent code/document paths reviewed; 58 archived and 21 kept local; other artifact review incomplete |
| thesis/model2-train-followup-replay-v1 | f007d98 | Train V2 gate diagnostic, direct AI review and five-arm aggregate replay; exact historical inputs unverified |
| thesis/consolidated-research-v1 | c49375f | Sanitized, CI-verified consolidated `main` snapshot; historical rights remain unresolved |

For safe reproduction, inspect the tag in a separate worktree and follow the
specific report and [reproduction guide](reproducibility.md). Several historical
commands read combined files containing Test; do not run those commands while
Test is closed. Many runs require private inputs and pinned local models, so a
tag alone does not establish reproducibility. The archive tag was not reviewed
for privacy, contents or compatibility.
