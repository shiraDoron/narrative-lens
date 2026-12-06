"""Author x label crosstab (Train LOAO + Dev) and the six corrected texts with their rewrites (read-only)."""
import json
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXP = HERE.parents[1]
NN = EXP / 'narrative_aware_noise' / 'local' / 'noise'

loao = json.loads((NN / 'train_loao_predictions.json').read_text(encoding='utf-8'))['Original']
dev = json.loads((NN / 'development_predictions.json').read_text(encoding='utf-8'))['Original']
for name, rows in [('train_loao', loao), ('dev', dev)]:
    c = Counter((r['author'], r['truth']) for r in rows)
    print(name)
    for (a, t), n in sorted(c.items()):
        print(f'  {a:20s} {t:10s} {n}')

six = ['creators:416802', 'creators:424723', 'creators:421849', 'creators:120040bca98a', 'creators:a0872e6fc210', 'creators:421538']
corpus = {}
for line in (EXP / 'fixed_template_repair_20261130' / 'fs209_results' / 'corpus.jsonl').read_text(encoding='utf-8').splitlines():
    r = json.loads(line)
    if r['split'] == 'val':
        corpus[r['source_id']] = r
print()
for i in six:
    print('===', i)
    print('REWRITE:', corpus[i]['rewrite'])
    print()
