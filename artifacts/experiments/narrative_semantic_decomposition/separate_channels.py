"""Sensitivity: keep the lexical and structural TF-IDF channels separate."""
import json
import numpy as np
from scipy.sparse import hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from semantic import HERE,OLD,SEEDS,load,serialize,scores

def run():
    corpus={r['source_id']:r for r in map(json.loads,(OLD/'fs209_results'/'corpus.jsonl').read_text(encoding='utf-8').splitlines()) if r['split']!='test'}
    reps={r['text']:r['representation'] for r in map(json.loads,(HERE/'local'/'representations.jsonl').read_text(encoding='utf-8').splitlines())}
    rows=[r for r in load()[0] if r['split'] in ('train','val')]
    train=[r for r in rows if r['split']=='train']
    dev=[r for r in rows if r['split']=='val']
    authors=sorted({r['author'] for r in train})
    loao=[([r for r in train if r['author']!=a],[r for r in train if r['author']==a]) for a in authors]
    out={}
    for split,folds in [('train_loao',loao),('development',[(train,dev)])]:
        out[split]={}
        for arm,col in [('Original','source'),('FewShot','rewrite')]:
            yy=[]
            pp=[]
            for fit,test in folds:
                raw=lambda rs:[corpus[r['id']][col] for r in rs]
                sem=lambda rs:[serialize(reps[t]) for t in raw(rs)]
                tv=TfidfVectorizer(ngram_range=(1,2),sublinear_tf=True).fit(raw(fit))
                sv=TfidfVectorizer(ngram_range=(1,2),sublinear_tf=True).fit(sem(fit))
                x=lambda rs:hstack([tv.transform(raw(rs)),sv.transform(sem(rs))],format='csr')
                est=LogisticRegression(class_weight='balanced',solver='liblinear',max_iter=2000,random_state=SEEDS[0])
                est.fit(x(fit),[r['label'] for r in fit])
                yy.extend(r['label'] for r in test)
                pp.extend(est.predict(x(test)))
            out[split][arm]=scores(yy,pp)
    (HERE/'separate_channel_results.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
    print(out)
if __name__=='__main__':
    run()
