# Historical local classifier probe

**EXP-LLM-HISTORICAL-DEV-001** is an eight-source Development diagnostic discovered in the shared checkout during the Model 2 inventory. The historical code and raw per-source predictions remain in the shared research workspace. The checked-in archive contains the aggregate metrics and fingerprints of the original program and result file. A new runner accepts explicitly sanitized inputs and preserves the pinned model revision, selection rule, the two Train examples, five prompt conditions and the final A/B logit comparison.

| Archive condition | Macro-F1 | Accuracy |
| --- | ---: | ---: |
| Zero-shot | 0.333 | 0.500 |
| Few-shot | 0.619 | 0.625 |
| Original plus semantic | 0.365 | 0.375 |
| Semantic only | 0.564 | 0.625 |
| Neutralized | 0.333 | 0.500 |

No Original text was changed by the protector in this probe. The practical meaning of the comparison is limited by the eight sampled examples and provisional labels. Historical source code filtered a combined archive after loading it. The replay takes the sanitized 96/43 files, uses only local model weights and preserves the same hash-based two-per-author selection. No fitting or arm selection on Development is part of this reproduction.

**Closed-Test warning:** the replay also reads the entire representations file.
Its fingerprint does not establish that it contains only Train/Dev records.
Do not run the command below until that separate input is independently
attested as physically prefiltered. See the [exposure assessment](../../../../docs/test_exposure_assessment.md).

```powershell
$p = 'artifacts/experiments/narrative_semantic_decomposition/advanced'
$derived = '../integration_wt/local/neutralization'
$local = '../final_project/artifacts/experiments/narrative_semantic_decomposition/local'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
python "$p/llm_historical_replay.py" --cohort "$derived/cohort_train_dev.csv" --corpus "$derived/corpus_train_dev.jsonl" --representations "$local/representations.jsonl" --out "$p/llm_historical_replay_results.json"
```

[Archived aggregate](llm_historical_archive.json)

The prefiltered CPU replay reproduced Zero-shot and Few-shot exactly. The optional process was stopped after more than 12 minutes. The three remaining arms retain their archived metrics and can be replayed with the same command. [Replay checkpoint](llm_historical_replay_checkpoint.json)
