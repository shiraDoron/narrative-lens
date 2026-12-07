"""Measure the pilot and emit complete blinded, versioned review inputs."""
import csv,itertools,json,random
from pathlib import Path
import numpy as np
from sklearn.dummy import DummyClassifier
from sklearn.metrics import f1_score
from profile_run import HERE,OLD,GROUPS,STRUCT,CONTROL,load,analyze
from evaluate_targets import feature_set
from run import model,load_features

ARMS=('Original','FewShot','Syntax','Lexical','Punctuation','Controlled','Iterative')
TARGETS={'Syntax':('sentence_mean','sentence_sd','subordinate'),
         'Lexical':('mattr20','word_chars'),
         'Punctuation':('comma','colon','function_rate','author_phrase')}
TARGETS['Controlled']=TARGETS['Iterative']=sum(TARGETS.values(),())+('paragraphs',)


def scores(rows,features,mode,arms):
    authors=sorted({r['author'] for r in rows})
    labels=[r['label'] for r in rows]
    result={}
    defaults=None
    for arm in arms:
        x=[features[r['pid'],arm] if mode=='style' else r['text'][arm] for r in rows]
        pred={}
        prior={}
        rand=[{} for _ in range(200)]
        empirical=[{} for _ in range(200)]
        rng=np.random.default_rng(2026)
        for author in authors:
            a=[i for i,r in enumerate(rows) if r['author']!=author]
            b=[i for i,r in enumerate(rows) if r['author']==author]
            est=model(mode,42).fit([x[i] for i in a],[labels[i] for i in a])
            pred.update(zip(b,est.predict([x[i] for i in b])))
            if defaults is None:
                majority=DummyClassifier(strategy='most_frequent').fit(np.zeros((len(a),1)),[labels[i] for i in a])
                prior.update(zip(b,majority.predict(np.zeros((len(b),1)))))
                choices=sorted(set(labels))
                weights=[sum(labels[i]==k for i in a)/len(a) for k in choices]
                for j in range(len(rand)):
                    rand[j].update(zip(b,rng.choice(choices,size=len(b))))
                    empirical[j].update(zip(b,rng.choice(choices,size=len(b),p=weights)))
        stat=lambda p:f1_score(labels,[p[i] for i in range(len(rows))],average='macro')
        if defaults is None:
            defaults=dict(majority=stat(prior),random=float(np.mean([stat(x) for x in rand])),
                          empirical=float(np.mean([stat(x) for x in empirical])))
        result[arm]=dict(macro_f1=stat(pred),**defaults)
    return result


def run():
    train=load()
    rows=[r for r in train if r['pid']]
    profile=json.loads((HERE/'profile.json').read_text())
    cached=json.loads((HERE/'baseline_features.json').read_text(encoding='utf-8'))
    with (HERE/'rewrites.tsv').open(encoding='utf-8-sig',newline='') as f:
        versions=[(p,a,int(v),s) for p,a,v,s in csv.reader(f,delimiter='\t')]
    prior=HERE/'versions_metrics.json'
    if prior.exists():
        saved={(r['id'],r['arm'],r['version']):r for r in json.loads(prior.read_text())}
        for pid,arm,v,text in versions:
            row=saved.get((pid,arm,v))
            if row and row.get('text')==text:
                cached[text]=row['metrics']
    assert len(versions)==len({(p,a,v) for p,a,v,_ in versions})
    assert all(1<=v<=3 for _,a,v,_ in versions if a=='Iterative')
    lookup={r['pid']:r for r in rows}
    for pid,arm,version,text in versions:
        lookup[pid]['text'][arm]=text
    for r in rows:
        r['text'].setdefault('Iterative',r['text']['Controlled'])
    added=list(dict.fromkeys(s for _,_,_,s in versions if s not in cached))
    cached.update(analyze(added,{tuple(x) for x in profile['spans']}))
    bounds=profile['bounds']
    ledger=[]
    for pid,a,v,s in versions:
        x=cached[s]
        ledger.append(dict(id=pid,arm=a,version=v,text=s,metrics=x,
            misses={k:x[k] for k in TARGETS[a] if not bounds[k][0]-1e-9<=x[k]<=bounds[k][1]+1e-9}))
    (HERE/'versions_metrics.json').write_text(json.dumps(ledger,indent=2),encoding='utf-8')
    feat,_=load_features()
    families={'surface':sum(GROUPS.values(),()),'structure':STRUCT,'control':CONTROL}
    result={'style':{},'classifiers':{},'variance':{},'author':{}}
    for kind in ('full','author_phrase','ngram'):
        result['style'][kind],_,_=feature_set(rows,train,kind,feat,arms=ARMS,minimum=3)
    for a in ARMS:
        result['variance'][a]={k:float(np.var([cached[r['text'][a]][k] for r in rows])) for k in cached[rows[0]['text'][a]]}
    for family,keys in families.items():
        v={(r['pid'],a):[cached[r['text'][a]][k] for k in keys] for r in rows for a in ARMS}
        result['classifiers'][family]=scores(rows,v,'style',ARMS)
        if family=='control':
            ref=np.std([[cached[r['text']['Original']][k] for k in keys] for r in train],axis=0)
            ref[ref==0]=1
            result['control_distance']={a:float(np.mean([np.linalg.norm((np.array(v[x['pid'],a])-v[y['pid'],a])/ref)/np.sqrt(len(ref))
                for x,y in itertools.combinations(rows,2) if x['author']!=y['author']])) for a in ARMS}
        if family=='surface':
            authors=sorted({r['author'] for r in rows})
            groups=[[r for r in rows if r['author']==a] for a in authors]
            for a in ARMS:
                observed=[]
                for take in itertools.product((0,1),repeat=len(authors)):
                    fit=[g[i] for g,i in zip(groups,take)]
                    test=[g[1-i] for g,i in zip(groups,take)]
                    get=lambda rs:[v[r['pid'],a] for r in rs]
                    clf=model('style',42).fit(get(fit),authors)
                    observed.extend(clf.predict(get(test))==authors)
                result['author'][a]=float(np.mean(observed))
    result['classifiers']['text']=scores(rows,None,'text',ARMS)
    number=lambda s:set(__import__('re').findall(r'\b\d+(?:[.,]\d+)*\b',s))
    result['numbers']={a:sum(number(r['text'][a])==number(r['text']['Original']) for r in rows) for a in ARMS}
    (HERE/'results.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    pairs=[(r['pid'],a,r['text']['Original'],r['text'][a]) for r in rows for a in ARMS]
    random.Random(42).shuffle(pairs)
    with (HERE/'model2_blind.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(('review_id','source','candidate'))
        w.writerows((f'C{i:03}',source,candidate) for i,(_,_,source,candidate) in enumerate(pairs,1))
    (HERE/'model2_key.json').write_text(json.dumps({f'C{i:03}':[p,a] for i,(p,a,_,_) in enumerate(pairs,1)},indent=2),encoding='utf-8')


if __name__=='__main__':
    run()
