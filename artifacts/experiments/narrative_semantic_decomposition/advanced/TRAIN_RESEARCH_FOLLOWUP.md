# Train follow-up: V2 gate and direct Fixed Template review

## EXP-SEM-V2-TRAIN-GATE-005

The previously fingerprinted, physically separate 96-source Train Original
export was evaluated without labels or classifier predictions. V2 generated
**zero** candidate spans and abstained on all 96 sources. Its protected region
covered all 5,893 word tokens. The separate score-1 whole-source probe was
blocked in all 96 cases. No proposed wrapper reached the score gate, so the
observed lack of edits cannot be attributed to the 0.85 threshold. The gate
rejection counts for actual wrapper candidates are zero because there were no
such candidates, not because other potential interventions were assessed.

The absence of wrapper candidates is consistent with the earlier zero-edit
Development result, but this Train analysis does not diagnose the Dev inputs
directly. V2 only recognizes one narrow class of beginning-of-text wrapper
and protects everything else; broad protection and lack of an independent
noise-candidate generator are design limitations, not evidence that no safe
intervention exists. Valid bounds were verified for the spans generated on
Train and the synthetic tests include a permitted wrapper. This does not rule
out all offset bugs or establish semantic support for the protection.
There were no real edits to compare with a matched random removal, so no
selectivity or classifier improvement is claimed.

```powershell
$p = 'artifacts\experiments\narrative_semantic_decomposition\advanced'
python "$p\protector_train_diagnostic.py" --train-export '..\evaluation-repro-wt\local\structural_shortcut\model2_original_soft_ultra_train.csv' --out "$p\protector_train_diagnostic_results.json"
python -m pytest -q "$p\test_protector_train_diagnostic.py" "$p\test_evidence.py"
```

The JSON contains aggregate counts and the source export checksum, not source
text, identities or per-source output.

## EXP-FIXED-CODEX-TRAIN-004

A direct AI review (not human validation) independently assessed the next
three previously unreviewed Train sources in the frozen `EXP-FIXED-PAIR-002`
hash order: ranks five through seven after the earlier four Train sources.
Both Soft and Ultra were reviewed on claims, numbers, stance, attribution,
responsibility, negation, modality, intensity and causality; all 39 field
cells were assessed, including empty fields.
Classifier predictions were not displayed. Familiarity with prior research
limits blinding.

In the first case both renderings omit a concrete example, a quantity and a
qualifier; a field gives an inferred motivation as cause. In the second, a
question about a possible motive is transformed into an asserted conclusion.
In the third, a claimed allocation becomes an asserted aim and a numerical
proportion is omitted. Some other fields have direct, partial or uncertain
support, or are empty. These observations concern three sources and do not
estimate population rates. Exact quotations, offsets,
field-level decisions and the separate workbook copy remain local under
`oracle_wt/local/human_labeling/`. The source workbook was not overwritten.
Together with the earlier review, seven Train and four Development sources have
received qualitative AI review; the approaches and axes differ, so their
judgments should not be pooled without reconciliation.

## Remaining work

The current V2 wrapper gate cannot justify a combined representation or
matched random-edit comparison on this Train set. The 96-source result does
not prove that all structural signal is noise, that extraction is unbiased,
or that a structured representation preserves narrative. A combined method
and its linear/LLM evaluation remain untested. The historical LLM replay
still requires physically separated, independently attested representation
inputs: the existing representation cache has unverified split provenance and
must not be opened for this purpose.
