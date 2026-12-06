"""Measure block mass under shared L2 normalization and paired AUC uncertainty."""
import json,sys
from pathlib import Path
import numpy as np
from scipy.sparse import hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import roc_auc_score

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from semantic import OLD,load,serialize
reps={r['text']:r['representation'] for r in map(json.loads,(HERE.parent/'local'/'representations.jsonl').read_text(encoding='utf-8').splitlines())}
rows=[r for r in map(json.loads,(OLD/'fs209_results'/'corpus.jsonl').read_text(encoding='utf-8').splitlines()) if r['split'] in ('train','val')]
train=[r['rewrite'] for r in rows if r['split']=='train']
dev=[r['rewrite'] for r in rows if r['split']=='val']
vec=lambda: TfidfVectorizer(ngram_range=(1,2),sublinear_tf=True,norm=None)
plain=vec().fit(train); structured=vec().fit([serialize(reps[t]) for t in train])
x=plain.transform(dev); s=structured.transform([serialize(reps[t]) for t in dev])
a=np.asarray(x.multiply(x).sum(axis=1)).ravel(); b=np.asarray(s.multiply(s).sum(axis=1)).ravel()
share=b/(a+b)
cases=json.loads((HERE/'local'/'gain_cases.json').read_text())
authors=sorted({r['author'] for r in cases})
chunks=[[i for i,r in enumerate(cases) if r['author']==a] for a in authors]
rng=np.random.default_rng(761)
g=[]
y=np.array([r['label']=='Right-wing' for r in cases]); p=np.array([[r['few'],r['semantic']] for r in cases])
for _ in range(2000):
    ii=np.concatenate([chunks[k] for k in rng.integers(len(chunks),size=len(chunks))])
    if len(set(y[ii]))>1:
        g.append(roc_auc_score(y[ii],p[ii,1])-roc_auc_score(y[ii],p[ii,0]))
out=dict(semantic_share_of_squared_joint_norm=dict(mean=float(share.mean()),quantiles=np.quantile(share,[.1,.5,.9]).tolist()),
         channel_vocab={'lexical':len(plain.vocabulary_),'semantic':len(structured.vocabulary_)},
         auc_delta_ci=np.quantile(g,[.025,.975]).tolist(),bootstrap_valid=len(g))
(HERE/'block_mass.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
print(out)
