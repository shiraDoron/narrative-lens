"""Descriptive guard audit for all 43 historical Development rewrites."""
import json,re
from collections import Counter
from semantic import HERE,OLD
w=HERE/'local'
source=[r for r in map(json.loads,(OLD/'fs209_results'/'corpus.jsonl').read_text(encoding='utf-8').splitlines()) if r['split']=='val']
reps={r['text']:r['representation'] for r in map(json.loads,(w/'representations.jsonl').read_text(encoding='utf-8').splitlines())}
NUMBER=re.compile(r'\b\d+(?:[.,]\d+)*\b')
MODAL=re.compile(r'\b(?:may|might|could|perhaps|possibly|probably|apparently|allegedly)\b',re.I)
checks=[]
for r in source:
    a,b=r['source'],r['rewrite']
    x,y=reps[a]['claims'],reps[b]['claims']
    cnt=lambda c:Counter(z['owner_role'] for z in c)
    checks.append(dict(id=r['source_id'],numbers=set(NUMBER.findall(a))==set(NUMBER.findall(b)),
       modal_markers=bool(MODAL.search(a))==bool(MODAL.search(b)),
       same_role_counts=cnt(x)==cnt(y),same_negated_count=sum(z['negated'] for z in x)==sum(z['negated'] for z in y)))
(w/'preservation_guard_cases.json').write_text(json.dumps(checks,indent=2),encoding='utf-8')
out=dict(n=len(checks),flags={k:sum(not r[k] for r in checks) for k in ('numbers','modal_markers','same_role_counts','same_negated_count')})
(HERE/'preservation_guard_aggregate.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
print(out)
