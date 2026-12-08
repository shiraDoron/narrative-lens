# GPT-6.2 annotation workbook reconciliation

**EXP-LBL-WORKBOOK-003** compares the GPT-6.2 workbook with archived AI annotations. The input was found in Downloads and copied to the ignored `local/human_labeling/` directory. The blank workbook is a separate input and remains available for human annotators.

| Check | Result |
| --- | --- |
| Narrative labels | 106/106 matched their blind IDs, source texts and previous AI labels. Exact agreement 40/106 (37.7%), Cohen's κ 0.110. |
| Original/Few-Shot preservation | All 40 pairs matched the key and sanitized source and rewrite text. GPT-6.2 marked 36 preserved and four partly preserved. |
| Prior preservation overlap | Nine same-source, exact-text pairs had prior blind decisions. Prior AI marked all nine preserved. The workbook agreed on eight and changed one to partly preserved. κ = 0 reflects the constant prior category. The other 31 have no paired decision in that prior blind panel. |
| Span identity | 94 spans across 30 texts matched the local key, exact source string and zero-based half-open offsets. |
| Span comparison | On 712 tokens assigned exactly one role by both AI reviews, 604 roles agreed (84.8%), κ 0.426. This excludes unmarked and multi-role cases. |
| Historic selective mask | 407/756 marked narrative tokens protected (53.8%), with a hit on 36/66 narrative spans. 50/91 marked stylistic tokens were protected (54.9%). |

The older narrative labeler used Insufficient Evidence for 89 texts. On these texts GPT-6.2 returned Insufficient Evidence 30 times, Ambiguous 30 times and a binary narrative 29 times. The comparison uses the archived mapping of L/R/A/U and is sensitive to how ambiguous material is categorized. All four partially preserved pairs had a strength flag and one also had a hedging flag. For narrative spans, the current and prior review overlap on 560 tokens, out of 756 marked in the current workbook and 787 in the prior review. The selective mask covers 416 unmarked tokens. Their evidence status is unknown. Historical reports that call uncovered annotation space false positives are lower-bound diagnostics under incomplete marking. All results are comparisons between AI reviews.

## Reproduce

From the oracle worktree with Python, openpyxl, NumPy and scikit-learn:

```powershell
$exp = '../final_project/artifacts/experiments'
$derived = '../integration_wt/local/neutralization'
python experiments/neutralization/reconcile_labeling_workbook.py --local local/human_labeling --semantic "$exp/narrative_semantic_decomposition/local" --noise "$exp/narrative_aware_noise/local/external_dev" --cohort "$derived/cohort_train_dev.csv" --corpus "$derived/corpus_train_dev.jsonl" --audit local/semantic_audit --preservation-prior "$exp/independent_evaluation/model2_blind_audit/blind_decisions_preservation_P001_P043.jsonl" --out results/workbook_reconciliation.json
python -m pytest -q tests/test_human_labeling_workbook.py tests/test_semantic_audit_metrics.py tests/test_oracle_and_noise_audit.py
```

[Aggregates and input fingerprints](../../../results/workbook_reconciliation.json) · [Manifest](../../../results/workbook_reconciliation.manifest.json)
