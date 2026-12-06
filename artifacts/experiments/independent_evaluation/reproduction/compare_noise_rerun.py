"""Compare a fresh noise.py rerun against the original local output (read-only on both)."""
import hashlib
import json
from pathlib import Path

EXP = Path(__file__).resolve().parents[2]
ORIG = EXP / 'narrative_aware_noise' / 'local' / 'noise'
NEW = EXP / 'narrative_aware_noise' / 'local' / 'noise_repro_check'
OUT = Path(__file__).resolve().parent / 'noise_rerun_comparison.json'


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def flat(obj, prefix=''):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from flat(v, f'{prefix}/{k}')
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from flat(v, f'{prefix}[{i}]')
    else:
        yield prefix, obj


report = {'files': {}, 'results_json_mismatches': [], 'n_values_compared': 0}
for name in ['results.json', 'train_loao_predictions.json', 'development_predictions.json']:
    a, b = ORIG / name, NEW / name
    report['files'][name] = {'identical_bytes': sha(a) == sha(b) if a.exists() and b.exists() else None}

ra = json.loads((ORIG / 'results.json').read_text(encoding='utf-8'))
rb = json.loads((NEW / 'results.json').read_text(encoding='utf-8'))
fa, fb = dict(flat(ra)), dict(flat(rb))
report['n_values_compared'] = len(fa)
report['keys_only_in_original'] = sorted(set(fa) - set(fb))[:20]
report['keys_only_in_rerun'] = sorted(set(fb) - set(fa))[:20]
for k in sorted(set(fa) & set(fb)):
    va, vb = fa[k], fb[k]
    if isinstance(va, float) and isinstance(vb, float):
        if abs(va - vb) > 1e-12:
            report['results_json_mismatches'].append([k, va, vb])
    elif va != vb:
        report['results_json_mismatches'].append([k, va, vb])
report['n_mismatches'] = len(report['results_json_mismatches'])
report['results_json_mismatches'] = report['results_json_mismatches'][:30]
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps({k: report[k] for k in ['files', 'n_values_compared', 'n_mismatches']}, indent=2))
print('sample mismatches:', report['results_json_mismatches'][:5])
