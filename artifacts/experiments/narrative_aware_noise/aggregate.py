"""Aggregate public, text-free findings and exploratory paired intervals."""
import json
from pathlib import Path
from statistics import mean
import numpy as np

HERE=Path(__file__).resolve().parent
local=HERE/'local'/'noise'
base=json.loads((local/'results.json').read_text())
matched=json.loads((local/'matched_controlled.json').read_text())
result={'corpus_sha256':base['corpus_sha256'],'seeds':base['seeds'],
        'author_probe':{a:mean(v) for a,v in base['author_probe'].items()},
        'cohorts':{}}
for split,metrics in base['cohort'].items():
    traces=json.loads((local/f'{split}_predictions.json').read_text())
    arms=list(traces)
    authors=sorted({r['author'] for r in traces['Original']})
    labels=['Left-wing','Right-wing']
    counts=np.zeros((len(authors),len(arms),2,2),dtype=int)
    for j,a in enumerate(arms):
        for r in traces[a]:
            counts[authors.index(r['author']),j,labels.index(r['truth']),labels.index(r['prediction'])]+=1
    w=np.random.default_rng(602).multinomial(len(authors),np.full(len(authors),1/len(authors)),size=2000)
    bootstrap=np.einsum('da,abij->dbij',w,counts)
    den=bootstrap.sum(-2)+bootstrap.sum(-1)
    f=np.divide(2*np.diagonal(bootstrap,axis1=-2,axis2=-1),den,
                out=np.zeros_like(den,dtype=float),where=den>0).mean(axis=-1)
    result['cohorts'][split]={a:dict(**{k:v for k,v in metrics[a].items() if k not in ('cases','by_author')},
        paired_delta_ci=np.quantile(f[:,j]-f[:,0],[.025,.975]).tolist()) for j,a in enumerate(arms)}
result['matched_controlled']={a:{k:v for k,v in data.items() if k!='cases'} for a,data in matched.items()}
(HERE/'aggregate_results.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
