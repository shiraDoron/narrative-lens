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
