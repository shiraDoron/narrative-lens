# Integration checks — 2026-12-07

These are checks of the integrated working tree, not certification of every
historical experiment or its data permissions. No final Test dataset was
opened. Synthetic tests include mock records named Test, not real Test data.

| Check | Result | Scope |
| --- | --- | --- |
| Existing `tests/` plus V2 evidence tests | 112 passed, 4 subtests passed | Offline; synthetic fixtures and config files; Python 3.11 |
| New local-inventory regression | 1 passed | Synthetic temporary Git repository |
| Core imports | Passed | `neutralization` loader, V3, semantic mask, structural module and `narrative_lens.config`; `PYTHONPATH=src` |
| Ruff | Passed | Changed indexing/inventory scripts, inventory test and archived LLM script |
| Structural manifests | 28 checks passed | Four manifests; normalized code hashes and metric path existence, not private-data hashes |
| Experiment registry | 225 distinct IDs; 0 missing local code paths | 198 records explicitly unverified |
| Metric registry | 3,164 entries; 5 new entries match aggregate sources | Schema and new records checked; not a full numerical audit |
| Research branch ancestry | 8 named/remote histories present | Local Git ancestry, not content-rights approval |
| Research tags | 17 representative artifact paths present | One representative artifact per annotated tag; not full reproduction |
| Raw data and review-key history | Paths found in public history | Content/rights not verified; main merge blocked |
| Historical Test access | Unsafe historical loaders identified | No complete loader audit; no full experiment replay |

Commands run from the integration worktree:

```powershell
$env:PYTHONPATH = (Join-Path (Get-Location) 'src')
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
python -m pytest -q tests artifacts\experiments\narrative_semantic_decomposition\advanced\test_evidence.py
python -m pytest -q tests\test_inventory_local.py
python -m ruff check experiments\evaluation_repro\inventory_local.py experiments\evaluation_repro\build_registry.py experiments\evaluation_repro\publish_metrics.py tests\test_inventory_local.py artifacts\experiments\narrative_semantic_decomposition\advanced\llm.py
```

The first command preceded addition of `test_inventory_local.py`; its result
was then verified separately. Full reproduction was not attempted because
historical scripts can read combined Test inputs and private inputs are not
present in this worktree. Model weights and data were not downloaded.
