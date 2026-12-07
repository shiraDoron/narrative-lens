from fs_dev_evaluate import DEV
from repair import HERE,load_repaired
from evaluate_targets import feature_set
from run import load_features
import csv,json
m=json.loads((HERE/'direct20_source_map.json').read_text())
reverse={m[p]:p for p in DEV}
with (HERE/'target_rewrites.tsv').open(encoding='utf-8-sig',newline='') as f:
    prior={p:s for p,a,s in csv.reader(f,delimiter='\t') if a=='FewShot'}
rows,_=load_repaired()
scope=[r for r in rows if r['id'] in reverse]
for r in scope:
    r['text']['HistoricalA3']=prior[reverse[r['id']]]
feature,_=load_features()
out={}
for kind in ('full','author_phrase','ngram'):
    out[kind]=feature_set(scope,rows,kind,feature,arms=('Original','HistoricalA3'),minimum=3)[0]
(HERE/'fs_dev_historical_comparison.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
print(json.dumps(out))
