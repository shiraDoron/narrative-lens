"""Absolute author-cluster intervals and label/author overlap summary."""
from collections import Counter
import gzip
import json
import numpy as np
from repair import HERE, load

out=HERE/'fs209_results'
with gzip.open(out/'predictions.json.gz','rt',encoding='utf-8') as f:
    blocks=json.load(f)
result={}
for name,rows in blocks.items():
    authors=sorted({r['author'] for r in rows})
    seeds=sorted({r['seed'] for r in rows})
    labels=sorted({r['actual'] for r in rows})
    arms=sorted({(r['train'],r['test']) for r in rows})
    counts=np.zeros((len(authors),len(seeds),len(arms),2,2),dtype=int)
    for r in rows:
        counts[authors.index(r['author']),seeds.index(r['seed']),arms.index((r['train'],r['test'])),
               labels.index(r['actual']),labels.index(r['predicted'])]+=1
    w=np.random.default_rng(20261130).multinomial(len(authors),np.full(len(authors),1/len(authors)),size=2000)
    matrix=np.einsum('da,askij->dskij',w,counts)
    den=matrix.sum(-1)+matrix.sum(-2)
    f=np.divide(2*np.diagonal(matrix,axis1=-2,axis2=-1),den,
                out=np.zeros_like(den,dtype=float),where=den>0).mean(axis=(1,3))
    result[name]={ '/'.join(a):np.quantile(f[:,i],[.025,.975]).tolist() for i,a in enumerate(arms)}
rows,_=load()
label_structure={}
for split in ('train','val','test'):
    sub=[r for r in rows if r['split']==split]
    groups={a:Counter(r['label'] for r in sub if r['author']==a) for a in sorted({r['author'] for r in sub})}
    label_structure[split]=dict(single_label_authors=sum(len(k)==1 for k in groups.values()),by_author=groups)
(out/'absolute_ci.json').write_text(json.dumps(dict(intervals=result,label_structure=label_structure),indent=2),encoding='utf-8')
for k,v in result.items():
    print(k,{a:[round(n,3) for n in z] for a,z in v.items() if 'Majority' not in a})
print({k:v['single_label_authors'] for k,v in label_structure.items()})
