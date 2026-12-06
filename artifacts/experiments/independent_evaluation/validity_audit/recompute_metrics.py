"""Recompute classification metrics from raw prediction files and compare them with reported aggregates.

Reads only prediction files and aggregate JSON; does not open any Test data.
"""
import json
from collections import Counter
from pathlib import Path

from sklearn.metrics import accuracy_score, f1_score

EXP = Path(__file__).resolve().parents[2]
NN = EXP / 'narrative_aware_noise' / 'local'
NNA = EXP / 'narrative_aware_noise'
OUT = Path(__file__).resolve().parent
LABELS = ['Left-wing', 'Right-wing']


def metrics(rows):
    y = [r['truth'] for r in rows]
    p = [r['prediction'] for r in rows]
    return dict(n=len(y), macro_f1=round(f1_score(y, p, average='macro', labels=LABELS), 3),
                accuracy=round(accuracy_score(y, p), 3))


dev = json.loads((NN / 'noise' / 'development_predictions.json').read_text(encoding='utf-8'))
loao = json.loads((NN / 'noise' / 'train_loao_predictions.json').read_text(encoding='utf-8'))
res = json.loads((NN / 'noise' / 'results.json').read_text(encoding='utf-8'))
agg = json.loads((NNA / 'deep_aggregate.json').read_text(encoding='utf-8'))

report = {'development_recomputed': {}, 'development_reported': {}, 'loao_recomputed': {}, 'loao_reported': {}}
for arm, rows in dev.items():
    report['development_recomputed'][arm] = metrics(rows)
    report['development_reported'][arm] = res['cohort']['development'][arm]['macro_f1'], res['cohort']['development'][arm]['accuracy']

# LOAO: compare pooled predictions with the reported pooled metrics
for arm, rows in loao.items():
    report['loao_recomputed'][arm] = metrics(rows)
    report['loao_reported'][arm] = res['cohort']['train_loao'][arm]['macro_f1'], res['cohort']['train_loao'][arm]['accuracy']

# Original vs FewShot transitions on Development (same frozen Original model)
base = {r['id']: r for r in dev['Original']}
fewshot = {r['id']: r for r in dev['FewShot']}
fixed = [i for i in base if base[i]['prediction'] != base[i]['truth'] and fewshot[i]['prediction'] == fewshot[i]['truth']]
harmed = [i for i in base if base[i]['prediction'] == base[i]['truth'] and fewshot[i]['prediction'] != fewshot[i]['truth']]
report['original_errors_dev'] = sum(r['prediction'] != r['truth'] for r in dev['Original'])
report['dev_original_error_ids'] = [i for i in base if base[i]['prediction'] != base[i]['truth']]
report['fewshot_fixed_vs_original'] = fixed
report['fewshot_harmed_vs_original'] = harmed

# Reported scenario table from deep_aggregate (seed 42 = SEEDS[0]?)
report['deep_seed_scores_keys'] = list(agg['seed_scores'].keys())
report['deep_seed_scores_first_seed'] = {k: v for k, v in list(agg['seed_scores'].values())[0].items()}
report['deep_transitions'] = agg['transitions']
report['deep_baseline_errors'] = agg['baseline_errors']

# Authors and labels
train = [r for r in loao['Original']]
dev_authors = Counter((r['author'], r['truth']) for r in dev['Original'])
report['dev_author_label_counts'] = {f'{a}|{l}': n for (a, l), n in sorted(dev_authors.items())}
report['dev_authors'] = sorted({a for a, _ in dev_authors})
report['loao_authors'] = sorted({r['author'] for r in loao['Original']})
report['author_overlap_train_dev'] = sorted(set(report['loao_authors']) & set(report['dev_authors']))

(OUT / 'recomputed_metrics.json').write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
print(json.dumps({k: report[k] for k in ['development_recomputed', 'development_reported', 'loao_recomputed', 'loao_reported']}, indent=1, ensure_ascii=False))
print('original errors dev:', report['original_errors_dev'], report['dev_original_error_ids'])
print('fewshot fixed:', fixed, 'harmed:', harmed)
print('dev authors:', report['dev_authors'])
print('loao authors count:', len(report['loao_authors']), 'overlap:', report['author_overlap_train_dev'])
print('deep baseline errors:', agg['baseline_errors'], 'transitions:', agg['transitions'])
