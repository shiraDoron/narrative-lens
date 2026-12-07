# Historical Fixed Template repair archive

The existing directory inventory is `artifact-fixed_template_repair_20261130`.
The separately recorded four-source direct rewrite pilot is
`fixed-direct-pilot-local`; its historical design is in
[DIRECT_PROTOCOL.md](DIRECT_PROTOCOL.md). The archived scripts cover the
repair comparison, numeric diagnostics, direct AI audit and automated probes.
Original scripts are preserved unchanged, including those with executable
module-level statements.

Do not import or run these scripts under the closed-Test rule:
`repair.load_repaired()` loads the combined historical data before selecting
Train, and source/prediction/review inputs are not published. The direct
axis-audit script and 20-source review script remain local because they embed
case-specific source-derived material. No historical experiment was rerun,
and AI or automated assessments are not human validation.

The preserved `fs209_*` files explicitly process historical Test records;
`fs209_sources.py` prints their source text. They are archived for provenance,
not authorized for execution. `fs_dev_historical.py` also depends on the
unpublished `fs_dev_evaluate.py`, which contains source-derived quotations.
The Few-Shot development and 209-source freeze protocols are historical
records, not instructions to reopen evaluation data.
