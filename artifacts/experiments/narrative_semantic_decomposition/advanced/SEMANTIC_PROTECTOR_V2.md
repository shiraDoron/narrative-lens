# Semantic Protector V2 completion

| Component | Implementation and evidence |
| --- | --- |
| V1 selective protector | The oracle branch's historical mask resolves extracted cue strings against the source and protects only the covered tokens. The GPT-6.2 workbook audit measured 51.0% overall token coverage and 53.8% protection of marked narrative tokens. The AI marks are incomplete. |
| V2 evidence adapter | `evidence_v2.py` attaches Unicode character offsets to quotes, reporting cues, explicit author commitments, candidate scope, and literal facets for modality, negation, causality, values, responsibility, state, legitimacy, time and irony. Ambiguous and quoted context stays protected. |
| V2 intervention | Only an isolated publication wrapper can be removed. The candidate's span must be inside the licensed wrapper, disjoint from protected content and score at least 0.85. Otherwise the gate abstains. |
| Software fixes at `a02a38c` | Digit cues now carry exact source offsets. Prefix removal preserves the remaining characters and case exactly. Gate thresholds reject non-finite or out-of-range values. These changes were verified by unit controls. |

## Synthetic controls

`EXP-LLM-PILOT-002` used local Qwen2.5-3B-Instruct Q4_K_M at temperature 0 and seed 20261207. It correctly flagged five altered cases (changed number, omitted year, weakened stance, changed speaker and reversed stance) and accepted the same-meaning paraphrase. A fresh replay on 2026-12-07 matched the archived JSON exactly, including model and server fingerprints. The six cases assess a local AI reviewer and its output contract. They do not measure the accuracy of the rule-based protector on political text. [Results](llm_synthetic_results.json) · [Runner and exact prompt](llm_synthetic_pilot.py)

## Real-text diagnostic

`EXP-SEM-V2-DEV-004` used the frozen, prefiltered Development slice. Earlier and current V2 abstained on all 43 Original texts and all 43 Few-Shot rewrites. Both produced zero edits and identical outputs. The numeric facet found 23 cues in 12 documents in each rendering. A score-1 whole-source candidate was blocked in all 86 examples. No parameter was selected on Development.

On the separate 30-text AI evidence panel, V2 retained every marked narrative and stylistic span. This is broad protection, with no demonstration of selective evidence detection or useful removal on the Dev texts. The archive’s V1 selective mask and V2 gate have different operating targets and coverage. Neither finding establishes human-verified accuracy or an improvement in classification. [Dev and evidence metrics](protector_dev_results.json)

## Reproduce

Run from the semantic follow-up worktree. The original workbook must have passed the oracle branch's reconciliation. The local executable and pinned GGUF are under the research runtime directories in the shared checkout.

```powershell
$p = 'artifacts/experiments/narrative_semantic_decomposition/advanced'
$private = '../oracle_wt/local/human_labeling'
$runtime = '../final_project/artifacts/experiments'
git show "ce50eeb:$p/evidence_v2.py" | Set-Content -Encoding utf8 "$private/evidence_v2_ce50eeb.py"
python "$p/protector_dev_pilot.py" --baseline "$private/evidence_v2_ce50eeb.py" --corpus ../integration_wt/local/neutralization/corpus_train_dev.jsonl --workbook "$private/human_labeling_AI_review.xlsx" --verification ../oracle_wt/results/workbook_reconciliation.json --out "$p/protector_dev_results.json"
python "$p/llm_synthetic_pilot.py" --server "$runtime/author_style_controlled_20261026/runtime_llama/llama-server.exe" --model "$runtime/verified_human_style_followup_20261026/runtime/qwen2.5-3b-instruct-q4_k_m.gguf" --output "$private/llm_synthetic_replay_new.json"
python -m pytest -q "$p/test_evidence.py"
```
