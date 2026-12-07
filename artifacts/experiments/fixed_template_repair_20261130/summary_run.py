import json
from statistics import mean
from pathlib import Path
import repair
p=Path(__file__).parent
d=json.loads((p/'results.json').read_text())
for a in repair.ARMS:
 k=f'{a}/{a}'
 print(a,*[round(d[t]['metrics'][k]['macro_f1_mean'],3) for t in ('text','style','structure')],round(mean(x['accuracy'] for x in d['author'][k]),3),round(d['convergence'][a]['between'],3),d['text']['paired_cluster_ci'].get(k))
print('majority',d['text']['metrics']['Majority/Original']['macro_f1_mean'])
print('missing',d['missing']['metrics']['Missing/Missing']['macro_f1_mean'])
for k in ('Fields/Fields','Topic/Topic','Missing/Missing'):
 print(k,mean(x['accuracy'] for x in d['author'][k]))
for k,v in json.loads((p/'field_author.json').read_text()).items():
 print(k,mean(x['accuracy'] for x in v))
print('coverage',d['coverage'],d['units'],d['source_recovery'],d['exact_lexical_copy'])
rows,_=repair.load()
sources=json.loads((p/'new_test_candidates.json').read_text(encoding='utf-8-sig'))['candidates']
print('new_byline_overlaps',set(r['author'] for r in rows)&set(r['author'] for r in sources))
print('new_url_overlaps',set(r['group'].casefold() for r in rows)&set(r['url'].casefold() for r in sources))
