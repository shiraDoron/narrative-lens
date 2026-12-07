# Fixed Template historical archive

Experiment ID: `artifact-fixed_template_20261130`. This directory preserves
the extraction, evaluation, quality audit and plotting scripts from the
historical Fixed Template study. `llama_extract.py` records the model revision,
schema and extraction prompt. `audit_qc.py` records the Train sample selection
and automated preservation screen; `plot.py` plots reported aggregates.

The local historical report records a fixed sample of 18 Train sources: none
of the Soft, Strict or Ultra variants passed the full automated preservation
screen. That screen is not human validation and failure does not establish that
every narrative changed. The historical report describes both loss of
information and improved classification, which are distinct outcomes; the
classification gain does not establish semantic preservation or its cause.
Compare the separately scoped `fixed-template-structure-v1` study and later
AI-only reviews for further evidence.

**Do not run the archived scripts under the closed-Test rule.** The historical
extractor loads a mixed corpus before applying its Train limit and its default
also processes Test. The original report remains local because it contains
individual source identifiers and case-level descriptions with distribution
rights unverified. Full source data, extractions, predictions and review
packets are not included. No experiment was rerun for this archive.
