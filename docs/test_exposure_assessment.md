# Final Test exposure assessment

The initial assessment used existing code, a local preparation manifest, and
published run documentation, without opening Test records. Subsequent
historical-report review revealed the additional exposure below.

## What is established

- The existing local `integration_wt/local/neutralization/manifest.json`
  reports 96 Train and 43 validation corpus records retained, and **70 Test
  records dropped**. It records 148 cohort rows retained and 70 dropped.
- The [preparation implementation](../src/neutralization/data/prepare.py)
  opens the combined corpus and parses every nonempty JSON line before checking
  its split. It also reads each combined cohort row and hashes the entire
  source corpus. Its docstring explicitly states that Test records are read
  and discarded. The manifest is consistent with that code having processed
  the 70 Test records. This is data access, even if those records were dropped.
- This establishes neither that a person saw the 70 records nor that they were
  used in fitting, prompts, metrics, or tuning. Those questions require a
  separately authorized audit of provenance and execution; do not infer either
  outcome from the preparation manifest.
- The [Fixed Template report](../artifacts/experiments/narrative_semantic_decomposition/advanced/FIXED_TEMPLATE_REVIEW.md)
  separately discloses an initial mixed extraction archive streamed outside
  the approved split. The final workflow was regenerated from prefiltered
  inputs. The surviving report does not establish whether that earlier
  extraction archive contained final Test records or how many.
- A local historical AI-audit report
  (`final_project/artifacts/experiments/independent_evaluation/FS209_H113_RESULTS_HE.md`)
  states that an AI reviewer assessed 113 blinded rewrite pairs, subsequently
  mapped to 43 Validation and 70 historical Test pairs. This is report-level
  evidence of historical Test use for AI preservation assessment, not proof
  of human review or model training. The underlying pairs, decisions and
  split key were not reopened to verify the report.
- During the current document review the assistant read that report, which
  contains short quoted fragments from two of the mixed 113 pairs. The report
  does not identify their individual splits; current exposure to Test text
  therefore cannot be excluded. No Test corpus or review key was opened for
  this document review. The case-level report remains local because its text
  distribution rights are unverified.
- The historical [semantic generator](../artifacts/experiments/narrative_semantic_decomposition/semantic.py)
  reads its full corpus before discarding Test and can reuse an existing
  representations cache. The [LLM replay](../artifacts/experiments/narrative_semantic_decomposition/advanced/llm_historical_replay.py)
  reads the entire representations file. A prefiltered cohort and corpus do
  **not** by themselves establish that the representations file is Test-free.
  The partial replay checkpoint records its fingerprint, not per-split
  provenance. Do not rerun it under the closed-Test rule until the complete
  representations input is independently attested to be Train/Dev-only.

The [partial checkpoint](../artifacts/experiments/narrative_semantic_decomposition/advanced/llm_historical_replay_checkpoint.json)
preserves two observed aggregate results, not a resumable inference state.
The runner computes all five arms and writes its results only after the loop;
its in-memory cache does not survive interruption. The other three arms remain
unreproduced. A future authorized continuation needs a verified physically
separate representation input and either a complete rerun or a separately
reviewed resumable runner; neither was executed in this closure round.

## Proposed independent final holdout — not executed

1. Freeze the research question, model, preprocessing, selection criteria,
   metrics and analysis plan before any final-holdout access. Record versions
   and obtain the supervisor's approval.
2. An independent custodian collects a new, rights-cleared cohort with authors
   and events disjoint from all known development data, using a documented
   time and source window. Use a protected, custodian-controlled de-duplication
   procedure against prior datasets; no old or new holdout content is supplied
   to developers or models during design. Document unavoidable overlaps.
3. Obtain independent blinded human labels and adjudicate disagreements under a
   prespecified protocol. Record exclusions and denominators without revealing
   holdout examples to the research team.
4. Store the new holdout and key under separate access controls with an
   immutable manifest. A custodian performs one prespecified evaluation only
   after the freeze; no model, prompt or threshold changes based on its results.
5. Report uncertainty, author/event independence, label provenance and any
   deviations. A new collection is not automatically independent or unbiased;
   verify these properties before claiming a confirmatory result.
