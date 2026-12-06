"""Exactly split the nine logit flips into semantic, lexical and intercept effects."""
from collections import defaultdict
import json,sys
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from semantic import OLD,load,model,serialize
c={r['source_id']:r for r in map(json.loads,(OLD/'fs209_results'/'corpus.jsonl').read_text(encoding='utf-8').splitlines()) if r['split']!='test'}
r={x['text']:x['representation'] for x in map(json.loads,(HERE.parent/'local'/'representations.jsonl').read_text(encoding='utf-8').splitlines())}
fit=[x for x in load()[0] if x['split']=='train']
raw=lambda record:c[record['id']]['rewrite']
hybrid=lambda text:text+' '+serialize(r[text])
y=[x['label'] for x in fit]
a=model('text',7).fit([raw(x) for x in fit],y)
b=model('text',7).fit([hybrid(raw(x)) for x in fit],y)
def parts(clf,text):
    vec,lr=clf.steps[0][1],clf.steps[1][1]
    x=vec.transform([text]).tocoo()
    names=vec.get_feature_names_out()
    return {names[j]:float(lr.coef_[0,j]*v) for j,v in zip(x.col,x.data)},float(lr.intercept_[0])
cases=[]
for case in json.loads((HERE/'local'/'gain_cases.json').read_text()):
    if case['outcome']=='stable':
        continue
    text=c[case['id']]['rewrite']
    base,i=parts(a,text)
    full,j=parts(b,hybrid(text))
    direct=sum(v for k,v in full.items() if all(t.startswith('sem_') for t in k.split()))
    bridge=sum(v for k,v in full.items() if any(t.startswith('sem_') for t in k.split())
                and not all(t.startswith('sem_') for t in k.split()))
    lexical=sum(full.values())-direct-bridge-sum(base.values())
    delta=float(b.decision_function([hybrid(text)])[0]-a.decision_function([text])[0])
    assert np.isclose(direct+bridge+lexical+j-i,delta)
    cases.append(dict(**case,delta=delta,semantic_terms=direct,lexical_reweight=lexical,bridge=bridge,intercept=j-i))
(HERE/'local'/'gain_decomposition.json').write_text(json.dumps(cases,indent=2),encoding='utf-8')
out={}
for status in ('fixed','harmed'):
    block=[r for r in cases if r['outcome']==status]
    out[status]={key:dict(mean_abs=float(np.mean([abs(r[key]) for r in block])),
                   aligned_with_flip=sum(r[key]*r['delta']>0 for r in block))
                 for key in ('semantic_terms','lexical_reweight','bridge','intercept')}
(HERE/'gain_decomposition_summary.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
print(out)
