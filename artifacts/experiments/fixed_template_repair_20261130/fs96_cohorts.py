"""Compare convergence on the reviewed 20 and the 76 newly rewritten sources."""
import json

from evaluate_targets import feature_set
from repair import HERE, load_repaired
from run import load_features

records={r['source_id']:r for r in map(json.loads,(HERE/'fs96_rewrites.jsonl').read_text(encoding='utf-8').splitlines())}
train,_=load_repaired()
for r in train:
    r['text']['FewShot']=records[r['id']]['rewrite']
feature,_=load_features()
out={}
for name,existing in (('previous20',True),('new76',False)):
    rows=[r for r in train if records[r['id']]['existing']==existing]
    out[name]={kind:feature_set(rows,train,kind,feature,arms=('Original','FewShot'),
                                minimum=max(3,len(rows)//4))[0]
               for kind in ('full','author_phrase','ngram')}
(HERE/'fs96_cohort_comparison.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
print(json.dumps(out))
