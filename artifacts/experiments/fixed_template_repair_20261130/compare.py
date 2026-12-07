"""Matched cluster bootstrap against the historical Soft comparator."""
from collections import defaultdict
import gzip
import json
from pathlib import Path

import numpy as np

HERE=Path(__file__).resolve().parent
with gzip.open(HERE/'predictions.json.gz','rt',encoding='utf-8') as f:
    trace=json.load(f)
r=trace['/text']
authors=sorted({x['author'] for x in r})
arms=['Original','Soft','SoftRevised']
seeds=sorted({x['seed'] for x in r})
label=['Left-wing','Right-wing']
counts=np.zeros((len(authors),len(arms),len(seeds),2,2),dtype=np.int32)
for row in r:
    a=row['train']
    if a==row['test'] and a in arms:
        counts[authors.index(row['author']),arms.index(a),seeds.index(row['seed']),
               label.index(row['actual']),label.index(row['predicted'])]+=1
w=np.random.default_rng(20261130).multinomial(len(authors),np.full(len(authors),1/len(authors)),2000)
pooled=np.einsum('da,abskl->dbskl',w,counts)
d=pooled.sum(-2)+pooled.sum(-1)
f=np.divide(2*np.diagonal(pooled,axis1=-2,axis2=-1),d,out=np.zeros_like(d,dtype=float),where=d>0).mean(axis=(2,3))
q=np.quantile(f[:,2]-f[:,1],[.025,.975]).tolist()
(HERE/'revised_vs_soft_ci.json').write_text(json.dumps(q)+'\n')
print(q)
