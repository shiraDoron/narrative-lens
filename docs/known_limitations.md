# Known limitations

- The repository is public. Raw dataset paths and review/key-named files are
  already tracked in existing history. Their publication rights and content
  were not established by this path-only audit. Review rights before further
  publication; see the [privacy assessment](privacy_rights_assessment.md).
- Test-named local paths were not opened or hashed. Historical loaders can read
  combined Train/Dev/Test inputs before filtering; do not run them under a
  closed-Test protocol. The preparation manifest records 70 Test corpus records
  read and discarded; whether they entered a model is not established. An
  initial Fixed Template development pass streamed a
  mixed archive outside Train/Dev; whether it included final Test is unverified.
  Final outputs were regenerated from prefiltered files. The historical LLM
  replay also reads a complete representations file whose split provenance is
  not established. See [assessment](test_exposure_assessment.md).
- The 243 registry entries include 210 unverified archive/notebook-level
  records. They do not prove complete run-level coverage or reproducibility.
- Most historical political labels are provisional. AI labels, AI agreement,
  automated NLI/guard checks and self-review are not human validation.
- Evidence spans do not link each Fixed Template field to a supported source
  claim, so they cannot distinguish real field presence from extractor
  interpretation on their own. A later eight-source AI pair/field audit is
  exploratory and partially exposed, not human adjudication.
- Small author counts, overlapping folds, topic/author/label confounding,
  prior Development exposure and inconsistent pooling estimands limit inference.
  Semantic preservation is not equivalent to improved classification.
- Local inventory manifests record snapshots rather than publication clearance.
  Private inputs and model artifacts are required for many reproductions.
