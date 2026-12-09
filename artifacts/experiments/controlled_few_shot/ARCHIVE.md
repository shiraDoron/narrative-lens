# Controlled Few-Shot: archived scripts

Experiment ID: `controlled-few-shot-local-20261130`. `profile_run.py` computes
the historical surface-feature profile, author-grouped ablation and
permutation diagnostics. `pilot.py` evaluates the recorded eight-source
pilot, uses local rewrites and writes private blind review inputs and keys.
The protocol (historical document absent from public checkout) records the historical design. These files are
preserved unchanged from the local snapshot; no experiment was rerun.

**Do not run under the closed-Test rule:** `profile_run.py` imports
`load_repaired`, which calls historical loaders that read combined corpora
before filtering. The local rewrites, feature caches, review packets and keys
are private, and not all historical dependencies are published here.
The local report contains source-derived excerpts and remains private pending
distribution-rights review. The independently reviewed pilot outcomes and
limitations are summarized in [final status](../../../FINAL_RESEARCH_STATUS_HE.md).
These scripts and their output do not establish human validation.
