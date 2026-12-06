"""Baseline summary of the noise-pipeline cohorts (read-only). Writes baseline_summary.json."""
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXP = HERE.parents[1]
RES = EXP / 'narrative_aware_noise' / 'local' / 'noise' / 'results.json'

payload = json.loads(RES.read_text(encoding='utf-8'))
summary = {'results_json_sha256': hashlib.sha256(RES.read_bytes()).hexdigest(), 'cohorts': {}}
for cohort, arms in payload['cohort'].items():
    summary['cohorts'][cohort] = {}
    for arm, v in arms.items():
        summary['cohorts'][cohort][arm] = {
            k: v[k] for k in ('macro_f1', 'accuracy', 'roc_auc', 'n', 'changed', 'fixed', 'broken') if k in v
        }
        summary['cohorts'][cohort][arm]['keys_present'] = sorted(v.keys())[:40]
(HERE / 'baseline_summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
for cohort, arms in summary['cohorts'].items():
    print(cohort)
    for arm, v in arms.items():
        print('  ', arm, {k: v[k] for k in v if k != 'keys_present'})
print('keys:', summary['cohorts']['development']['Original']['keys_present'])
