# Historical local classifier probe

**EXP-LLM-HISTORICAL-DEV-001** is an eight-source Development diagnostic discovered in the shared checkout during the Model 2 inventory. The historical code and raw per-source predictions remain in the shared research workspace. The checked-in archive contains the aggregate metrics and fingerprints of the original program and result file. A new runner accepts explicitly sanitized inputs and preserves the pinned model revision, selection rule, the two Train examples, five prompt conditions and the final A/B logit comparison.

| Archive condition | Macro-F1 | Accuracy |
| --- | ---: | ---: |
| Zero-shot | 0.333 | 0.500 |
| Few-shot | 0.619 | 0.625 |
| Original plus semantic | 0.365 | 0.375 |
| Semantic only | 0.564 | 0.625 |
| Neutralized | 0.333 | 0.500 |

No Original text was changed by the protector in this probe. The practical meaning of the comparison is limited by the eight sampled examples and provisional labels. Historical source code filtered a combined archive after loading it. The revised replay uses physically separate Train and Dev inputs, local model weights and the same hash-based two-per-author selection. No fitting or arm selection on Development is part of this reproduction.

**Closed-Test warning:** the earlier replay read an entire representations
cache whose split provenance is not established. Do not open that cache. The
revised runner below recomputes selected representations from verified split
inputs instead. See the [exposure assessment](../../../../docs/test_exposure_assessment.md).

```powershell
$p = 'artifacts/experiments/narrative_semantic_decomposition/advanced'
$derived = '../integration_wt/local/neutralization'
$private = '../oracle_wt/local/human_labeling/replay_split_20261207'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
python "$p/prepare_replay_split.py" --cohort "$derived/cohort_train_dev.csv" --corpus "$derived/corpus_train_dev.jsonl" --out $private
python "$p/llm_historical_replay.py" --train "$private/train.jsonl" --dev "$private/val.jsonl" --manifest "$private/manifest.json" --out "$private/replay_results.json"
```

[Archived aggregate](llm_historical_archive.json)

The earlier CPU replay reproduced Zero-shot and Few-shot exactly but read a
representation cache whose split provenance is not established. At that checkpoint the other three arms retained archived metrics only. The revised runner never opens that
cache: it reconstructs representations solely from selected Dev originals using
the recorded parser version 3.8.0. Equality to historical cached
representations cannot be established without a separately authorized,
split-attested cache. A new run can therefore compare aggregate metrics but
cannot establish exact historical input reproduction for semantic arms. The
output is written after each arm and is explicitly partial until all five
complete. Preparation refuses to overwrite an existing output directory, and
the runner refuses to overwrite results. [Earlier checkpoint](llm_historical_replay_checkpoint.json)

The revised run completed all five arms and matched each archived aggregate
Macro-F1 and accuracy. This is aggregate metric reproduction, not evidence of
identical historical representations or per-source predictions. See the
[fresh replay report](LLM_FRESH_REPLAY_HE.md).
