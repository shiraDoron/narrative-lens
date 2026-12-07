"""Paired author-cluster uncertainty for the fixed semantic comparison."""
from collections import Counter
import json
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
raw=json.loads((HERE/'local'/'semantic_predictions.json').read_text())
keys=['Original','FewShot','Semantic','Original+Semantic','FewShot+Semantic']
labels=['Left-wing','Right-wing']
summary={}
for split in ('train_loao','development'):
    authors=sorted({r['author'] for r in raw[f'{split}/Original']})
    z=np.zeros((len(authors),len(keys),2,2),dtype=int)
    for j,k in enumerate(keys):
        for r in raw[f'{split}/{k}']:
            z[authors.index(r['author']),j,labels.index(r['label']),labels.index(r['pred'])]+=1
    weights=np.random.default_rng(1206).multinomial(len(authors),np.full(len(authors),1/len(authors)),size=2000)
    a=np.einsum('da,abij->dbij',weights,z)
    den=a.sum(-1)+a.sum(-2)
    values=np.divide(2*np.diagonal(a,axis1=-2,axis2=-1),den,
        out=np.zeros_like(den,dtype=float),where=den>0).mean(axis=-1)
    summary[split]={k:dict(vs_original=np.quantile(values[:,i]-values[:,0],[.025,.975]).tolist(),
                              vs_fewshot=np.quantile(values[:,i]-values[:,1],[.025,.975]).tolist())
                    for i,k in enumerate(keys)}
(HERE/'semantic_intervals.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
