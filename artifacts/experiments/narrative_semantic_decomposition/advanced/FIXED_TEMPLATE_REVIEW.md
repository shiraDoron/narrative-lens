# Fixed Template preservation and field support

The supplied Train/Dev exports had the expected column order, unique keys, nonempty variants, and exact Original matches to the sanitized cohort & corpus. The split was checked for every key. The resulting local workbook contains 96 Train sources and 43 Dev sources, with a separate row per Soft and Ultra rendering. The sheet keeps human review cells editable and reports AI labels separately.

The completed workflow only opens the prefiltered CSV exports and the sanitized Train/Dev handoff. It recovers the 13 displayed field values from Ultra and verifies their section and header boundaries. During initial development a mixed historical extraction archive was streamed, including records outside the approved split. The initial code filtered by Train/Dev IDs before using values or sending prompts. Final results and the workbook were regenerated from the supplied prefiltered inputs with the archive removed from the workflow.

## Review layers

| Experiment | Coverage | Output |
| --- | --- | --- |
| EXP-FIXED-EVIDENCE-002 | 139 sources × 13 fields | Empty, literal candidate with offsets, or needs review. Exact lexical matches are pointers for review. |
| EXP-FIXED-PAIR-002 | Four Train and four Dev sources, two variants each | Local Qwen2.5-3B comparisons on the nine dimensions, plus one sentence pointer per field where supplied. The model and decoding configuration are frozen. |
| EXP-FIXED-CODEX-003 | Same eight sources, both variants | Separate Codex AI reading of the nine axes and all present field values. Each supported, partial, or challenged value links to cited source context with zero-based half-open offsets when available. |

The sample was drawn by a split-local source-ID hash before reading its predictions. No classifier outputs entered the review or determined its decisions. Familiar texts from earlier sessions make blinding partial. Common role and content changes were reducing an author claim to group sentiment, changing a reported belief to fact, broadening responsibility, and losing written-out quantities or modal qualifications. Both renderings shared the same material judgments for the eight texts in this sample. This does not establish that different renderers always preserve meaning equally.

The literal check covered all 1,807 source-field cells. It found 567 empty values, 149 literal source candidates and 1,091 values awaiting semantic review. On the eight-source qualitative sample, 35 filled fields were supported, 24 partly supported, six unsupported or assigned the wrong role, and one unclear. The two AI reviews agreed on 72/144 axis judgments. Unfilled fields and values lacking a literal match remain distinct. Absence of a literal match does not establish lack of semantic support. The workbook contains 278 pair rows. Sixteen pair rows have a qualitative AI review. The other 262 carry scope/status and automated number cues. The local model's output is exploratory. It gave identical Soft and Ultra axis vectors on this sample and showed disagreements with the separate qualitative review, including failure to flag written-out quantity omissions. The qualitative decisions are also AI proposals.

Local Qwen and full cue metrics (artifact not distributed with public repo) · [Qualitative AI aggregates](fixed_codex_results.json) · Manifest (artifact not distributed with public repo)

## Reproduce

The authenticated private inputs and original workbook remain in sibling worktrees. Keep the output, blinded-ID key, matrix and per-source decisions under ignored `oracle_wt/local/human_labeling`. The workbook links field rows to the same blinded base ID as each paired Soft/Ultra row.

```powershell
$p = 'artifacts/experiments/narrative_semantic_decomposition/advanced'
$export = '../evaluation-repro-wt/local/structural_shortcut'
$derived = '../integration_wt/local/neutralization'
$runtime = '../final_project/artifacts/experiments'
$private = '../oracle_wt/local/human_labeling'
$inputs = @('--train', "$export/model2_original_soft_ultra_train.csv", '--dev', "$export/model2_original_soft_ultra_dev.csv", '--cohort', "$derived/cohort_train_dev.csv", '--corpus', "$derived/corpus_train_dev.jsonl", '--private', $private)
python "$p/fixed_template_review.py" @inputs --server "$runtime/author_style_controlled_20261026/runtime_llama/llama-server.exe" --model "$runtime/verified_human_style_followup_20261026/runtime/qwen2.5-3b-instruct-q4_k_m.gguf" --out "$p/fixed_template_review_results.json"
python "$p/fixed_workbook_data.py" @inputs --out "$p/fixed_codex_results.json"
python -m pytest -q "$p/test_fixed_template_review.py" "$p/test_evidence.py"
```

Copy `fixed_workbook.mjs` into the ignored worksheet runtime directory beside a junction to the bundled `node_modules`. Run it with the original AI workbook, `fixed_workbook_matrix.json`, a new output path, and the preview directory. Apply the spreadsheet calculation settings and run `verify_fixed_workbook.py --source <original> --output <saved> --matrix <matrix>`. The verifier checks row matrices, formulas and historical annotation values, freeze panes and validation counts. The independent verifier reads the workbook and never saves it.

The qualitative AI procedure is to independently compare each rendering to Original across the nine requested dimensions, check speaker, stance, polarity, modality and scope for every populated value, then attach offsets of source units and report unsupported, partial or unresolved cases. Freeze decisions and source order before reading any diagnostics from the classifier. The local qualitative decision file and exact source-unit references are hashed in the outputs.
